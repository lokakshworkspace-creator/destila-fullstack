from datetime import date, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text

from app.db import SessionLocal, engine
from app.main import app
from app.models import (
    BomItem,
    Customer,
    InventorySnapshot,
    Person,
    Product,
    ProductionActual,
    ProductionPlan,
    PurchaseOrder,
    PurchaseOrderLine,
    QualityCheck,
    Receipt,
    SalesOrder,
    SalesOrderLine,
    Vendor,
)
from app.schemas.backtesting import BacktestRunRequest
from app.services.backtesting.backtest_runner import run_backtest


@pytest.fixture
def isolated_db():
    conn = engine.connect()
    trans = conn.begin()
    session = SessionLocal(bind=conn)
    session.execute(
        text(
            "TRUNCATE TABLE chase_recommendation_states, quality_checks, receipts, "
            "purchase_order_lines, purchase_orders, inventory_snapshots, production_actuals, "
            "production_plan, sales_order_lines, sales_orders, bom, products, people, "
            "vendors, customers, value_chain_inbox RESTART IDENTITY CASCADE"
        )
    )
    try:
        yield session
    finally:
        session.close()
        trans.rollback()
        conn.close()


def _seed_backtest_world(session):
    session.add(Customer(customer_id="C1", name="Acme Retail", segment="Retail", source_row_number=1))
    session.add(Vendor(vendor_id="V1", name="Vendor One", country="IN", lane="Domestic", source_row_number=1))
    session.add(Person(person_id="P1", name="Buyer One", department="Procurement", role="Buyer", source_row_number=1))
    session.add(Person(person_id="P2", name="Inspector", department="Quality", role="IQC", source_row_number=2))
    session.add(Product(product_code="FG1", name="Chimney 90", type="FG", category="Chimney", uom="pcs", source_row_number=1))
    session.add(Product(product_code="RM1", name="Motor", type="RM", category="Motor", uom="pcs", source_row_number=2))
    session.add(BomItem(fg_code="FG1", rm_code="RM1", bom_version=1, qty_per_fg=1, bom_status="approved", source_row_number=1))

    session.add(SalesOrder(so_id="SO1", customer_id="C1", created_at=datetime(2026, 10, 1, 9, 0), due_date=date(2026, 11, 25), salesperson_id="P1", status="confirmed", source_row_number=1))
    session.add(SalesOrderLine(so_line_id="SOL1", so_id="SO1", fg_code="FG1", qty=100, unit_price=Decimal("1000.00"), source_row_number=1))
    session.add(ProductionPlan(plan_line_id="PL1", plan_version="2026-11 final", plan_status="final", build_date=date(2026, 11, 15), so_id="SO1", fg_code="FG1", planned_qty=100, source_row_number=1))

    # Historical snapshot on Oct 26: 40 usable; Future snapshot on Nov 16: 100 usable (must NOT leak to Nov 1)
    session.add(InventorySnapshot(snapshot_date=date(2026, 10, 26), rm_code="RM1", so_id="SO1", qty_usable=40, source_row_number=1))
    session.add(InventorySnapshot(snapshot_date=date(2026, 11, 16), rm_code="RM1", so_id="SO1", qty_usable=100, source_row_number=2))

    # Future receipt & QC on Nov 10 (must NOT leak into Nov 1 PRS)
    session.add(PurchaseOrder(po_id="PO1", vendor_id="V1", buyer_id="P1", so_id="SO1", created_at=datetime(2026, 10, 15, 9, 0), approved_at=datetime(2026, 10, 16, 9, 0), currency="INR", status="approved", source_row_number=1))
    session.add(PurchaseOrderLine(po_line_id="PO1-1", po_id="PO1", rm_code="RM1", qty=60, unit_price=Decimal("10.00"), promised_date=date(2026, 11, 10), qty_received=60, is_duplicate=False, source_row_number=1))
    session.add(Receipt(receipt_id="GRN1", po_line_id="PO1-1", gate_date=None, grn_date=date(2026, 11, 10), qty=60, source_row_number=1))
    session.add(QualityCheck(receipt_id="GRN1", checked_at=datetime(2026, 11, 10, 12, 0), qty_passed=60, qty_rejected=0, checked_by="P2", source_row_number=1))

    # Pre-cutoff actual on Nov 1 (20 units) + subsequent actuals on Nov 15 & Nov 20 (60 units)
    session.add(ProductionActual(build_date=date(2026, 11, 1), so_id="SO1", fg_code="FG1", built_qty=20, source_row_number=1))
    session.add(ProductionActual(build_date=date(2026, 11, 15), so_id="SO1", fg_code="FG1", built_qty=40, source_row_number=2))
    session.add(ProductionActual(build_date=date(2026, 11, 20), so_id="SO1", fg_code="FG1", built_qty=20, source_row_number=3))
    session.flush()


def test_historical_reconstruction_no_future_leakage_and_actuals_split(isolated_db):
    _seed_backtest_world(isolated_db)
    res = run_backtest(
        isolated_db,
        BacktestRunRequest(
            start_date=date(2026, 11, 1),
            end_date=date(2026, 11, 1),
            evaluation_window_days=30,
            cutoff_interval="monthly",
        ),
    )
    assert len(res.cutoffs) == 1
    c = res.cutoffs[0]
    assert c.latest_snapshot_date == date(2026, 10, 26)
    # Completed at cutoff (Nov 1) = 20; remaining = 80; buildable remaining = 40 -> total buildable = 60 -> PRS = 60%
    assert c.completed_at_cutoff_qty == 20
    assert c.planned_remaining_qty == 80
    assert c.buildable_remaining_qty == 40
    assert c.historical_prs == 60.0
    # Subsequent actuals strictly after Nov 1 = 40 + 20 = 60 (Nov 1's 20 NOT counted twice!)
    assert c.actual_subsequent_qty == 60
    assert c.production_realization_pct == 75.0
    assert c.buildability_realization_pct == 150.0
    assert c.quantity_error == 20
    assert res.order_outcomes[0].outcome_classification == "Exceeded forecast buildability"


def test_zero_denominator_and_date_validation(isolated_db):
    _seed_backtest_world(isolated_db)
    with pytest.raises(ValueError, match="start_date"):
        run_backtest(
            isolated_db,
            BacktestRunRequest(
                start_date=date(2026, 11, 20),
                end_date=date(2026, 11, 1),
                evaluation_window_days=10,
                cutoff_interval="weekly",
            ),
        )
    # Cutoff outside finalized plan range raises ValueError
    with pytest.raises(ValueError, match="does not overlap finalized plans"):
        run_backtest(
            isolated_db,
            BacktestRunRequest(
                start_date=date(2026, 11, 16),
                end_date=date(2026, 11, 16),
                evaluation_window_days=5,
                cutoff_interval="weekly",
            ),
        )
    # Filter with 0 matching plan lines -> zero denominators handled gracefully
    res = run_backtest(
        isolated_db,
        BacktestRunRequest(
            start_date=date(2026, 11, 1),
            end_date=date(2026, 11, 1),
            evaluation_window_days=30,
            cutoff_interval="monthly",
            product_code="NO_SUCH_FG",
        ),
    )
    assert res.cutoffs[0].planned_remaining_qty == 0
    assert res.cutoffs[0].production_realization_pct is None
    assert res.cutoffs[0].buildability_realization_pct is None


def test_backtesting_determinism_and_api_on_real_db():
    client = TestClient(app)

    with SessionLocal() as s:
        act_cnt_before = s.scalar(select(func.count()).select_from(ProductionActual))

    periods = client.get("/api/backtesting/available-periods")
    assert periods.status_code == 200
    assert len(periods.json()["snapshot_dates"]) == 12

    payload = {
        "start_date": "2026-10-05",
        "end_date": "2026-12-01",
        "evaluation_window_days": 30,
        "cutoff_interval": "monthly",
    }
    r1 = client.post("/api/backtesting/run", json=payload)
    r2 = client.post("/api/backtesting/run", json=payload)
    assert r1.status_code == 200
    assert r2.status_code == 200
    d1, d2 = r1.json(), r2.json()
    assert d1["cutoffs"] == d2["cutoffs"]  # Deterministic across runs
    assert len(d1["cutoffs"]) == 3

    # Detail lookup by run_id
    run_detail = client.get(f"/api/backtesting/runs/{d1['run_id']}")
    assert run_detail.status_code == 200
    assert run_detail.json()["run_id"] == d1["run_id"]

    # Summary endpoint
    sum_res = client.get("/api/backtesting/summary?start_date=2026-10-05&end_date=2026-12-01")
    assert sum_res.status_code == 200
    assert sum_res.json()["cutoff_count"] == 3

    # Verify DB untouched
    with SessionLocal() as s:
        assert s.scalar(select(func.count()).select_from(ProductionActual)) == act_cnt_before

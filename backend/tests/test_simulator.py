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
    ProductionPlan,
    PurchaseOrder,
    PurchaseOrderLine,
    QualityCheck,
    Receipt,
    SalesOrder,
    SalesOrderLine,
    Vendor,
)
from app.schemas.simulator import ScenarioChangeInput, ScenarioRunRequest
from app.services.scenario_engine import run_simulation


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


def _seed_sim_world(session):
    session.add(Customer(customer_id="C1", name="Acme Retail", segment="Retail", source_row_number=1))
    session.add(Vendor(vendor_id="V1", name="Vendor One", country="IN", lane="Domestic", source_row_number=1))
    session.add(Person(person_id="P1", name="Buyer One", department="Procurement", role="Buyer", source_row_number=1))
    session.add(Person(person_id="P2", name="Inspector", department="Quality", role="IQC", source_row_number=2))
    session.add(Product(product_code="FG1", name="Chimney 90", type="FG", category="Chimney", uom="pcs", source_row_number=1))
    session.add(Product(product_code="RM1", name="Motor", type="RM", category="Motor", uom="pcs", source_row_number=2))
    session.add(BomItem(fg_code="FG1", rm_code="RM1", bom_version=1, qty_per_fg=1, bom_status="approved", source_row_number=1))

    session.add(SalesOrder(so_id="SO1", customer_id="C1", created_at=datetime(2026, 11, 1, 9, 0), due_date=date(2026, 12, 20), salesperson_id="P1", status="confirmed", source_row_number=1))
    session.add(SalesOrder(so_id="SO2", customer_id="C1", created_at=datetime(2026, 11, 2, 9, 0), due_date=date(2026, 12, 22), salesperson_id="P1", status="confirmed", source_row_number=2))
    session.add(SalesOrder(so_id="SO3", customer_id="C1", created_at=datetime(2026, 11, 3, 9, 0), due_date=date(2026, 12, 25), salesperson_id="P1", status="confirmed", source_row_number=3))

    session.add(SalesOrderLine(so_line_id="SOL1", so_id="SO1", fg_code="FG1", qty=100, unit_price=Decimal("1000.00"), source_row_number=1))
    session.add(SalesOrderLine(so_line_id="SOL2", so_id="SO2", fg_code="FG1", qty=100, unit_price=Decimal("1000.00"), source_row_number=2))
    session.add(SalesOrderLine(so_line_id="SOL3", so_id="SO3", fg_code="FG1", qty=50, unit_price=Decimal("1000.00"), source_row_number=3))

    session.add(ProductionPlan(plan_line_id="PL1", plan_version="2026-12 final", plan_status="final", build_date=date(2026, 12, 16), so_id="SO1", fg_code="FG1", planned_qty=100, source_row_number=1))
    session.add(ProductionPlan(plan_line_id="PL2", plan_version="2026-12 final", plan_status="final", build_date=date(2026, 12, 18), so_id="SO2", fg_code="FG1", planned_qty=100, source_row_number=2))
    session.add(ProductionPlan(plan_line_id="PL3", plan_version="2026-12 final", plan_status="final", build_date=date(2026, 12, 20), so_id="SO3", fg_code="FG1", planned_qty=50, source_row_number=3))

    # Snapshot on Dec 7: SO1=20, SO2=0, SO3=50 (SO3 is already fully covered & unchanged)
    session.add(InventorySnapshot(snapshot_date=date(2026, 12, 7), rm_code="RM1", so_id="SO1", qty_usable=20, source_row_number=1))
    session.add(InventorySnapshot(snapshot_date=date(2026, 12, 7), rm_code="RM1", so_id="SO3", qty_usable=50, source_row_number=2))

    # PO1 for SO1: promised Dec 20, open_qty=80
    session.add(PurchaseOrder(po_id="PO1", vendor_id="V1", buyer_id="P1", so_id="SO1", created_at=datetime(2026, 12, 1, 9, 0), approved_at=datetime(2026, 12, 2, 9, 0), currency="INR", status="approved", source_row_number=1))
    session.add(PurchaseOrderLine(po_line_id="PO1-1", po_id="PO1", rm_code="RM1", qty=80, unit_price=Decimal("10.00"), promised_date=date(2026, 12, 20), qty_received=0, is_duplicate=False, source_row_number=1))

    # PO2 for SO2: promised Dec 12, 40 received & QC passed on Dec 13 (incremental post-snapshot)
    session.add(PurchaseOrder(po_id="PO2", vendor_id="V1", buyer_id="P1", so_id="SO2", created_at=datetime(2026, 12, 1, 9, 0), approved_at=datetime(2026, 12, 2, 9, 0), currency="INR", status="approved", source_row_number=2))
    session.add(PurchaseOrderLine(po_line_id="PO2-1", po_id="PO2", rm_code="RM1", qty=100, unit_price=Decimal("10.00"), promised_date=date(2026, 12, 12), qty_received=40, is_duplicate=False, source_row_number=2))
    session.add(Receipt(receipt_id="GRN2", po_line_id="PO2-1", gate_date=None, grn_date=date(2026, 12, 13), qty=40, source_row_number=1))
    session.add(QualityCheck(receipt_id="GRN2", checked_at=datetime(2026, 12, 13, 12, 0), qty_passed=40, qty_rejected=0, checked_by="P2", source_row_number=1))
    session.flush()


def test_expedite_po_improves_order_and_prs(isolated_db):
    _seed_sim_world(isolated_db)
    res = run_simulation(
        isolated_db,
        ScenarioRunRequest(
            as_of=date(2026, 12, 15),
            scenario_name="Expedite PO1",
            changes=[
                ScenarioChangeInput(action_type="expedite_po", po_line_id="PO1-1", new_date=date(2026, 12, 14)),
            ],
        ),
    )
    # Baseline: SO1=20, SO2=40, SO3=50 -> 110 / 250 = 44.0%
    assert res.comparison.baseline.buildable_qty == 110
    assert res.comparison.baseline.prs == 44.0
    # Scenario: SO1 gets +80 -> 190 / 250 = 76.0%
    assert res.comparison.scenario.buildable_qty == 190
    assert res.comparison.scenario.prs == 76.0
    assert res.comparison.prs_delta_points == 32.0
    assert res.comparison.value_at_risk_reduction == Decimal("80000.00")
    assert [o.so_id for o in res.improved_orders] == ["SO1"]
    assert res.worsened_orders == []
    assert res.unchanged_orders_count == 2


def test_delay_po_worsens_order(isolated_db):
    _seed_sim_world(isolated_db)
    res = run_simulation(
        isolated_db,
        ScenarioRunRequest(
            as_of=date(2026, 12, 15),
            scenario_name="Delay PO2",
            changes=[
                ScenarioChangeInput(action_type="delay_po", po_line_id="PO2-1", new_date=date(2026, 12, 22)),
            ],
        ),
    )
    assert res.comparison.scenario.buildable_qty == 70
    assert res.comparison.buildable_qty_delta == -40
    assert [o.so_id for o in res.worsened_orders] == ["SO2"]


def test_increase_po_qty_and_multiple_changes_no_double_count(isolated_db):
    _seed_sim_world(isolated_db)
    res = run_simulation(
        isolated_db,
        ScenarioRunRequest(
            as_of=date(2026, 12, 15),
            scenario_name="Combined Scenario",
            changes=[
                # Duplicate expedite on PO1-1 must not double-count open_qty
                ScenarioChangeInput(action_type="expedite_po", po_line_id="PO1-1", new_date=date(2026, 12, 14)),
                ScenarioChangeInput(action_type="expedite_po", po_line_id="PO1-1", new_date=date(2026, 12, 14)),
                # Increase PO2-1 (promised Dec 12 <= Dec 15) by +30
                ScenarioChangeInput(action_type="increase_po_qty", po_line_id="PO2-1", quantity=30),
                # Add hypothetical free supply +20
                ScenarioChangeInput(action_type="add_hypothetical_supply", material_code="RM1", quantity=20, new_date=date(2026, 12, 15)),
                # Adjust inventory +10
                ScenarioChangeInput(action_type="adjust_inventory", material_code="RM1", quantity=10),
            ],
        ),
    )
    # SO1: 20 + 80 = 100 (capped at 100); SO2: 40 + 30 + 20 + 10 = 100; SO3: 50 -> 250 / 250 = 100%
    assert res.comparison.scenario.buildable_qty == 250
    assert res.comparison.scenario.prs == 100.0
    assert res.change_explanations[1].applied_to_as_of_pool is False


def test_future_cutoff_and_qc_assumptions(isolated_db):
    _seed_sim_world(isolated_db)
    res = run_simulation(
        isolated_db,
        ScenarioRunRequest(
            as_of=date(2026, 12, 15),
            scenario_name="Future & Uninspected",
            changes=[
                # Future date > as_of -> 0 added
                ScenarioChangeInput(action_type="add_hypothetical_supply", material_code="RM1", quantity=50, new_date=date(2026, 12, 20), assume_qc_passed=True),
                # QC not passed -> 0 added
                ScenarioChangeInput(action_type="add_hypothetical_supply", material_code="RM1", quantity=50, new_date=date(2026, 12, 15), assume_qc_passed=False),
            ],
        ),
    )
    assert res.comparison.scenario.buildable_qty == res.comparison.baseline.buildable_qty
    assert all(not e.applied_to_as_of_pool for e in res.change_explanations)


def test_validation_errors(isolated_db):
    _seed_sim_world(isolated_db)
    with pytest.raises(ValueError, match="material_code"):
        run_simulation(
            isolated_db,
            ScenarioRunRequest(
                as_of=date(2026, 12, 15),
                scenario_name="Bad RM",
                changes=[ScenarioChangeInput(action_type="add_hypothetical_supply", material_code="NO_SUCH_RM", quantity=10, new_date=date(2026, 12, 15))],
            ),
        )
    with pytest.raises(ValueError, match="po_line_id"):
        run_simulation(
            isolated_db,
            ScenarioRunRequest(
                as_of=date(2026, 12, 15),
                scenario_name="Bad PO",
                changes=[ScenarioChangeInput(action_type="expedite_po", po_line_id="NO_PO", new_date=date(2026, 12, 15))],
            ),
        )
    with pytest.raises(ValueError, match="positive integer"):
        run_simulation(
            isolated_db,
            ScenarioRunRequest(
                as_of=date(2026, 12, 15),
                scenario_name="Bad Qty",
                changes=[ScenarioChangeInput(action_type="increase_po_qty", po_line_id="PO1-1", quantity=0)],
            ),
        )


def test_simulator_api_and_db_unchanged():
    client = TestClient(app)

    # Record pre-simulation counts
    with SessionLocal() as s:
        po_cnt_before = s.scalar(select(func.count()).select_from(PurchaseOrderLine))
        inv_sum_before = s.scalar(select(func.sum(InventorySnapshot.qty_usable)))

    types_res = client.get("/api/simulator/scenario-types")
    assert types_res.status_code == 200
    assert len(types_res.json()) == 5

    mats_res = client.get("/api/simulator/materials")
    assert mats_res.status_code == 200
    assert len(mats_res.json()) == 73

    pos_res = client.get("/api/simulator/purchase-orders")
    assert pos_res.status_code == 200
    assert len(pos_res.json()) == 2159

    # Run real simulation on imported data
    run_res = client.post(
        "/api/simulator/run",
        json={
            "as_of": "2026-12-15",
            "scenario_name": "Real DB Test",
            "changes": [
                {
                    "action_type": "add_hypothetical_supply",
                    "material_code": "RM-BKP-60",
                    "quantity": 300,
                    "new_date": "2026-12-15",
                    "so_id": "SO-172",
                    "assume_qc_passed": True,
                }
            ],
        },
    )
    assert run_res.status_code == 200
    body = run_res.json()
    assert body["comparison"]["baseline"]["prs"] == 47.83
    assert body["comparison"]["scenario"]["prs"] >= 47.83

    # Verify invalid request returns 422
    bad_res = client.post(
        "/api/simulator/run",
        json={
            "as_of": "2026-12-15",
            "scenario_name": "Invalid",
            "changes": [{"action_type": "adjust_inventory", "material_code": "INVALID", "quantity": 10}],
        },
    )
    assert bad_res.status_code == 422

    # Verify DB records are completely unchanged
    with SessionLocal() as s:
        assert s.scalar(select(func.count()).select_from(PurchaseOrderLine)) == po_cnt_before
        assert s.scalar(select(func.sum(InventorySnapshot.qty_usable))) == inv_sum_before

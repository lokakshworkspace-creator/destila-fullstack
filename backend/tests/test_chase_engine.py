from datetime import date, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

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
from app.services.chase_engine import (
    generate_all_recommendations,
    get_recommendation_by_id,
    get_summary,
    list_recommendations,
    update_recommendation_status,
)
from app.services.chase_prioritizer import calculate_priority_score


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


def _seed_base(session):
    session.add(Customer(customer_id="C1", name="Acme Retail", segment="Retail", source_row_number=1))
    session.add(Vendor(vendor_id="V1", name="Vendor One", country="IN", lane="Domestic", source_row_number=1))
    session.add(Person(person_id="P1", name="Buyer One", department="Procurement", role="Buyer", source_row_number=1))
    session.add(Person(person_id="P2", name="Inspector", department="Quality", role="IQC", source_row_number=2))
    session.add(Product(product_code="FG1", name="Chimney 90", type="FG", category="Chimney", uom="pcs", source_row_number=1))
    session.add(Product(product_code="FG_PEND", name="New Hob", type="FG", category="Hob", uom="pcs", source_row_number=2))
    session.add(Product(product_code="RM_NOPO", name="Motor", type="RM", category="Motor", uom="pcs", source_row_number=3))
    session.add(Product(product_code="RM_DRAFT", name="Glass", type="RM", category="Glass", uom="pcs", source_row_number=4))
    session.add(Product(product_code="RM_OVERDUE", name="Baffle", type="RM", category="Filters", uom="pcs", source_row_number=5))
    session.add(Product(product_code="RM_PARTIAL", name="PCB", type="RM", category="Electronics", uom="pcs", source_row_number=6))
    session.add(Product(product_code="RM_IQC", name="Harness", type="RM", category="Wiring", uom="pcs", source_row_number=7))
    session.add(Product(product_code="RM_REJ", name="Carton", type="RM", category="Packaging", uom="pcs", source_row_number=8))
    session.add(Product(product_code="RM_WLT", name="Switch", type="RM", category="Electronics", uom="pcs", source_row_number=9))
    session.flush()


def test_all_blocker_chase_types_and_missing_vendor_buyer(isolated_db):
    _seed_base(isolated_db)
    # Approved BOM for FG1 with 7 RMs covering all procurement blocker types
    for idx, rm in enumerate(["RM_NOPO", "RM_DRAFT", "RM_OVERDUE", "RM_PARTIAL", "RM_IQC", "RM_REJ", "RM_WLT"], start=1):
        isolated_db.add(BomItem(fg_code="FG1", rm_code=rm, bom_version=1, qty_per_fg=1, bom_status="approved", source_row_number=idx))
    # Pending BOM for FG_PEND
    isolated_db.add(BomItem(fg_code="FG_PEND", rm_code="RM_NOPO", bom_version=1, qty_per_fg=1, bom_status="pending", source_row_number=20))

    isolated_db.add(SalesOrder(so_id="SO1", customer_id="C1", created_at=datetime(2026, 11, 1, 10, 0), due_date=date(2026, 12, 20), salesperson_id="P1", status="confirmed", source_row_number=1))
    isolated_db.add(SalesOrderLine(so_line_id="SOL1", so_id="SO1", fg_code="FG1", qty=100, unit_price=Decimal("1000.00"), source_row_number=1))
    # Deliberately omit SalesOrderLine for (SO1, FG_PEND) to test missing financial value
    isolated_db.add(ProductionPlan(plan_line_id="PL1", plan_version="2026-12 final", plan_status="final", build_date=date(2026, 12, 16), so_id="SO1", fg_code="FG1", planned_qty=100, source_row_number=1))
    isolated_db.add(ProductionPlan(plan_line_id="PL2", plan_version="2026-12 final", plan_status="final", build_date=date(2026, 12, 18), so_id="SO1", fg_code="FG_PEND", planned_qty=50, source_row_number=2))

    # Snapshot with 0 stock for all RMs
    for idx, rm in enumerate(["RM_NOPO", "RM_DRAFT", "RM_OVERDUE", "RM_PARTIAL", "RM_IQC", "RM_REJ", "RM_WLT"], start=1):
        isolated_db.add(InventorySnapshot(snapshot_date=date(2026, 12, 15), rm_code=rm, so_id=None, qty_usable=0, source_row_number=idx))

    # 1. Draft PO (awaiting approval)
    isolated_db.add(PurchaseOrder(po_id="PO_DRF", vendor_id="V1", buyer_id="P1", so_id="SO1", created_at=datetime(2026, 12, 10, 9, 0), approved_at=None, currency="INR", status="draft", source_row_number=1))
    isolated_db.add(PurchaseOrderLine(po_line_id="PO_DRF-1", po_id="PO_DRF", rm_code="RM_DRAFT", qty=100, unit_price=Decimal("10.00"), promised_date=date(2026, 12, 18), qty_received=0, is_duplicate=False, source_row_number=1))

    # 2. Overdue PO
    isolated_db.add(PurchaseOrder(po_id="PO_OVD", vendor_id="V1", buyer_id="P1", so_id="SO1", created_at=datetime(2026, 11, 20, 9, 0), approved_at=datetime(2026, 11, 21, 9, 0), currency="INR", status="approved", source_row_number=2))
    isolated_db.add(PurchaseOrderLine(po_line_id="PO_OVD-1", po_id="PO_OVD", rm_code="RM_OVERDUE", qty=100, unit_price=Decimal("10.00"), promised_date=date(2026, 12, 5), qty_received=0, is_duplicate=False, source_row_number=2))

    # 3. Partial receipt PO (not overdue, promised Dec 20)
    isolated_db.add(PurchaseOrder(po_id="PO_PRT", vendor_id="V1", buyer_id="P1", so_id="SO1", created_at=datetime(2026, 12, 1, 9, 0), approved_at=datetime(2026, 12, 2, 9, 0), currency="INR", status="approved", source_row_number=3))
    isolated_db.add(PurchaseOrderLine(po_line_id="PO_PRT-1", po_id="PO_PRT", rm_code="RM_PARTIAL", qty=100, unit_price=Decimal("10.00"), promised_date=date(2026, 12, 20), qty_received=40, is_duplicate=False, source_row_number=3))
    isolated_db.add(Receipt(receipt_id="GRN_PRT", po_line_id="PO_PRT-1", gate_date=None, grn_date=date(2026, 12, 10), qty=40, source_row_number=1))
    isolated_db.add(QualityCheck(receipt_id="GRN_PRT", checked_at=datetime(2026, 12, 10, 12, 0), qty_passed=40, qty_rejected=0, checked_by="P2", source_row_number=1))

    # 4. Pending IQC
    isolated_db.add(PurchaseOrder(po_id="PO_IQC", vendor_id="V1", buyer_id="P1", so_id="SO1", created_at=datetime(2026, 12, 1, 9, 0), approved_at=datetime(2026, 12, 2, 9, 0), currency="INR", status="approved", source_row_number=4))
    isolated_db.add(PurchaseOrderLine(po_line_id="PO_IQC-1", po_id="PO_IQC", rm_code="RM_IQC", qty=100, unit_price=Decimal("10.00"), promised_date=date(2026, 12, 18), qty_received=100, is_duplicate=False, source_row_number=4))
    isolated_db.add(Receipt(receipt_id="GRN_IQC", po_line_id="PO_IQC-1", gate_date=None, grn_date=date(2026, 12, 14), qty=100, source_row_number=2))

    # 5. Failed QC
    isolated_db.add(PurchaseOrder(po_id="PO_REJ", vendor_id="V1", buyer_id="P1", so_id="SO1", created_at=datetime(2026, 12, 1, 9, 0), approved_at=datetime(2026, 12, 2, 9, 0), currency="INR", status="approved", source_row_number=5))
    isolated_db.add(PurchaseOrderLine(po_line_id="PO_REJ-1", po_id="PO_REJ", rm_code="RM_REJ", qty=100, unit_price=Decimal("10.00"), promised_date=date(2026, 12, 18), qty_received=100, is_duplicate=False, source_row_number=5))
    isolated_db.add(Receipt(receipt_id="GRN_REJ", po_line_id="PO_REJ-1", gate_date=None, grn_date=date(2026, 12, 12), qty=100, source_row_number=3))
    isolated_db.add(QualityCheck(receipt_id="GRN_REJ", checked_at=datetime(2026, 12, 12, 12, 0), qty_passed=0, qty_rejected=100, checked_by="P2", source_row_number=2))

    # 6. Within lead time (approved, not overdue, 0 received, promised Dec 22)
    isolated_db.add(PurchaseOrder(po_id="PO_WLT", vendor_id="V1", buyer_id="P1", so_id="SO1", created_at=datetime(2026, 12, 10, 9, 0), approved_at=datetime(2026, 12, 11, 9, 0), currency="INR", status="approved", source_row_number=6))
    isolated_db.add(PurchaseOrderLine(po_line_id="PO_WLT-1", po_id="PO_WLT", rm_code="RM_WLT", qty=100, unit_price=Decimal("10.00"), promised_date=date(2026, 12, 22), qty_received=0, is_duplicate=False, source_row_number=6))
    isolated_db.flush()

    recs = generate_all_recommendations(isolated_db, as_of=date(2026, 12, 15))
    by_type = {r.blocker_type: r for r in recs}

    assert "no_po_raised" in by_type
    assert "po_awaiting_approval" in by_type
    assert "supplier_delivery_overdue" in by_type
    assert "partial_receipt" in by_type
    assert "quality_inspection_pending" in by_type
    assert "quality_inspection_failed" in by_type
    assert "no_approved_bom" in by_type
    assert "within_lead_time" in by_type

    # Verify Watch classification for within_lead_time
    assert by_type["within_lead_time"].severity == "Watch"
    # Verify missing vendor/buyer preserved as None for no_po_raised
    assert by_type["no_po_raised"].vendor_id is None
    assert by_type["no_po_raised"].buyer_id is None
    # Verify missing financial value preserved as None and does not crush priority
    assert by_type["no_approved_bom"].value_at_risk is None
    assert by_type["no_approved_bom"].priority_score >= 50.0


def test_priority_score_boundaries_and_severities():
    score_crit, sev_crit = calculate_priority_score(
        as_of=date(2026, 12, 15),
        earliest_build_date=date(2026, 12, 15),
        blocker_type="supplier_delivery_overdue",
        days_overdue=20,
        completely_blocks_line=True,
        affected_order_count=5,
        shortage_qty=500,
        required_qty=500,
        value_at_risk=Decimal("2000000"),
    )
    assert score_crit == 100.0
    assert sev_crit == "Critical"

    score_warn, sev_warn = calculate_priority_score(
        as_of=date(2026, 12, 15),
        earliest_build_date=date(2026, 12, 25),
        blocker_type="partial_receipt",
        days_overdue=0,
        completely_blocks_line=False,
        affected_order_count=1,
        shortage_qty=50,
        required_qty=100,
        value_at_risk=Decimal("100000"),
    )
    assert 40.0 <= score_warn < 65.0
    assert sev_warn == "Warning"

    score_watch, sev_watch = calculate_priority_score(
        as_of=date(2026, 12, 15),
        earliest_build_date=date(2027, 1, 30),
        blocker_type="within_lead_time",
        days_overdue=0,
        completely_blocks_line=False,
        affected_order_count=1,
        shortage_qty=10,
        required_qty=100,
        value_at_risk=Decimal("10000"),
    )
    assert 0.0 <= score_watch <= 100.0
    assert sev_watch == "Watch"


def test_grouping_multiple_orders_and_duplicate_prevention(isolated_db):
    _seed_base(isolated_db)
    isolated_db.add(BomItem(fg_code="FG1", rm_code="RM_NOPO", bom_version=1, qty_per_fg=1, bom_status="approved", source_row_number=1))
    isolated_db.add(SalesOrder(so_id="SO1", customer_id="C1", created_at=datetime(2026, 11, 1, 10, 0), due_date=date(2026, 12, 20), salesperson_id="P1", status="confirmed", source_row_number=1))
    isolated_db.add(SalesOrder(so_id="SO2", customer_id="C1", created_at=datetime(2026, 11, 2, 10, 0), due_date=date(2026, 12, 22), salesperson_id="P1", status="confirmed", source_row_number=2))
    isolated_db.add(SalesOrderLine(so_line_id="SOL1", so_id="SO1", fg_code="FG1", qty=40, unit_price=Decimal("100.00"), source_row_number=1))
    isolated_db.add(SalesOrderLine(so_line_id="SOL2", so_id="SO2", fg_code="FG1", qty=60, unit_price=Decimal("100.00"), source_row_number=2))
    isolated_db.add(ProductionPlan(plan_line_id="PL1", plan_version="2026-12 final", plan_status="final", build_date=date(2026, 12, 18), so_id="SO1", fg_code="FG1", planned_qty=40, source_row_number=1))
    isolated_db.add(ProductionPlan(plan_line_id="PL2", plan_version="2026-12 final", plan_status="final", build_date=date(2026, 12, 19), so_id="SO2", fg_code="FG1", planned_qty=60, source_row_number=2))
    isolated_db.add(InventorySnapshot(snapshot_date=date(2026, 12, 15), rm_code="RM_NOPO", so_id=None, qty_usable=0, source_row_number=1))
    isolated_db.flush()

    recs = generate_all_recommendations(isolated_db, as_of=date(2026, 12, 15))
    assert len(recs) == 1  # Consolidated into one chase recommendation
    r = recs[0]
    assert r.affected_order_count == 2
    assert r.affected_production_qty == 100
    assert r.shortage_qty == 100
    assert {o.so_id for o in r.affected_orders} == {"SO1", "SO2"}


def test_stable_chase_id_and_status_persistence_across_regenerations(isolated_db):
    _seed_base(isolated_db)
    isolated_db.add(BomItem(fg_code="FG1", rm_code="RM_NOPO", bom_version=1, qty_per_fg=1, bom_status="approved", source_row_number=1))
    isolated_db.add(SalesOrder(so_id="SO1", customer_id="C1", created_at=datetime(2026, 11, 1, 10, 0), due_date=date(2026, 12, 20), salesperson_id="P1", status="confirmed", source_row_number=1))
    isolated_db.add(ProductionPlan(plan_line_id="PL1", plan_version="2026-12 final", plan_status="final", build_date=date(2026, 12, 18), so_id="SO1", fg_code="FG1", planned_qty=50, source_row_number=1))
    isolated_db.add(InventorySnapshot(snapshot_date=date(2026, 12, 15), rm_code="RM_NOPO", so_id=None, qty_usable=0, source_row_number=1))
    isolated_db.flush()

    run1 = generate_all_recommendations(isolated_db, as_of=date(2026, 12, 15))
    cid = run1[0].chase_id
    assert run1[0].status == "Open"

    update_recommendation_status(isolated_db, cid, "In Progress", notes="Called supplier", updated_by="P1")
    run2 = generate_all_recommendations(isolated_db, as_of=date(2026, 12, 15))
    assert run2[0].chase_id == cid
    assert run2[0].status == "In Progress"


def test_historical_cutoff_no_future_receipt_or_qc_leakage(isolated_db):
    _seed_base(isolated_db)
    isolated_db.add(BomItem(fg_code="FG1", rm_code="RM_IQC", bom_version=1, qty_per_fg=1, bom_status="approved", source_row_number=1))
    isolated_db.add(SalesOrder(so_id="SO1", customer_id="C1", created_at=datetime(2026, 10, 1, 10, 0), due_date=date(2026, 11, 20), salesperson_id="P1", status="confirmed", source_row_number=1))
    isolated_db.add(ProductionPlan(plan_line_id="PL1", plan_version="2026-11 final", plan_status="final", build_date=date(2026, 11, 15), so_id="SO1", fg_code="FG1", planned_qty=100, source_row_number=1))
    isolated_db.add(InventorySnapshot(snapshot_date=date(2026, 10, 26), rm_code="RM_IQC", so_id="SO1", qty_usable=0, source_row_number=1))
    isolated_db.add(PurchaseOrder(po_id="PO1", vendor_id="V1", buyer_id="P1", so_id="SO1", created_at=datetime(2026, 10, 15, 9, 0), approved_at=datetime(2026, 10, 16, 9, 0), currency="INR", status="approved", source_row_number=1))
    isolated_db.add(PurchaseOrderLine(po_line_id="PO1-1", po_id="PO1", rm_code="RM_IQC", qty=100, unit_price=Decimal("10.00"), promised_date=date(2026, 11, 5), qty_received=100, is_duplicate=False, source_row_number=1))
    # Future receipt & QC on Nov 10 (after as_of=2026-11-01)
    isolated_db.add(Receipt(receipt_id="GRN_FUT", po_line_id="PO1-1", gate_date=None, grn_date=date(2026, 11, 10), qty=100, source_row_number=1))
    isolated_db.add(QualityCheck(receipt_id="GRN_FUT", checked_at=datetime(2026, 11, 10, 12, 0), qty_passed=100, qty_rejected=0, checked_by="P2", source_row_number=1))
    isolated_db.flush()

    recs_nov1 = generate_all_recommendations(isolated_db, as_of=date(2026, 11, 1))
    assert len(recs_nov1) == 1
    assert recs_nov1[0].blocker_type == "within_lead_time"
    assert recs_nov1[0].received_qty == 0  # Future receipt did not leak


def test_filtering_and_api_endpoints_on_real_db():
    client = TestClient(app)

    res = client.get("/api/chase/recommendations?as_of=2026-12-15&limit=10&offset=0")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] > 0
    assert len(data["items"]) <= 10
    first_id = data["items"][0]["chase_id"]

    # Detail endpoint
    detail = client.get(f"/api/chase/recommendations/{first_id}?as_of=2026-12-15")
    assert detail.status_code == 200
    assert detail.json()["chase_id"] == first_id

    # Summary endpoint
    summary = client.get("/api/chase/summary?as_of=2026-12-15")
    assert summary.status_code == 200
    assert summary.json()["total_recommendations"] == data["total"]

    # Filtering
    crit_res = client.get("/api/chase/recommendations?as_of=2026-12-15&severity=Critical")
    assert crit_res.status_code == 200
    assert all(i["severity"] == "Critical" for i in crit_res.json()["items"])

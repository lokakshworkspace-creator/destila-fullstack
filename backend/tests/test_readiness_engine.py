from datetime import date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import text

from app.db import SessionLocal, engine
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
from app.services.material_availability import MaterialAvailabilityState, PoLineSupplyInfo
from app.services.production_calculator import calculate_plan_line_readiness
from app.services.readiness_engine import (
    get_blockers,
    get_daily,
    get_monthly,
    get_orders,
    get_overview,
    get_products,
)


@pytest.fixture
def isolated_db():
    """
    Provide a clean, isolated PostgreSQL session that rolls back all changes
    at the end of each test so imported production data is never altered.
    """
    conn = engine.connect()
    trans = conn.begin()
    session = SessionLocal(bind=conn)
    # Clear tables inside the savepoint/transaction for deterministic unit tests
    session.execute(
        text(
            "TRUNCATE TABLE quality_checks, receipts, purchase_order_lines, purchase_orders, "
            "inventory_snapshots, production_actuals, production_plan, sales_order_lines, "
            "sales_orders, bom, products, people, vendors, customers, value_chain_inbox RESTART IDENTITY CASCADE"
        )
    )
    try:
        yield session
    finally:
        session.close()
        trans.rollback()
        conn.close()


def _seed_base_entities(session):
    session.add(Customer(customer_id="C1", name="Acme Retail", segment="Retail", source_row_number=1))
    session.add(Vendor(vendor_id="V1", name="Vendor One", country="IN", lane="Domestic", source_row_number=1))
    session.add(Person(person_id="P1", name="Buyer One", department="Procurement", role="Buyer", source_row_number=1))
    session.add(Person(person_id="P2", name="Inspector", department="Quality", role="IQC", source_row_number=2))
    session.add(Product(product_code="FG1", name="Chimney 90", type="FG", category="Chimney", uom="pcs", source_row_number=1))
    session.add(Product(product_code="RM1", name="Motor", type="RM", category="Motor", uom="pcs", source_row_number=2))
    session.add(Product(product_code="RM2", name="Glass", type="RM", category="Glass", uom="pcs", source_row_number=3))
    session.flush()


def _make_plan_row(plan_line_id="PL1", so_id="SO1", fg_code="FG1", planned_qty=100, build_date=date(2026, 12, 20), due_date=date(2026, 12, 25)):
    return {
        "plan_line_id": plan_line_id,
        "plan_version": "2026-12 final",
        "plan_status": "final",
        "build_date": build_date,
        "due_date": due_date,
        "so_id": so_id,
        "customer_id": "C1",
        "customer_name": "Acme Retail",
        "fg_code": fg_code,
        "planned_qty": planned_qty,
        "unit_price": Decimal("1000.00"),
    }


def test_basic_prs_and_never_exceeds_100():
    avail = MaterialAvailabilityState(
        as_of=date(2026, 12, 15),
        latest_snapshot_date=date(2026, 12, 15),
        free_stock={"RM1": 500},  # More than needed
        reserved_stock={},
        rms_with_snapshot={"RM1"},
        po_supply_by_so_rm={},
    )
    lines = calculate_plan_line_readiness(
        as_of=date(2026, 12, 15),
        sorted_plan_rows=[_make_plan_row(planned_qty=100)],
        bom_by_fg={"FG1": [{"rm_code": "RM1", "qty_per_fg": 2, "bom_version": 1, "bom_status": "approved"}]},
        actuals_by_so_fg={},
        availability=avail,
        product_names={"FG1": "Chimney", "RM1": "Motor"},
    )
    assert len(lines) == 1
    assert lines[0].total_buildable_qty == 100
    assert lines[0].prs == 100.0


def test_zero_planned_quantity_handling(isolated_db):
    ov = get_overview(isolated_db, as_of=date(2026, 12, 15))
    assert ov.total_planned_qty == 0
    assert ov.prs == 0.0


def test_single_and_multiple_rm_constraints_and_bom_lines():
    avail = MaterialAvailabilityState(
        as_of=date(2026, 12, 15),
        latest_snapshot_date=date(2026, 12, 15),
        free_stock={"RM1": 100, "RM2": 75},  # RM2 requires 2 per FG -> max 37 FGs
        reserved_stock={},
        rms_with_snapshot={"RM1", "RM2"},
        po_supply_by_so_rm={},
    )
    lines = calculate_plan_line_readiness(
        as_of=date(2026, 12, 15),
        sorted_plan_rows=[_make_plan_row(planned_qty=100)],
        bom_by_fg={
            "FG1": [
                {"rm_code": "RM1", "qty_per_fg": 1, "bom_version": 1, "bom_status": "approved"},
                {"rm_code": "RM2", "qty_per_fg": 2, "bom_version": 1, "bom_status": "approved"},
            ]
        },
        actuals_by_so_fg={},
        availability=avail,
        product_names={"FG1": "Chimney", "RM1": "Motor", "RM2": "Glass"},
    )
    assert lines[0].total_buildable_qty == 37
    assert lines[0].unbuildable_qty == 63
    assert lines[0].prs == 37.0


def test_pending_bom_exclusion():
    avail = MaterialAvailabilityState(
        as_of=date(2026, 12, 15),
        latest_snapshot_date=date(2026, 12, 15),
        free_stock={"RM1": 1000},
        reserved_stock={},
        rms_with_snapshot={"RM1"},
        po_supply_by_so_rm={},
    )
    lines = calculate_plan_line_readiness(
        as_of=date(2026, 12, 15),
        sorted_plan_rows=[_make_plan_row(planned_qty=50)],
        bom_by_fg={"FG1": [{"rm_code": "RM1", "qty_per_fg": 1, "bom_version": 1, "bom_status": "pending"}]},
        actuals_by_so_fg={},
        availability=avail,
        product_names={"FG1": "Chimney", "RM1": "Motor"},
    )
    assert lines[0].total_buildable_qty == 0
    assert lines[0].bom_status == "pending"
    assert any(b.blocker_type == "no_approved_bom" for b in lines[0].blockers)


def test_cancelled_so_and_draft_plan_exclusion(isolated_db):
    _seed_base_entities(isolated_db)
    isolated_db.add(BomItem(fg_code="FG1", rm_code="RM1", bom_version=1, qty_per_fg=1, bom_status="approved", source_row_number=1))
    isolated_db.add(SalesOrder(so_id="SO_OK", customer_id="C1", created_at=datetime(2026, 11, 1, 10, 0), due_date=date(2026, 12, 20), salesperson_id="P1", status="confirmed", source_row_number=1))
    isolated_db.add(SalesOrder(so_id="SO_CANC", customer_id="C1", created_at=datetime(2026, 11, 1, 10, 0), due_date=date(2026, 12, 20), salesperson_id="P1", status="cancelled", source_row_number=2))
    isolated_db.add(SalesOrderLine(so_line_id="SOL1", so_id="SO_OK", fg_code="FG1", qty=100, unit_price=Decimal("500.00"), source_row_number=1))
    isolated_db.add(ProductionPlan(plan_line_id="PL_FINAL", plan_version="2026-12 final", plan_status="final", build_date=date(2026, 12, 20), so_id="SO_OK", fg_code="FG1", planned_qty=100, source_row_number=1))
    isolated_db.add(ProductionPlan(plan_line_id="PL_CANC", plan_version="2026-12 final", plan_status="final", build_date=date(2026, 12, 20), so_id="SO_CANC", fg_code="FG1", planned_qty=200, source_row_number=2))
    isolated_db.add(ProductionPlan(plan_line_id="PL_DRAFT", plan_version="2027-01 draft v1", plan_status="draft", build_date=date(2027, 1, 5), so_id="SO_OK", fg_code="FG1", planned_qty=300, source_row_number=3))
    isolated_db.add(InventorySnapshot(snapshot_date=date(2026, 12, 15), rm_code="RM1", so_id=None, qty_usable=100, source_row_number=1))
    isolated_db.flush()

    ov = get_overview(isolated_db, as_of=date(2026, 12, 15))
    assert ov.total_planned_qty == 100
    assert ov.total_buildable_qty == 100
    assert ov.prs == 100.0
    assert ov.excluded_draft_lines == 1
    assert ov.excluded_cancelled_so_lines == 1
    blockers = get_blockers(isolated_db, as_of=date(2026, 12, 15))
    assert any(b.blocker_type == "cancelled_sales_order" and b.so_id == "SO_CANC" for b in blockers)


def test_po_approval_partial_receipt_and_qc_handling(isolated_db):
    _seed_base_entities(isolated_db)
    isolated_db.add(BomItem(fg_code="FG1", rm_code="RM1", bom_version=1, qty_per_fg=1, bom_status="approved", source_row_number=1))
    isolated_db.add(SalesOrder(so_id="SO1", customer_id="C1", created_at=datetime(2026, 11, 1, 10, 0), due_date=date(2026, 12, 20), salesperson_id="P1", status="confirmed", source_row_number=1))
    isolated_db.add(ProductionPlan(plan_line_id="PL1", plan_version="2026-12 final", plan_status="final", build_date=date(2026, 12, 20), so_id="SO1", fg_code="FG1", planned_qty=100, source_row_number=1))
    isolated_db.add(InventorySnapshot(snapshot_date=date(2026, 12, 7), rm_code="RM1", so_id="SO1", qty_usable=10, source_row_number=1))

    # Approved PO with partial receipt: 30 passed QC after snapshot, 20 pending QC, 10 rejected QC
    isolated_db.add(PurchaseOrder(po_id="PO_APP", vendor_id="V1", buyer_id="P1", so_id="SO1", created_at=datetime(2026, 12, 1, 10, 0), approved_at=datetime(2026, 12, 2, 10, 0), currency="INR", status="approved", source_row_number=1))
    isolated_db.add(PurchaseOrderLine(po_line_id="PO_APP-1", po_id="PO_APP", rm_code="RM1", qty=80, unit_price=Decimal("10.00"), promised_date=date(2026, 12, 10), qty_received=60, is_duplicate=False, source_row_number=1))
    # Receipt 1: 40 received, 30 passed, 10 rejected on Dec 12 (after Dec 7 snapshot)
    isolated_db.add(Receipt(receipt_id="GRN1", po_line_id="PO_APP-1", gate_date=None, grn_date=date(2026, 12, 12), qty=40, source_row_number=1))
    isolated_db.add(QualityCheck(receipt_id="GRN1", checked_at=datetime(2026, 12, 12, 15, 0), qty_passed=30, qty_rejected=10, checked_by="P2", source_row_number=1))
    # Receipt 2: 20 received on Dec 14, NO quality check yet
    isolated_db.add(Receipt(receipt_id="GRN2", po_line_id="PO_APP-1", gate_date=None, grn_date=date(2026, 12, 14), qty=20, source_row_number=2))

    # Draft PO: must NOT count as confirmed supply
    isolated_db.add(PurchaseOrder(po_id="PO_DRF", vendor_id="V1", buyer_id="P1", so_id="SO1", created_at=datetime(2026, 12, 10, 10, 0), approved_at=None, currency="INR", status="draft", source_row_number=2))
    isolated_db.add(PurchaseOrderLine(po_line_id="PO_DRF-1", po_id="PO_DRF", rm_code="RM1", qty=50, unit_price=Decimal("10.00"), promised_date=date(2026, 12, 18), qty_received=0, is_duplicate=False, source_row_number=2))
    isolated_db.flush()

    ov = get_overview(isolated_db, as_of=date(2026, 12, 15))
    # Usable = 10 (snapshot) + 30 (QC passed after snapshot) = 40. Pending QC (20) & rejected (10) & draft PO (50) excluded!
    assert ov.total_buildable_qty == 40
    assert ov.prs == 40.0

    blocker_types = {b.blocker_type for b in get_blockers(isolated_db, as_of=date(2026, 12, 15))}
    assert "quality_inspection_pending" in blocker_types
    assert "quality_inspection_failed" in blocker_types
    assert "po_awaiting_approval" in blocker_types


def test_no_future_leakage_and_no_double_counting_snapshot_receipts(isolated_db):
    _seed_base_entities(isolated_db)
    isolated_db.add(BomItem(fg_code="FG1", rm_code="RM1", bom_version=1, qty_per_fg=1, bom_status="approved", source_row_number=1))
    isolated_db.add(SalesOrder(so_id="SO1", customer_id="C1", created_at=datetime(2026, 10, 1, 10, 0), due_date=date(2026, 11, 20), salesperson_id="P1", status="confirmed", source_row_number=1))
    isolated_db.add(ProductionPlan(plan_line_id="PL1", plan_version="2026-11 final", plan_status="final", build_date=date(2026, 11, 15), so_id="SO1", fg_code="FG1", planned_qty=100, source_row_number=1))

    # Snapshot on Oct 26 has 50 units (already includes GRN_OLD cleared Oct 25)
    isolated_db.add(InventorySnapshot(snapshot_date=date(2026, 10, 26), rm_code="RM1", so_id="SO1", qty_usable=50, source_row_number=1))
    # Future snapshot on Nov 16 has 100 units (must NOT leak into as_of=2026-11-01)
    isolated_db.add(InventorySnapshot(snapshot_date=date(2026, 11, 16), rm_code="RM1", so_id="SO1", qty_usable=100, source_row_number=2))

    isolated_db.add(PurchaseOrder(po_id="PO1", vendor_id="V1", buyer_id="P1", so_id="SO1", created_at=datetime(2026, 10, 10, 10, 0), approved_at=datetime(2026, 10, 11, 10, 0), currency="INR", status="approved", source_row_number=1))
    isolated_db.add(PurchaseOrderLine(po_line_id="PO1-1", po_id="PO1", rm_code="RM1", qty=100, unit_price=Decimal("10.00"), promised_date=date(2026, 10, 30), qty_received=100, is_duplicate=False, source_row_number=1))
    # GRN_OLD checked Oct 25 -> already in Oct 26 snapshot, must NOT be double counted!
    isolated_db.add(Receipt(receipt_id="GRN_OLD", po_line_id="PO1-1", gate_date=None, grn_date=date(2026, 10, 24), qty=50, source_row_number=1))
    isolated_db.add(QualityCheck(receipt_id="GRN_OLD", checked_at=datetime(2026, 10, 25, 12, 0), qty_passed=50, qty_rejected=0, checked_by="P2", source_row_number=1))
    # GRN_FUTURE checked Nov 05 -> future, must NOT leak into as_of=2026-11-01!
    isolated_db.add(Receipt(receipt_id="GRN_FUT", po_line_id="PO1-1", gate_date=None, grn_date=date(2026, 11, 4), qty=50, source_row_number=2))
    isolated_db.add(QualityCheck(receipt_id="GRN_FUT", checked_at=datetime(2026, 11, 5, 12, 0), qty_passed=50, qty_rejected=0, checked_by="P2", source_row_number=2))
    isolated_db.flush()

    ov_nov1 = get_overview(isolated_db, as_of=date(2026, 11, 1))
    assert ov_nov1.latest_snapshot_date == date(2026, 10, 26)
    assert ov_nov1.total_buildable_qty == 50  # Not 100 (no double count) and not 150 (no future leak)
    assert ov_nov1.prs == 50.0


def test_competing_orders_allocation_priority():
    avail = MaterialAvailabilityState(
        as_of=date(2026, 12, 15),
        latest_snapshot_date=date(2026, 12, 15),
        free_stock={"RM1": 80},
        reserved_stock={},
        rms_with_snapshot={"RM1"},
        po_supply_by_so_rm={},
    )
    row_early = _make_plan_row("PL1", "SO1", "FG1", planned_qty=60, build_date=date(2026, 12, 18), due_date=date(2026, 12, 22))
    row_late = _make_plan_row("PL2", "SO2", "FG1", planned_qty=60, build_date=date(2026, 12, 19), due_date=date(2026, 12, 25))
    lines = calculate_plan_line_readiness(
        as_of=date(2026, 12, 15),
        sorted_plan_rows=[row_early, row_late],
        bom_by_fg={"FG1": [{"rm_code": "RM1", "qty_per_fg": 1, "bom_version": 1, "bom_status": "approved"}]},
        actuals_by_so_fg={},
        availability=avail,
        product_names={"FG1": "Chimney", "RM1": "Motor"},
    )
    assert lines[0].total_buildable_qty == 60
    assert lines[1].total_buildable_qty == 20
    assert lines[0].total_buildable_qty + lines[1].total_buildable_qty == 80


def test_repeated_actuals_and_completed_production(isolated_db):
    _seed_base_entities(isolated_db)
    isolated_db.add(BomItem(fg_code="FG1", rm_code="RM1", bom_version=1, qty_per_fg=1, bom_status="approved", source_row_number=1))
    isolated_db.add(SalesOrder(so_id="SO1", customer_id="C1", created_at=datetime(2026, 11, 1, 10, 0), due_date=date(2026, 12, 20), salesperson_id="P1", status="confirmed", source_row_number=1))
    isolated_db.add(ProductionPlan(plan_line_id="PL1", plan_version="2026-12 final", plan_status="final", build_date=date(2026, 12, 10), so_id="SO1", fg_code="FG1", planned_qty=100, source_row_number=1))
    # Two legitimate batches on same (build_date, so_id, fg_code) totaling 70
    isolated_db.add(ProductionActual(build_date=date(2026, 12, 10), so_id="SO1", fg_code="FG1", built_qty=40, source_row_number=1))
    isolated_db.add(ProductionActual(build_date=date(2026, 12, 10), so_id="SO1", fg_code="FG1", built_qty=30, source_row_number=2))
    isolated_db.add(InventorySnapshot(snapshot_date=date(2026, 12, 15), rm_code="RM1", so_id="SO1", qty_usable=10, source_row_number=1))
    isolated_db.flush()

    ov = get_overview(isolated_db, as_of=date(2026, 12, 15))
    assert ov.total_planned_qty == 100
    assert ov.total_completed_qty == 70
    assert ov.total_remaining_qty == 30
    assert ov.total_buildable_qty == 80  # 70 completed + 10 buildable from stock
    assert ov.prs == 80.0


def test_missing_inventory_flagged_not_assumed_available():
    avail = MaterialAvailabilityState(
        as_of=date(2026, 12, 15),
        latest_snapshot_date=date(2026, 12, 15),
        free_stock={},
        reserved_stock={},
        rms_with_snapshot=set(),  # RM1 missing from snapshot
        po_supply_by_so_rm={},
    )
    lines = calculate_plan_line_readiness(
        as_of=date(2026, 12, 15),
        sorted_plan_rows=[_make_plan_row(planned_qty=40)],
        bom_by_fg={"FG1": [{"rm_code": "RM1", "qty_per_fg": 1, "bom_version": 1, "bom_status": "approved"}]},
        actuals_by_so_fg={},
        availability=avail,
        product_names={"FG1": "Chimney", "RM1": "Motor"},
    )
    assert lines[0].materials[0].inventory_known is False
    assert any(b.blocker_type == "inventory_snapshot_missing" for b in lines[0].blockers)


def test_aggregation_reconciliation_on_real_imported_data():
    """Verify overview, daily, monthly, order, and product totals reconcile on the real DB."""
    with SessionLocal() as session:
        ov = get_overview(session, as_of=date(2026, 12, 15))
        daily = get_daily(session, as_of=date(2026, 12, 15))
        monthly = get_monthly(session, as_of=date(2026, 12, 15))
        orders = get_orders(session, as_of=date(2026, 12, 15))
        products = get_products(session, as_of=date(2026, 12, 15))

        assert sum(d.planned_qty for d in daily) == ov.total_planned_qty
        assert sum(d.buildable_qty for d in daily) == ov.total_buildable_qty
        assert sum(m.planned_qty for m in monthly) == ov.total_planned_qty
        assert sum(m.buildable_qty for m in monthly) == ov.total_buildable_qty
        assert sum(o.planned_qty for o in orders) == ov.total_planned_qty
        assert sum(o.buildable_qty for o in orders) == ov.total_buildable_qty
        assert sum(p.planned_qty for p in products) == ov.total_planned_qty
        assert sum(p.buildable_qty for p in products) == ov.total_buildable_qty

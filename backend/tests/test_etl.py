import csv
import shutil
from pathlib import Path

import pytest
from sqlalchemy import func, select, text

from app.data.importer import run_import
from app.data.validator import EXPECTED_HEADERS, validate_headers
from app.db import SessionLocal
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
    ValueChainInbox,
    Vendor,
)

DATA_DIR = Path("/data")

EXPECTED_COUNTS = {
    "customers": (Customer, 7),
    "vendors": (Vendor, 32),
    "people": (Person, 18),
    "products": (Product, 90),
    "bom": (BomItem, 285),
    "sales_orders": (SalesOrder, 132),
    "sales_order_lines": (SalesOrderLine, 281),
    "production_plan": (ProductionPlan, 825),
    "production_actuals": (ProductionActual, 325),
    "purchase_orders": (PurchaseOrder, 1558),
    "purchase_order_lines": (PurchaseOrderLine, 2164),
    "receipts": (Receipt, 2196),
    "quality_checks": (QualityCheck, 2172),
    "inventory_snapshots": (InventorySnapshot, 14512),
    "value_chain_inbox": (ValueChainInbox, 518),
}


def test_csv_headers_match_expected():
    for filename, expected_cols in EXPECTED_HEADERS.items():
        path = (
            DATA_DIR / "bonus" / filename
            if filename == "value_chain_inbox.csv"
            else DATA_DIR / "tables" / filename
        )
        with path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.reader(f)
            header = next(reader, None)
        validate_headers(filename, header)
        assert header == expected_cols

    with pytest.raises(ValueError, match="header mismatch"):
        validate_headers("customers.csv", ["customer_id", "wrong_col", "segment"])


def test_source_to_db_row_counts():
    with SessionLocal() as session:
        for name, (model, expected) in EXPECTED_COUNTS.items():
            actual = session.scalar(select(func.count()).select_from(model))
            assert actual == expected, f"{name}: expected {expected}, got {actual}"


def test_duplicate_po_lines_preserved_and_flagged():
    with SessionLocal() as session:
        total = session.scalar(select(func.count()).select_from(PurchaseOrderLine))
        dups = session.scalar(
            select(func.count())
            .select_from(PurchaseOrderLine)
            .where(PurchaseOrderLine.is_duplicate.is_(True))
        )
        distinct_ids = session.scalar(
            select(func.count(func.distinct(PurchaseOrderLine.po_line_id)))
        )
        assert total == 2164
        assert dups == 5
        assert distinct_ids == 2159


def test_repeated_production_actuals_preserved():
    with SessionLocal() as session:
        total = session.scalar(select(func.count()).select_from(ProductionActual))
        repeated_groups = session.execute(
            text(
                """
                SELECT build_date, so_id, fg_code, COUNT(*) AS cnt
                FROM production_actuals
                GROUP BY build_date, so_id, fg_code
                HAVING COUNT(*) > 1
                """
            )
        ).fetchall()
        assert total == 325
        assert len(repeated_groups) == 39


def test_null_values_preserved():
    with SessionLocal() as session:
        po_null_approved = session.scalar(
            select(func.count()).select_from(PurchaseOrder).where(PurchaseOrder.approved_at.is_(None))
        )
        rec_null_gate = session.scalar(
            select(func.count()).select_from(Receipt).where(Receipt.gate_date.is_(None))
        )
        inv_null_so = session.scalar(
            select(func.count()).select_from(InventorySnapshot).where(InventorySnapshot.so_id.is_(None))
        )
        vci_null_risk = session.scalar(
            select(func.count()).select_from(ValueChainInbox).where(ValueChainInbox.value_at_risk.is_(None))
        )
        vci_null_vendor = session.scalar(
            select(func.count()).select_from(ValueChainInbox).where(ValueChainInbox.vendor.is_(None))
        )
        assert po_null_approved == 65
        assert rec_null_gate == 346
        assert inv_null_so == 120
        assert vci_null_risk == 12
        assert vci_null_vendor == 105


def test_foreign_key_integrity():
    with SessionLocal() as session:
        orphan_receipts = session.execute(
            text(
                """
                SELECT COUNT(*) FROM receipts r
                LEFT JOIN purchase_order_lines pol ON r.po_line_id = pol.po_line_id
                WHERE pol.po_line_id IS NULL
                """
            )
        ).scalar_one()
        assert orphan_receipts == 0


def test_idempotent_import(tmp_path):
    run_import(data_dir=DATA_DIR, reports_dir=tmp_path)
    with SessionLocal() as session:
        for name, (model, expected) in EXPECTED_COUNTS.items():
            actual = session.scalar(select(func.count()).select_from(model))
            assert actual == expected, f"After re-import {name}: expected {expected}, got {actual}"


def test_transaction_rollback_on_failure(tmp_path):
    bad_data = tmp_path / "bad_data"
    shutil.copytree(DATA_DIR / "tables", bad_data / "tables")
    shutil.copytree(DATA_DIR / "bonus", bad_data / "bonus")

    # Corrupt customers.csv header and verify rollback leaves DB intact
    with (bad_data / "tables" / "customers.csv").open("w", encoding="utf-8") as f:
        f.write("bad_col1,bad_col2\n1,2\n")

    with pytest.raises(ValueError, match="header mismatch"):
        run_import(data_dir=bad_data, reports_dir=tmp_path / "reports")

    # Also test mid-transaction failure after customers/vendors are processed
    shutil.copy(DATA_DIR / "tables" / "customers.csv", bad_data / "tables" / "customers.csv")
    with (bad_data / "tables" / "customers.csv").open("a", encoding="utf-8") as f:
        f.write("CUST-TEST-ROLLBACK,Temp Customer,Retail\n")
    with (bad_data / "tables" / "receipts.csv").open("w", encoding="utf-8") as f:
        f.write("wrong_header\n1\n")

    with pytest.raises(ValueError, match="header mismatch"):
        run_import(data_dir=bad_data, reports_dir=tmp_path / "reports")

    with SessionLocal() as session:
        rollback_row = session.scalar(
            select(Customer).where(Customer.customer_id == "CUST-TEST-ROLLBACK")
        )
        assert rollback_row is None

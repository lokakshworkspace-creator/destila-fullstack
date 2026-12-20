from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


# ---------------------------------------------------------------------------
# Master / Dimension Tables
# ---------------------------------------------------------------------------


class Customer(Base):
    __tablename__ = "customers"

    customer_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    segment: Mapped[str] = mapped_column(String(100), nullable=False)
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)

    sales_orders: Mapped[list["SalesOrder"]] = relationship(back_populates="customer")


class Vendor(Base):
    __tablename__ = "vendors"

    vendor_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    country: Mapped[str] = mapped_column(String(100), nullable=False)
    lane: Mapped[str] = mapped_column(String(50), nullable=False)
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)

    purchase_orders: Mapped[list["PurchaseOrder"]] = relationship(back_populates="vendor")


class Person(Base):
    __tablename__ = "people"

    person_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    department: Mapped[str] = mapped_column(String(100), nullable=False)
    role: Mapped[str] = mapped_column(String(100), nullable=False)
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)


class Product(Base):
    __tablename__ = "products"

    product_code: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    uom: Mapped[str] = mapped_column(String(32), nullable=False)
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)


class BomItem(Base):
    __tablename__ = "bom"

    fg_code: Mapped[str] = mapped_column(
        String(64), ForeignKey("products.product_code"), primary_key=True
    )
    rm_code: Mapped[str] = mapped_column(
        String(64), ForeignKey("products.product_code"), primary_key=True
    )
    bom_version: Mapped[int] = mapped_column(Integer, primary_key=True)
    qty_per_fg: Mapped[int] = mapped_column(Integer, nullable=False)
    bom_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)

    fg_product: Mapped["Product"] = relationship(foreign_keys=[fg_code])
    rm_product: Mapped["Product"] = relationship(foreign_keys=[rm_code])


# ---------------------------------------------------------------------------
# Sales & Production Tables
# ---------------------------------------------------------------------------


class SalesOrder(Base):
    __tablename__ = "sales_orders"

    so_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    customer_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("customers.customer_id"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    salesperson_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("people.person_id"), nullable=False, index=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)

    customer: Mapped["Customer"] = relationship(back_populates="sales_orders")
    salesperson: Mapped["Person"] = relationship(foreign_keys=[salesperson_id])
    lines: Mapped[list["SalesOrderLine"]] = relationship(back_populates="sales_order")


class SalesOrderLine(Base):
    __tablename__ = "sales_order_lines"

    so_line_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    so_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("sales_orders.so_id"), nullable=False, index=True
    )
    fg_code: Mapped[str] = mapped_column(
        String(64), ForeignKey("products.product_code"), nullable=False, index=True
    )
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)

    sales_order: Mapped["SalesOrder"] = relationship(back_populates="lines")
    fg_product: Mapped["Product"] = relationship(foreign_keys=[fg_code])


class ProductionPlan(Base):
    __tablename__ = "production_plan"

    plan_line_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    plan_version: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    plan_status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    build_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    so_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("sales_orders.so_id"), nullable=False, index=True
    )
    fg_code: Mapped[str] = mapped_column(
        String(64), ForeignKey("products.product_code"), nullable=False, index=True
    )
    planned_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)

    sales_order: Mapped["SalesOrder"] = relationship(foreign_keys=[so_id])
    fg_product: Mapped["Product"] = relationship(foreign_keys=[fg_code])


class ProductionActual(Base):
    """
    Surrogate PK `id` preserves all 325 rows including 39 repeated
    (build_date, so_id, fg_code) multi-batch/shift combinations.
    """

    __tablename__ = "production_actuals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    build_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    so_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("sales_orders.so_id"), nullable=False, index=True
    )
    fg_code: Mapped[str] = mapped_column(
        String(64), ForeignKey("products.product_code"), nullable=False, index=True
    )
    built_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)

    sales_order: Mapped["SalesOrder"] = relationship(foreign_keys=[so_id])
    fg_product: Mapped["Product"] = relationship(foreign_keys=[fg_code])


# ---------------------------------------------------------------------------
# Procurement, Receiving, Quality & Inventory Tables
# ---------------------------------------------------------------------------


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    po_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    vendor_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("vendors.vendor_id"), nullable=False, index=True
    )
    buyer_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("people.person_id"), nullable=False, index=True
    )
    so_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("sales_orders.so_id"), nullable=False, index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    currency: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)

    vendor: Mapped["Vendor"] = relationship(back_populates="purchase_orders")
    buyer: Mapped["Person"] = relationship(foreign_keys=[buyer_id])
    sales_order: Mapped["SalesOrder"] = relationship(foreign_keys=[so_id])
    lines: Mapped[list["PurchaseOrderLine"]] = relationship(back_populates="purchase_order")


class PurchaseOrderLine(Base):
    """
    Surrogate PK `id` preserves all 2,164 source rows including the 5 exact
    duplicate `po_line_id` rows appended at the end of purchase_order_lines.csv.
    `is_duplicate` marks the 5 redundant copies without silently deleting them.
    """

    __tablename__ = "purchase_order_lines"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    po_line_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    po_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("purchase_orders.po_id"), nullable=False, index=True
    )
    rm_code: Mapped[str] = mapped_column(
        String(64), ForeignKey("products.product_code"), nullable=False, index=True
    )
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    promised_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    qty_received: Mapped[int] = mapped_column(Integer, nullable=False)
    is_duplicate: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)

    purchase_order: Mapped["PurchaseOrder"] = relationship(back_populates="lines")
    rm_product: Mapped["Product"] = relationship(foreign_keys=[rm_code])


class Receipt(Base):
    """
    `po_line_id` is indexed and validated against `purchase_order_lines.po_line_id`
    by the ETL pipeline (no DB-level FK because `po_line_id` is non-unique in source).
    """

    __tablename__ = "receipts"

    receipt_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    po_line_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    gate_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    grn_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)

    quality_check: Mapped[Optional["QualityCheck"]] = relationship(
        back_populates="receipt", uselist=False
    )


class QualityCheck(Base):
    __tablename__ = "quality_checks"

    receipt_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("receipts.receipt_id"), primary_key=True
    )
    checked_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    qty_passed: Mapped[int] = mapped_column(Integer, nullable=False)
    qty_rejected: Mapped[int] = mapped_column(Integer, nullable=False)
    checked_by: Mapped[str] = mapped_column(
        String(32), ForeignKey("people.person_id"), nullable=False, index=True
    )
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)

    receipt: Mapped["Receipt"] = relationship(back_populates="quality_check")
    inspector: Mapped["Person"] = relationship(foreign_keys=[checked_by])


class InventorySnapshot(Base):
    __tablename__ = "inventory_snapshots"
    __table_args__ = (
        Index(
            "uq_inventory_snapshot_key",
            "snapshot_date",
            "rm_code",
            text("COALESCE(so_id, '')"),
            unique=True,
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    rm_code: Mapped[str] = mapped_column(
        String(64), ForeignKey("products.product_code"), nullable=False, index=True
    )
    so_id: Mapped[Optional[str]] = mapped_column(
        String(32), ForeignKey("sales_orders.so_id"), nullable=True, index=True
    )
    qty_usable: Mapped[int] = mapped_column(Integer, nullable=False)
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)

    rm_product: Mapped["Product"] = relationship(foreign_keys=[rm_code])
    sales_order: Mapped[Optional["SalesOrder"]] = relationship(foreign_keys=[so_id])


# ---------------------------------------------------------------------------
# Bonus Table: Value Chain Inbox
# ---------------------------------------------------------------------------


class ValueChainInbox(Base):
    __tablename__ = "value_chain_inbox"
    __table_args__ = (
        UniqueConstraint(
            "so_id",
            "fg_code",
            "build_date",
            "rm_code",
            name="uq_vci_natural_key",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer: Mapped[str] = mapped_column(String(255), nullable=False)
    so_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("sales_orders.so_id"), nullable=False, index=True
    )
    so_due_date: Mapped[date] = mapped_column(Date, nullable=False)
    so_value: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    fg_code: Mapped[str] = mapped_column(
        String(64), ForeignKey("products.product_code"), nullable=False, index=True
    )
    fg_name: Mapped[str] = mapped_column(String(255), nullable=False)
    build_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    planned_qty: Mapped[int] = mapped_column(Integer, nullable=False)
    value_at_risk: Mapped[Optional[Decimal]] = mapped_column(Numeric(14, 2), nullable=True)
    rm_code: Mapped[str] = mapped_column(
        String(64), ForeignKey("products.product_code"), nullable=False, index=True
    )
    rm_name: Mapped[str] = mapped_column(String(255), nullable=False)
    qty_needed: Mapped[int] = mapped_column(Integer, nullable=False)
    qty_usable: Mapped[int] = mapped_column(Integer, nullable=False)
    stage: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    owner: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    days_in_stage: Mapped[int] = mapped_column(Integer, nullable=False)
    root_cause: Mapped[str] = mapped_column(String(100), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    vendor: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    po_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    source_row_number: Mapped[int] = mapped_column(Integer, nullable=False)

    sales_order: Mapped["SalesOrder"] = relationship(foreign_keys=[so_id])
    fg_product: Mapped["Product"] = relationship(foreign_keys=[fg_code])
    rm_product: Mapped["Product"] = relationship(foreign_keys=[rm_code])


# ---------------------------------------------------------------------------
# ETL Audit & Data-Quality Tracking Tables
# ---------------------------------------------------------------------------


class EtlImportRun(Base):
    __tablename__ = "etl_import_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    total_files: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    summary_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    issues: Mapped[list["EtlDataQualityIssue"]] = relationship(
        back_populates="import_run", cascade="all, delete-orphan"
    )


class EtlDataQualityIssue(Base):
    __tablename__ = "etl_data_quality_issues"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    import_run_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("etl_import_runs.id", ondelete="CASCADE"), nullable=False, index=True
    )
    table_name: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    source_file: Mapped[str] = mapped_column(String(255), nullable=False)
    source_row_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    record_identifier: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    issue_type: Mapped[str] = mapped_column(String(64), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)

    import_run: Mapped["EtlImportRun"] = relationship(back_populates="issues")


class ChaseRecommendationState(Base):
    """
    Persists user-managed workflow statuses for dynamically generated chase
    recommendations so status updates survive recommendation regenerations.
    """

    __tablename__ = "chase_recommendation_states"

    chase_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Open", index=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)


class InboxWorkflowState(Base):
    """
    Separate workflow-state table linked to immutable `value_chain_inbox` source records.
    """

    __tablename__ = "inbox_workflow_states"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    inbox_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("value_chain_inbox.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="Open", index=True)
    assigned_owner: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    internal_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_by: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    inbox_item: Mapped["ValueChainInbox"] = relationship()

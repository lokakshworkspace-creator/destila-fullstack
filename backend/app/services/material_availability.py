from dataclasses import dataclass, field
from datetime import date, datetime, time
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    InventorySnapshot,
    Person,
    PurchaseOrder,
    PurchaseOrderLine,
    QualityCheck,
    Receipt,
    Vendor,
)


@dataclass
class PoLineSupplyInfo:
    po_id: str
    po_line_id: str
    so_id: str
    rm_code: str
    vendor_id: str
    vendor_name: str
    buyer_id: str
    buyer_name: str
    po_status: str
    promised_date: date
    ordered_qty: int
    received_as_of: int
    open_qty: int
    in_qc_qty: int
    rejected_qty: int
    receipt_ids: list[str] = field(default_factory=list)


@dataclass
class MaterialAvailabilityState:
    as_of: date
    latest_snapshot_date: Optional[date]
    # Free (unallocated) usable stock: rm_code -> qty
    free_stock: dict[str, int]
    # Order-reserved usable stock: (so_id, rm_code) -> qty
    reserved_stock: dict[tuple[str, str], int]
    # RMs that actually have at least one snapshot row on latest_snapshot_date
    rms_with_snapshot: set[str]
    # Procurement & QC supply details keyed by (so_id, rm_code)
    po_supply_by_so_rm: dict[tuple[str, str], list[PoLineSupplyInfo]]


def load_material_availability(session: Session, as_of: date) -> MaterialAvailabilityState:
    """
    Build material availability as of `as_of` without future leakage or
    double-counting receipts already captured in the latest inventory snapshot.
    """
    latest_snap_date: Optional[date] = session.scalar(
        select(func.max(InventorySnapshot.snapshot_date)).where(
            InventorySnapshot.snapshot_date <= as_of
        )
    )

    free_stock: dict[str, int] = {}
    reserved_stock: dict[tuple[str, str], int] = {}
    rms_with_snapshot: set[str] = set()

    if latest_snap_date is not None:
        snap_rows = session.execute(
            select(
                InventorySnapshot.rm_code,
                InventorySnapshot.so_id,
                InventorySnapshot.qty_usable,
            ).where(InventorySnapshot.snapshot_date == latest_snap_date)
        ).all()
        for rm_code, so_id, qty_usable in snap_rows:
            rms_with_snapshot.add(rm_code)
            if so_id is None:
                free_stock[rm_code] = free_stock.get(rm_code, 0) + qty_usable
            else:
                key = (so_id, rm_code)
                reserved_stock[key] = reserved_stock.get(key, 0) + qty_usable

    as_of_end = datetime.combine(as_of, time(23, 59, 59))
    vendors = {v.vendor_id: v.name for v in session.scalars(select(Vendor)).all()}
    people = {p.person_id: p.name for p in session.scalars(select(Person)).all()}

    # Load all POs created on or before `as_of` and their non-duplicate lines
    po_rows = session.execute(
        select(
            PurchaseOrder.po_id,
            PurchaseOrder.so_id,
            PurchaseOrder.vendor_id,
            PurchaseOrder.buyer_id,
            PurchaseOrder.status,
            PurchaseOrder.approved_at,
            PurchaseOrderLine.po_line_id,
            PurchaseOrderLine.rm_code,
            PurchaseOrderLine.qty,
            PurchaseOrderLine.promised_date,
        )
        .join(PurchaseOrderLine, PurchaseOrderLine.po_id == PurchaseOrder.po_id)
        .where(
            PurchaseOrderLine.is_duplicate.is_(False),
            PurchaseOrder.created_at <= as_of_end,
        )
    ).all()

    # Load receipts <= as_of and their QC <= as_of
    rec_rows = session.execute(
        select(
            Receipt.receipt_id,
            Receipt.po_line_id,
            Receipt.grn_date,
            Receipt.qty,
            QualityCheck.checked_at,
            QualityCheck.qty_passed,
            QualityCheck.qty_rejected,
        )
        .outerjoin(
            QualityCheck,
            (QualityCheck.receipt_id == Receipt.receipt_id)
            & (QualityCheck.checked_at <= as_of_end),
        )
        .where(Receipt.grn_date <= as_of)
    ).all()

    rec_by_pol: dict[str, list[tuple]] = {}
    for row in rec_rows:
        rec_by_pol.setdefault(row.po_line_id, []).append(row)

    po_supply_by_so_rm: dict[tuple[str, str], list[PoLineSupplyInfo]] = {}

    for (
        po_id,
        so_id,
        vendor_id,
        buyer_id,
        po_status,
        approved_at,
        po_line_id,
        rm_code,
        ordered_qty,
        promised_date,
    ) in po_rows:
        # Determine effective PO status as of `as_of`
        effective_status = po_status
        if po_status == "approved" and approved_at is not None and approved_at > as_of_end:
            effective_status = "draft"

        recs = rec_by_pol.get(po_line_id, [])
        received_as_of = 0
        in_qc_qty = 0
        rejected_qty = 0
        receipt_ids: list[str] = []

        for receipt_id, _pol, grn_date, rec_qty, checked_at, qty_passed, qty_rejected in recs:
            received_as_of += rec_qty
            receipt_ids.append(receipt_id)
            if checked_at is None:
                in_qc_qty += rec_qty
            else:
                rejected_qty += qty_rejected or 0
                # Incremental QC-passed stock since latest_snap_date
                if effective_status == "approved":
                    if latest_snap_date is None or checked_at.date() > latest_snap_date:
                        key = (so_id, rm_code)
                        reserved_stock[key] = reserved_stock.get(key, 0) + (qty_passed or 0)

        open_qty = max(0, ordered_qty - received_as_of)
        info = PoLineSupplyInfo(
            po_id=po_id,
            po_line_id=po_line_id,
            so_id=so_id,
            rm_code=rm_code,
            vendor_id=vendor_id,
            vendor_name=vendors.get(vendor_id, vendor_id),
            buyer_id=buyer_id,
            buyer_name=people.get(buyer_id, buyer_id),
            po_status=effective_status,
            promised_date=promised_date,
            ordered_qty=ordered_qty,
            received_as_of=received_as_of,
            open_qty=open_qty,
            in_qc_qty=in_qc_qty,
            rejected_qty=rejected_qty,
            receipt_ids=receipt_ids,
        )
        po_supply_by_so_rm.setdefault((so_id, rm_code), []).append(info)

    return MaterialAvailabilityState(
        as_of=as_of,
        latest_snapshot_date=latest_snap_date,
        free_stock=free_stock,
        reserved_stock=reserved_stock,
        rms_with_snapshot=rms_with_snapshot,
        po_supply_by_so_rm=po_supply_by_so_rm,
    )

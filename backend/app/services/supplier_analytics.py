from datetime import date
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import PurchaseOrder, PurchaseOrderLine, Receipt, Vendor
from app.schemas.readiness import SupplierPerformanceItem


def compute_supplier_performance(
    session: Session,
    as_of: date,
) -> dict[str, SupplierPerformanceItem]:
    """
    Compute historical vendor delivery performance using only receipts and POs
    dated on or before `as_of` (no future leakage).
    """
    vendors = {
        v.vendor_id: v
        for v in session.scalars(select(Vendor)).all()
    }

    rows = session.execute(
        select(
            PurchaseOrder.vendor_id,
            PurchaseOrderLine.po_line_id,
            PurchaseOrderLine.qty,
            PurchaseOrderLine.promised_date,
            Receipt.grn_date,
            Receipt.qty.label("rec_qty"),
        )
        .join(PurchaseOrderLine, PurchaseOrderLine.po_id == PurchaseOrder.po_id)
        .join(Receipt, Receipt.po_line_id == PurchaseOrderLine.po_line_id)
        .where(
            PurchaseOrderLine.is_duplicate.is_(False),
            PurchaseOrder.status == "approved",
            Receipt.grn_date <= as_of,
            PurchaseOrderLine.promised_date <= as_of,
        )
    ).all()

    line_stats: dict[str, dict] = {}
    for vendor_id, po_line_id, ordered_qty, promised_date, grn_date, rec_qty in rows:
        entry = line_stats.setdefault(
            po_line_id,
            {
                "vendor_id": vendor_id,
                "ordered_qty": ordered_qty,
                "promised_date": promised_date,
                "max_grn_date": grn_date,
                "total_received": 0,
            },
        )
        entry["total_received"] += rec_qty
        if grn_date > entry["max_grn_date"]:
            entry["max_grn_date"] = grn_date

    agg: dict[str, dict] = {}
    for entry in line_stats.values():
        if entry["total_received"] < entry["ordered_qty"]:
            continue
        vid = entry["vendor_id"]
        delay = (entry["max_grn_date"] - entry["promised_date"]).days
        stat = agg.setdefault(vid, {"completed": 0, "on_time": 0, "delay_sum": 0})
        stat["completed"] += 1
        if delay <= 0:
            stat["on_time"] += 1
        stat["delay_sum"] += max(0, delay)

    result: dict[str, SupplierPerformanceItem] = {}
    for vid, v in vendors.items():
        stat = agg.get(vid, {"completed": 0, "on_time": 0, "delay_sum": 0})
        completed = stat["completed"]
        on_time = stat["on_time"]
        result[vid] = SupplierPerformanceItem(
            vendor_id=vid,
            vendor_name=v.name,
            lane=v.lane,
            completed_lines=completed,
            on_time_lines=on_time,
            on_time_rate=round((on_time / completed) * 100.0, 2) if completed > 0 else 0.0,
            avg_delay_days=round(stat["delay_sum"] / completed, 2) if completed > 0 else 0.0,
        )
    return result

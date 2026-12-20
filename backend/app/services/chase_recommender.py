from datetime import date
from typing import Optional


def build_recommendation_text(
    blocker_type: str,
    material_code: Optional[str],
    fg_code: Optional[str],
    po_id: Optional[str],
    vendor_name: Optional[str],
    buyer_name: Optional[str],
    shortage_qty: Optional[int],
    pending_qty: Optional[int],
    expected_delivery_date: Optional[date],
    days_overdue: int,
    affected_order_count: int,
    affected_production_qty: int,
) -> tuple[str, str]:
    """Return (recommended_action, recommendation_reason) grounded in actual fields."""
    mat = material_code or fg_code or "item"
    vendor_label = vendor_name or "supplier"
    buyer_label = f" (Buyer: {buyer_name})" if buyer_name else ""

    if blocker_type == "no_po_raised":
        qty_txt = f"{shortage_qty} units of " if shortage_qty is not None else ""
        action = f"Raise a purchase order for {qty_txt}{mat}."
        reason = (
            f"No PO exists for {mat}, blocking {affected_production_qty} planned FG units "
            f"across {affected_order_count} sales order(s)."
        )
    elif blocker_type == "po_awaiting_approval":
        action = f"Obtain approval for draft PO {po_id} ({vendor_label}){buyer_label}."
        reason = (
            f"PO {po_id} for {pending_qty or shortage_qty or 0} units of {mat} is in draft status "
            f"and cannot be counted as confirmed supply for {affected_order_count} order(s)."
        )
    elif blocker_type == "supplier_delivery_overdue":
        action = f"Escalate overdue PO {po_id} with {vendor_label}{buyer_label} for immediate dispatch."
        reason = (
            f"PO {po_id} for {mat} is {days_overdue} day(s) past promised date {expected_delivery_date} "
            f"with {pending_qty} units still open, impacting {affected_production_qty} FG units."
        )
    elif blocker_type == "partial_receipt":
        action = f"Follow up with {vendor_label} on balance {pending_qty} units for PO {po_id}{buyer_label}."
        reason = (
            f"PO {po_id} for {mat} is partially received; {pending_qty} units remain open "
            f"across {affected_order_count} order(s)."
        )
    elif blocker_type == "quality_inspection_pending":
        po_txt = f" (PO {po_id})" if po_id else ""
        action = f"Expedite pending IQC inspection with Quality team for {mat}{po_txt}."
        reason = (
            f"Received quantity for {mat} is awaiting quality inspection and cannot be released "
            f"to stores, blocking {affected_production_qty} FG units."
        )
    elif blocker_type == "quality_inspection_failed":
        po_txt = f" on PO {po_id} with {vendor_label}" if po_id else ""
        action = f"Initiate quality investigation and replacement for rejected {mat}{po_txt}."
        reason = (
            f"Material {mat} failed incoming quality inspection, leaving a shortage of "
            f"{shortage_qty or 0} units across {affected_order_count} order(s)."
        )
    elif blocker_type == "no_approved_bom":
        action = f"Follow up with NPD/Design team to approve BOM for {fg_code}."
        reason = (
            f"BOM for finished good {fg_code} is still pending approval, blocking "
            f"{affected_production_qty} planned units across {affected_order_count} order(s)."
        )
    elif blocker_type == "bom_not_found":
        action = f"Create and approve BOM for finished good {fg_code} with NPD team."
        reason = (
            f"No BOM exists for {fg_code}, preventing material readiness verification for "
            f"{affected_production_qty} planned units."
        )
    elif blocker_type == "within_lead_time":
        action = f"Monitor PO {po_id} ({vendor_label}) ahead of promised delivery {expected_delivery_date}."
        reason = (
            f"PO {po_id} for {mat} is within supplier lead time (promised {expected_delivery_date}), "
            f"but current on-hand stock is short for {affected_order_count} upcoming order(s)."
        )
    elif blocker_type == "inventory_snapshot_missing":
        action = f"Verify physical stock count with Stores for {mat} (missing inventory snapshot)."
        reason = (
            f"No inventory snapshot record exists for {mat}, leaving {affected_production_qty} "
            f"planned FG units unconfirmed across {affected_order_count} order(s)."
        )
    else:
        action = f"Review material shortage and procurement coverage for {mat}."
        reason = (
            f"Shortage of {shortage_qty or 0} units of {mat} affects {affected_production_qty} "
            f"planned FG units across {affected_order_count} order(s)."
        )

    return action, reason

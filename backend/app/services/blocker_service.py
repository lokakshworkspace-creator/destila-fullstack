from datetime import date
from typing import Optional

from app.schemas.readiness import BlockerItem, MaterialRequirementReadiness
from app.services.material_availability import PoLineSupplyInfo


def build_material_blockers(
    as_of: date,
    plan_line_id: str,
    so_id: str,
    fg_code: str,
    build_date: date,
    mat: MaterialRequirementReadiness,
    po_infos: list[PoLineSupplyInfo],
) -> list[BlockerItem]:
    if mat.shortage_qty <= 0:
        return []

    blockers: list[BlockerItem] = []

    if not mat.inventory_known:
        blockers.append(
            BlockerItem(
                blocker_type="inventory_snapshot_missing",
                severity="Warning",
                plan_line_id=plan_line_id,
                so_id=so_id,
                fg_code=fg_code,
                rm_code=mat.rm_code,
                shortage_qty=mat.shortage_qty,
                relevant_date=as_of,
                explanation=(
                    f"No inventory snapshot record for {mat.rm_code} on or before {as_of}; "
                    f"shortage of {mat.shortage_qty} units cannot be covered from known stock."
                ),
            )
        )

    if mat.in_qc_qty > 0:
        first_po = po_infos[0] if po_infos else None
        blockers.append(
            BlockerItem(
                blocker_type="quality_inspection_pending",
                severity="Warning",
                plan_line_id=plan_line_id,
                so_id=so_id,
                fg_code=fg_code,
                rm_code=mat.rm_code,
                shortage_qty=mat.shortage_qty,
                po_id=first_po.po_id if first_po else None,
                vendor_id=first_po.vendor_id if first_po else None,
                vendor_name=first_po.vendor_name if first_po else None,
                relevant_date=build_date,
                explanation=(
                    f"{mat.in_qc_qty} units of {mat.rm_code} received for {so_id} "
                    f"are awaiting quality inspection (IQC pending)."
                ),
            )
        )

    if mat.rejected_qc_qty > 0:
        first_po = po_infos[0] if po_infos else None
        blockers.append(
            BlockerItem(
                blocker_type="quality_inspection_failed",
                severity="Critical",
                plan_line_id=plan_line_id,
                so_id=so_id,
                fg_code=fg_code,
                rm_code=mat.rm_code,
                shortage_qty=mat.shortage_qty,
                po_id=first_po.po_id if first_po else None,
                vendor_id=first_po.vendor_id if first_po else None,
                vendor_name=first_po.vendor_name if first_po else None,
                relevant_date=build_date,
                explanation=(
                    f"{mat.rejected_qc_qty} units of {mat.rm_code} failed quality inspection "
                    f"for {so_id}, leaving a shortage of {mat.shortage_qty}."
                ),
            )
        )

    draft_pos = [p for p in po_infos if p.po_status == "draft" and p.open_qty > 0]
    if draft_pos:
        p = draft_pos[0]
        blockers.append(
            BlockerItem(
                blocker_type="po_awaiting_approval",
                severity="Critical" if build_date <= as_of else "Warning",
                plan_line_id=plan_line_id,
                so_id=so_id,
                fg_code=fg_code,
                rm_code=mat.rm_code,
                shortage_qty=mat.shortage_qty,
                po_id=p.po_id,
                vendor_id=p.vendor_id,
                vendor_name=p.vendor_name,
                relevant_date=p.promised_date,
                explanation=(
                    f"PO {p.po_id} ({p.vendor_name}) for {mat.rm_code} ({mat.draft_po_qty} units) "
                    f"is in draft status awaiting approval."
                ),
            )
        )

    approved_open_pos = [p for p in po_infos if p.po_status == "approved" and p.open_qty > 0]
    overdue_pos = [p for p in approved_open_pos if p.promised_date < as_of]
    partial_pos = [p for p in approved_open_pos if p.received_as_of > 0]

    if overdue_pos:
        p = overdue_pos[0]
        blockers.append(
            BlockerItem(
                blocker_type="supplier_delivery_overdue",
                severity="Critical",
                plan_line_id=plan_line_id,
                so_id=so_id,
                fg_code=fg_code,
                rm_code=mat.rm_code,
                shortage_qty=mat.shortage_qty,
                po_id=p.po_id,
                vendor_id=p.vendor_id,
                vendor_name=p.vendor_name,
                relevant_date=p.promised_date,
                explanation=(
                    f"Approved PO {p.po_id} ({p.vendor_name}) for {mat.rm_code} has "
                    f"{p.open_qty} open units overdue since {p.promised_date}."
                ),
            )
        )
    elif partial_pos:
        p = partial_pos[0]
        blockers.append(
            BlockerItem(
                blocker_type="partial_receipt",
                severity="Warning",
                plan_line_id=plan_line_id,
                so_id=so_id,
                fg_code=fg_code,
                rm_code=mat.rm_code,
                shortage_qty=mat.shortage_qty,
                po_id=p.po_id,
                vendor_id=p.vendor_id,
                vendor_name=p.vendor_name,
                relevant_date=p.promised_date,
                explanation=(
                    f"PO {p.po_id} ({p.vendor_name}) for {mat.rm_code} is partially received "
                    f"({p.received_as_of}/{p.ordered_qty}); {p.open_qty} units pending."
                ),
            )
        )

    if not po_infos:
        blockers.append(
            BlockerItem(
                blocker_type="no_po_raised",
                severity="Critical" if build_date <= as_of else "Warning",
                plan_line_id=plan_line_id,
                so_id=so_id,
                fg_code=fg_code,
                rm_code=mat.rm_code,
                shortage_qty=mat.shortage_qty,
                relevant_date=build_date,
                explanation=(
                    f"No PO raised for {so_id} / {mat.rm_code}; "
                    f"shortage of {mat.shortage_qty} units against required {mat.required_qty}."
                ),
            )
        )
    elif not blockers:
        p = approved_open_pos[0] if approved_open_pos else po_infos[0]
        blockers.append(
            BlockerItem(
                blocker_type="raw_material_shortage",
                severity="Watch" if approved_open_pos else "Warning",
                plan_line_id=plan_line_id,
                so_id=so_id,
                fg_code=fg_code,
                rm_code=mat.rm_code,
                shortage_qty=mat.shortage_qty,
                po_id=p.po_id,
                vendor_id=p.vendor_id,
                vendor_name=p.vendor_name,
                relevant_date=p.promised_date,
                explanation=(
                    f"Shortage of {mat.shortage_qty} units of {mat.rm_code} "
                    f"(required {mat.required_qty}, usable {mat.usable_available_qty})."
                ),
            )
        )

    return blockers


def build_bom_blocker(
    plan_line_id: str,
    so_id: str,
    fg_code: str,
    build_date: date,
    bom_status: str,
) -> BlockerItem:
    if bom_status == "pending":
        return BlockerItem(
            blocker_type="no_approved_bom",
            severity="Critical",
            plan_line_id=plan_line_id,
            so_id=so_id,
            fg_code=fg_code,
            relevant_date=build_date,
            explanation=f"BOM for {fg_code} is pending approval; material requirements cannot be confirmed.",
        )
    return BlockerItem(
        blocker_type="bom_not_found",
        severity="Critical",
        plan_line_id=plan_line_id,
        so_id=so_id,
        fg_code=fg_code,
        relevant_date=build_date,
        explanation=f"No BOM found for {fg_code}; material requirements are unknown.",
    )

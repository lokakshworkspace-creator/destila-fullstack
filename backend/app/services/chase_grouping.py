import hashlib
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Optional

from app.schemas.chase import AffectedOrderDetail
from app.schemas.readiness import BlockerItem, PlanLineReadiness
from app.services.material_availability import MaterialAvailabilityState, PoLineSupplyInfo


def make_chase_id(key_parts: tuple[str, ...]) -> str:
    digest = hashlib.sha256("|".join(key_parts).encode("utf-8")).hexdigest()[:16]
    return f"CHS-{digest}"


@dataclass
class ConsolidatedChaseGroup:
    chase_id: str
    blocker_type: str
    material_code: Optional[str]
    material_description: Optional[str]
    fg_code: Optional[str]
    po_id: Optional[str]
    po_line_id: Optional[str]
    vendor_id: Optional[str]
    vendor_name: Optional[str]
    buyer_id: Optional[str]
    buyer_name: Optional[str]
    ordered_qty: Optional[int] = None
    received_qty: Optional[int] = None
    pending_qty: Optional[int] = None
    expected_delivery_date: Optional[date] = None
    days_overdue: int = 0
    required_qty: int = 0
    available_qty: int = 0
    shortage_qty: int = 0
    completely_blocks_line: bool = False
    earliest_build_date: Optional[date] = None
    affected_orders: list[AffectedOrderDetail] = field(default_factory=list)
    seen_plan_lines: set[str] = field(default_factory=set)
    seen_so_rm_avail: set[tuple[str, str]] = field(default_factory=set)
    has_missing_price: bool = False
    known_value_at_risk: Decimal = Decimal("0.00")


def _resolve_effective_blocker_type(
    blocker: BlockerItem,
    po_info: Optional[PoLineSupplyInfo],
    as_of: date,
) -> str:
    if blocker.blocker_type == "raw_material_shortage" and po_info is not None:
        if po_info.po_status == "approved" and po_info.open_qty > 0 and po_info.promised_date >= as_of:
            return "within_lead_time"
    return blocker.blocker_type


def group_blockers_into_chases(
    as_of: date,
    lines: list[PlanLineReadiness],
    availability: MaterialAvailabilityState,
    product_names: dict[str, str],
) -> list[ConsolidatedChaseGroup]:
    """
    Consolidate line-level blockers into deduplicated chase groups while
    preserving full drill-down to affected sales orders and plan lines.
    """
    groups: dict[str, ConsolidatedChaseGroup] = {}

    for line in lines:
        mat_by_rm = {m.rm_code: m for m in line.materials}
        for b in line.blockers:
            # Cancelled SOs are excluded from confirmed PRS, not actionable procurement chases
            if b.blocker_type == "cancelled_sales_order":
                continue

            po_info: Optional[PoLineSupplyInfo] = None
            if b.so_id and b.rm_code:
                candidates = availability.po_supply_by_so_rm.get((b.so_id, b.rm_code), [])
                if b.po_id:
                    po_info = next((c for c in candidates if c.po_id == b.po_id), candidates[0] if candidates else None)
                elif candidates:
                    po_info = candidates[0]

            eff_type = _resolve_effective_blocker_type(b, po_info, as_of)

            # Build deterministic canonical grouping key
            if eff_type in ("no_approved_bom", "bom_not_found"):
                key_parts = ("BOM", eff_type, line.fg_code)
            elif po_info is not None and eff_type in (
                "po_awaiting_approval",
                "supplier_delivery_overdue",
                "partial_receipt",
                "quality_inspection_pending",
                "quality_inspection_failed",
                "within_lead_time",
            ):
                key_parts = ("PO", eff_type, po_info.po_id, po_info.po_line_id, po_info.vendor_id)
            else:
                key_parts = ("RM", eff_type, b.rm_code or line.fg_code)

            chase_id = make_chase_id(key_parts)

            if chase_id not in groups:
                days_overdue = 0
                if po_info is not None and po_info.po_status == "approved" and po_info.open_qty > 0:
                    days_overdue = max(0, (as_of - po_info.promised_date).days)

                groups[chase_id] = ConsolidatedChaseGroup(
                    chase_id=chase_id,
                    blocker_type=eff_type,
                    material_code=b.rm_code,
                    material_description=product_names.get(b.rm_code, b.rm_code) if b.rm_code else None,
                    fg_code=line.fg_code if eff_type in ("no_approved_bom", "bom_not_found") else None,
                    po_id=po_info.po_id if po_info else b.po_id,
                    po_line_id=po_info.po_line_id if po_info else None,
                    vendor_id=po_info.vendor_id if po_info else b.vendor_id,
                    vendor_name=po_info.vendor_name if po_info else b.vendor_name,
                    buyer_id=po_info.buyer_id if po_info else None,
                    buyer_name=po_info.buyer_name if po_info else None,
                    ordered_qty=po_info.ordered_qty if po_info else None,
                    received_qty=po_info.received_as_of if po_info else None,
                    pending_qty=po_info.open_qty if po_info else None,
                    expected_delivery_date=po_info.promised_date if po_info else b.relevant_date,
                    days_overdue=days_overdue,
                )

            grp = groups[chase_id]
            if grp.earliest_build_date is None or line.build_date < grp.earliest_build_date:
                grp.earliest_build_date = line.build_date

            if line.total_buildable_qty == 0:
                grp.completely_blocks_line = True

            mat = mat_by_rm.get(b.rm_code) if b.rm_code else None

            # Avoid double-counting the same plan line inside one consolidated group
            if line.plan_line_id not in grp.seen_plan_lines:
                grp.seen_plan_lines.add(line.plan_line_id)
                if mat is not None:
                    grp.required_qty += mat.required_qty
                    grp.available_qty += mat.usable_available_qty
                    grp.shortage_qty += mat.shortage_qty
                if line.value_at_risk is None:
                    grp.has_missing_price = True
                else:
                    grp.known_value_at_risk += line.value_at_risk

                grp.affected_orders.append(
                    AffectedOrderDetail(
                        so_id=line.so_id,
                        customer_name=line.customer_name,
                        fg_code=line.fg_code,
                        plan_line_id=line.plan_line_id,
                        build_date=line.build_date,
                        planned_qty=line.planned_qty,
                        unbuildable_qty=line.unbuildable_qty,
                        required_qty=mat.required_qty if mat else None,
                        shortage_qty=mat.shortage_qty if mat else None,
                        value_at_risk=line.value_at_risk,
                    )
                )

    return list(groups.values())

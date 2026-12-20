from datetime import date
from decimal import Decimal
from typing import Optional

from app.schemas.readiness import (
    BlockerItem,
    MaterialRequirementReadiness,
    PlanLineReadiness,
)
from app.services.blocker_service import build_bom_blocker, build_material_blockers
from app.services.material_availability import MaterialAvailabilityState


def calculate_plan_line_readiness(
    as_of: date,
    sorted_plan_rows: list[dict],
    bom_by_fg: dict[str, list[dict]],
    actuals_by_so_fg: dict[tuple[str, str], int],
    availability: MaterialAvailabilityState,
    product_names: dict[str, str],
) -> list[PlanLineReadiness]:
    """
    Deterministically allocate completed actuals and usable raw materials across
    eligible production plan lines sorted by (build_date, due_date, so_id, plan_line_id).
    """
    # Mutable working copies of available stock pools so no RM is double-counted
    reserved_pool = dict(availability.reserved_stock)
    free_pool = dict(availability.free_stock)
    remaining_actuals = dict(actuals_by_so_fg)

    results: list[PlanLineReadiness] = []

    for row in sorted_plan_rows:
        plan_line_id: str = row["plan_line_id"]
        so_id: str = row["so_id"]
        fg_code: str = row["fg_code"]
        planned_qty: int = row["planned_qty"]
        build_date: date = row["build_date"]
        unit_price: Optional[Decimal] = row["unit_price"]

        # 1. Attribute completed production chronologically without double-counting
        act_key = (so_id, fg_code)
        avail_actual = remaining_actuals.get(act_key, 0)
        completed_qty = min(planned_qty, max(0, avail_actual))
        remaining_actuals[act_key] = max(0, avail_actual - completed_qty)
        remaining_qty = max(0, planned_qty - completed_qty)

        bom_lines = bom_by_fg.get(fg_code, [])
        approved_bom = [b for b in bom_lines if b["bom_status"] == "approved"]
        if not bom_lines:
            bom_status = "missing"
        elif not approved_bom:
            bom_status = "pending"
        else:
            bom_status = "approved"

        materials: list[MaterialRequirementReadiness] = []
        blockers: list[BlockerItem] = []

        if remaining_qty == 0:
            remaining_buildable_qty = 0
        elif bom_status != "approved":
            remaining_buildable_qty = 0
            blockers.append(
                build_bom_blocker(plan_line_id, so_id, fg_code, build_date, bom_status)
            )
        else:
            # Check how many units of each RM are available in reserved + free pools
            per_rm_alloc: list[tuple[dict, int, int, int]] = []
            max_buildable = remaining_qty

            for b in approved_bom:
                rm_code = b["rm_code"]
                qty_per_fg = b["qty_per_fg"]
                req_qty = remaining_qty * qty_per_fg

                res_avail = reserved_pool.get((so_id, rm_code), 0)
                free_avail = free_pool.get(rm_code, 0)
                total_avail = res_avail + free_avail
                usable_for_line = min(req_qty, total_avail)

                possible_fg = usable_for_line // qty_per_fg if qty_per_fg > 0 else 0
                if possible_fg < max_buildable:
                    max_buildable = possible_fg

                per_rm_alloc.append((b, req_qty, res_avail, free_avail))

            remaining_buildable_qty = max(0, max_buildable)

            # Consume ONLY the RMs actually needed for `remaining_buildable_qty`
            # so bottlenecked lines do not starve downstream orders of non-bottleneck RMs.
            for b, req_qty, res_avail, free_avail in per_rm_alloc:
                rm_code = b["rm_code"]
                qty_per_fg = b["qty_per_fg"]
                consumed_qty = remaining_buildable_qty * qty_per_fg

                from_res = min(consumed_qty, res_avail)
                from_free = consumed_qty - from_res
                reserved_pool[(so_id, rm_code)] = res_avail - from_res
                free_pool[rm_code] = free_avail - from_free

                usable_available = min(req_qty, res_avail + free_avail)
                shortage_qty = max(0, req_qty - usable_available)

                po_infos = availability.po_supply_by_so_rm.get((so_id, rm_code), [])
                confirmed_in = sum(p.open_qty for p in po_infos if p.po_status == "approved")
                draft_in = sum(p.open_qty for p in po_infos if p.po_status == "draft")
                in_qc = sum(p.in_qc_qty for p in po_infos)
                rej_qc = sum(p.rejected_qty for p in po_infos)
                po_refs = sorted({p.po_id for p in po_infos})
                rec_refs = sorted({rid for p in po_infos for rid in p.receipt_ids})

                mat = MaterialRequirementReadiness(
                    rm_code=rm_code,
                    rm_name=product_names.get(rm_code, rm_code),
                    qty_per_fg=qty_per_fg,
                    required_qty=req_qty,
                    usable_available_qty=usable_available,
                    shortage_qty=shortage_qty,
                    confirmed_incoming_po_qty=confirmed_in,
                    draft_po_qty=draft_in,
                    in_qc_qty=in_qc,
                    rejected_qc_qty=rej_qc,
                    inventory_known=(rm_code in availability.rms_with_snapshot),
                    po_references=po_refs,
                    receipt_references=rec_refs,
                )
                materials.append(mat)
                if shortage_qty > 0:
                    blockers.extend(
                        build_material_blockers(
                            as_of, plan_line_id, so_id, fg_code, build_date, mat, po_infos
                        )
                    )

        total_buildable_qty = min(planned_qty, completed_qty + remaining_buildable_qty)
        unbuildable_qty = max(0, planned_qty - total_buildable_qty)
        prs = round(
            min(100.0, max(0.0, (total_buildable_qty / planned_qty) * 100.0))
            if planned_qty > 0
            else 0.0,
            2,
        )

        planned_val = (unit_price * planned_qty).quantize(Decimal("0.01")) if unit_price is not None else None
        buildable_val = (unit_price * total_buildable_qty).quantize(Decimal("0.01")) if unit_price is not None else None
        risk_val = (planned_val - buildable_val) if (planned_val is not None and buildable_val is not None) else None

        results.append(
            PlanLineReadiness(
                plan_line_id=plan_line_id,
                plan_version=row["plan_version"],
                plan_status=row["plan_status"],
                build_date=build_date,
                so_id=so_id,
                customer_id=row["customer_id"],
                customer_name=row["customer_name"],
                fg_code=fg_code,
                fg_name=product_names.get(fg_code, fg_code),
                bom_status=bom_status,
                planned_qty=planned_qty,
                completed_qty=completed_qty,
                remaining_qty=remaining_qty,
                remaining_buildable_qty=remaining_buildable_qty,
                total_buildable_qty=total_buildable_qty,
                unbuildable_qty=unbuildable_qty,
                prs=prs,
                unit_price=unit_price,
                planned_value=planned_val,
                buildable_value=buildable_val,
                value_at_risk=risk_val,
                is_blocked=(unbuildable_qty > 0 or len(blockers) > 0),
                materials=materials,
                blockers=blockers,
            )
        )

    return results

from copy import deepcopy
from datetime import date, datetime, time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import QualityCheck, Receipt
from app.schemas.simulator import ScenarioChangeExplanation, ScenarioChangeInput
from app.services.material_availability import MaterialAvailabilityState


def apply_scenario_changes(
    session: Session,
    as_of: date,
    baseline_availability: MaterialAvailabilityState,
    changes: list[ScenarioChangeInput],
    po_lines_by_id: dict[str, dict],
) -> tuple[MaterialAvailabilityState, list[ScenarioChangeExplanation], list[str]]:
    """
    Create an isolated copy of `baseline_availability` and apply hypothetical
    scenario changes without touching any database table or double-counting supply.
    """
    sim_avail = MaterialAvailabilityState(
        as_of=baseline_availability.as_of,
        latest_snapshot_date=baseline_availability.latest_snapshot_date,
        free_stock=dict(baseline_availability.free_stock),
        reserved_stock=dict(baseline_availability.reserved_stock),
        rms_with_snapshot=set(baseline_availability.rms_with_snapshot),
        po_supply_by_so_rm=deepcopy(baseline_availability.po_supply_by_so_rm),
    )

    # Track already-expedited PO lines to prevent double-counting open_qty
    expedited_po_lines: set[str] = set()
    explanations: list[ScenarioChangeExplanation] = []
    assumptions: list[str] = []

    as_of_end = datetime.combine(as_of, time(23, 59, 59))
    latest_snap = baseline_availability.latest_snapshot_date

    # Pre-fetch incremental QC-passed qty per po_line_id for delay_po accuracy
    incremental_qc_by_pol: dict[str, int] = {}
    qc_rows = session.execute(
        select(Receipt.po_line_id, QualityCheck.checked_at, QualityCheck.qty_passed)
        .join(QualityCheck, QualityCheck.receipt_id == Receipt.receipt_id)
        .where(Receipt.grn_date <= as_of, QualityCheck.checked_at <= as_of_end)
    ).all()
    for pol_id, checked_at, qty_passed in qc_rows:
        if latest_snap is None or checked_at.date() > latest_snap:
            incremental_qc_by_pol[pol_id] = incremental_qc_by_pol.get(pol_id, 0) + (qty_passed or 0)

    for idx, ch in enumerate(changes):
        if ch.action_type == "expedite_po":
            meta = po_lines_by_id[ch.po_line_id]  # type: ignore[index]
            so_id = meta["so_id"]
            rm_code = meta["rm_code"]
            po_id = meta["po_id"]
            po_infos = sim_avail.po_supply_by_so_rm.get((so_id, rm_code), [])
            po_info = next((p for p in po_infos if p.po_line_id == ch.po_line_id), None)

            open_qty = po_info.open_qty if po_info else max(0, meta["ordered_qty"] - meta["qty_received"])
            if po_info:
                po_info.promised_date = ch.new_date  # type: ignore[assignment]

            applied = False
            if ch.po_line_id in expedited_po_lines:
                qc_note = "Duplicate expedite on same PO line ignored to prevent double-counting."
                summary = f"PO line {ch.po_line_id} ({rm_code}) was already expedited in this scenario."
            elif ch.new_date <= as_of and ch.assume_qc_passed and open_qty > 0:  # type: ignore[operator]
                key = (so_id, rm_code)
                sim_avail.reserved_stock[key] = sim_avail.reserved_stock.get(key, 0) + open_qty
                sim_avail.rms_with_snapshot.add(rm_code)
                expedited_po_lines.add(ch.po_line_id)  # type: ignore[arg-type]
                applied = True
                qc_note = "Scenario assumption: expedited delivery clears IQC by as-of date."
                assumptions.append(
                    f"PO line {ch.po_line_id} ({rm_code}) expedited to {ch.new_date} (+{open_qty} usable units assumed QC-passed)."
                )
                summary = (
                    f"Expedited {ch.po_line_id} ({po_id}) for {rm_code} from {meta['promised_date']} "
                    f"to {ch.new_date}, adding {open_qty} usable units to {so_id}."
                )
            elif not ch.assume_qc_passed:
                qc_note = "Scenario assumption: expedited delivery has NOT passed IQC; 0 usable units added."
                summary = f"Expedited {ch.po_line_id} ({rm_code}) to {ch.new_date}, but QC-pass was not assumed so stock remains unchanged."
            else:
                qc_note = f"Hypothetical date {ch.new_date} is after as-of cutoff {as_of}; not usable yet."
                summary = (
                    f"Expedited {ch.po_line_id} ({rm_code}) to {ch.new_date}, which is still after "
                    f"as-of date {as_of} (0 usable units added as of {as_of})."
                )

            explanations.append(
                ScenarioChangeExplanation(
                    change_index=idx,
                    action_type=ch.action_type,
                    material_code=rm_code,
                    po_line_id=ch.po_line_id,
                    po_id=po_id,
                    qc_assumption=qc_note,
                    applied_to_as_of_pool=applied,
                    summary=summary,
                )
            )

        elif ch.action_type == "delay_po":
            meta = po_lines_by_id[ch.po_line_id]  # type: ignore[index]
            so_id = meta["so_id"]
            rm_code = meta["rm_code"]
            po_id = meta["po_id"]
            po_infos = sim_avail.po_supply_by_so_rm.get((so_id, rm_code), [])
            po_info = next((p for p in po_infos if p.po_line_id == ch.po_line_id), None)
            if po_info:
                po_info.promised_date = ch.new_date  # type: ignore[assignment]

            inc_qty = incremental_qc_by_pol.get(ch.po_line_id, 0)  # type: ignore[arg-type]
            applied = False
            removed = 0
            if ch.new_date > as_of and inc_qty > 0:  # type: ignore[operator]
                key = (so_id, rm_code)
                cur = sim_avail.reserved_stock.get(key, 0)
                removed = min(cur, inc_qty)
                sim_avail.reserved_stock[key] = cur - removed
                applied = removed > 0
                assumptions.append(
                    f"PO line {ch.po_line_id} delayed to {ch.new_date}; removed {removed} incremental post-snapshot units."
                )

            summary = (
                f"Delayed {ch.po_line_id} ({po_id}) for {rm_code} from {meta['promised_date']} to {ch.new_date}"
                + (f", removing {removed} usable units from {so_id}." if removed > 0 else " (0 incremental units affected as of cutoff).")
            )
            explanations.append(
                ScenarioChangeExplanation(
                    change_index=idx,
                    action_type=ch.action_type,
                    material_code=rm_code,
                    po_line_id=ch.po_line_id,
                    po_id=po_id,
                    qc_assumption="Post-snapshot receipts on delayed PO excluded as of cutoff.",
                    applied_to_as_of_pool=applied,
                    summary=summary,
                )
            )

        elif ch.action_type == "increase_po_qty":
            meta = po_lines_by_id[ch.po_line_id]  # type: ignore[index]
            so_id = meta["so_id"]
            rm_code = meta["rm_code"]
            po_id = meta["po_id"]
            add_qty = ch.quantity or 0
            po_infos = sim_avail.po_supply_by_so_rm.get((so_id, rm_code), [])
            po_info = next((p for p in po_infos if p.po_line_id == ch.po_line_id), None)

            eff_date = po_info.promised_date if po_info else meta["promised_date"]
            eff_status = po_info.po_status if po_info else meta["po_status"]
            if po_info:
                po_info.ordered_qty += add_qty
                po_info.open_qty += add_qty

            applied = False
            if eff_status == "approved" and eff_date <= as_of and ch.assume_qc_passed:
                key = (so_id, rm_code)
                sim_avail.reserved_stock[key] = sim_avail.reserved_stock.get(key, 0) + add_qty
                sim_avail.rms_with_snapshot.add(rm_code)
                applied = True
                qc_note = "Scenario assumption: increased PO quantity arrives & passes IQC by as-of date."
                assumptions.append(
                    f"PO line {ch.po_line_id} ({rm_code}) increased by +{add_qty} units (assumed received & QC-passed)."
                )
                summary = f"Increased {ch.po_line_id} ({rm_code}) by +{add_qty} usable units for {so_id}."
            else:
                qc_note = (
                    f"PO line {ch.po_line_id} has status='{eff_status}', promised_date={eff_date}; "
                    f"not added to usable stock as of {as_of}."
                )
                summary = f"Increased {ch.po_line_id} ({rm_code}) open quantity by +{add_qty} (not yet usable as of {as_of})."

            explanations.append(
                ScenarioChangeExplanation(
                    change_index=idx,
                    action_type=ch.action_type,
                    material_code=rm_code,
                    po_line_id=ch.po_line_id,
                    po_id=po_id,
                    qc_assumption=qc_note,
                    applied_to_as_of_pool=applied,
                    summary=summary,
                )
            )

        elif ch.action_type == "add_hypothetical_supply":
            rm_code = ch.material_code  # type: ignore[assignment]
            add_qty = ch.quantity or 0
            applied = False
            if ch.new_date <= as_of and ch.assume_qc_passed:  # type: ignore[operator]
                if ch.so_id:
                    key = (ch.so_id, rm_code)
                    sim_avail.reserved_stock[key] = sim_avail.reserved_stock.get(key, 0) + add_qty
                else:
                    sim_avail.free_stock[rm_code] = sim_avail.free_stock.get(rm_code, 0) + add_qty
                sim_avail.rms_with_snapshot.add(rm_code)
                applied = True
                qc_note = "Scenario assumption: hypothetical supply lot passed IQC (not a real receipt)."
                assumptions.append(
                    f"Hypothetical supply: +{add_qty} {rm_code} on {ch.new_date} ({'reserved for ' + ch.so_id if ch.so_id else 'free stock'}, assumed QC-passed)."
                )
                summary = f"Added hypothetical +{add_qty} units of {rm_code} available {ch.new_date}."
            elif not ch.assume_qc_passed:
                qc_note = "Scenario assumption: hypothetical supply has NOT passed IQC; 0 usable units added."
                summary = f"Hypothetical supply +{add_qty} of {rm_code} excluded from usable stock (QC not passed)."
            else:
                qc_note = f"Availability date {ch.new_date} is after as-of cutoff {as_of}; not usable yet."
                summary = f"Hypothetical supply +{add_qty} of {rm_code} dated {ch.new_date} is after as-of {as_of}."

            explanations.append(
                ScenarioChangeExplanation(
                    change_index=idx,
                    action_type=ch.action_type,
                    material_code=rm_code,
                    qc_assumption=qc_note,
                    applied_to_as_of_pool=applied,
                    summary=summary,
                )
            )

        elif ch.action_type == "adjust_inventory":
            rm_code = ch.material_code  # type: ignore[assignment]
            delta = ch.quantity or 0
            cur = sim_avail.free_stock.get(rm_code, 0)
            new_val = max(0, cur + delta)
            actual_delta = new_val - cur
            sim_avail.free_stock[rm_code] = new_val
            if new_val > 0:
                sim_avail.rms_with_snapshot.add(rm_code)
            assumptions.append(
                f"Inventory adjustment on {rm_code}: {actual_delta:+d} free usable units (scenario assumption)."
            )
            explanations.append(
                ScenarioChangeExplanation(
                    change_index=idx,
                    action_type=ch.action_type,
                    material_code=rm_code,
                    qc_assumption="Scenario assumption: direct adjustment to free usable inventory.",
                    applied_to_as_of_pool=(actual_delta != 0),
                    summary=f"Adjusted free stock for {rm_code} by {actual_delta:+d} units ({cur} -> {new_val}).",
                )
            )

    return sim_avail, explanations, assumptions

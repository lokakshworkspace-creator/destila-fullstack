from collections import defaultdict
from decimal import Decimal

from app.schemas.readiness import PlanLineReadiness
from app.schemas.simulator import (
    ImpactedOrderItem,
    MaterialImpactItem,
    ScenarioComparisonMetrics,
    ScenarioMetricsSummary,
)
from app.services.material_availability import MaterialAvailabilityState
from app.services.readiness_engine import _compute_prs


def _summarize_lines(lines: list[PlanLineReadiness]) -> ScenarioMetricsSummary:
    planned = sum(l.planned_qty for l in lines)
    completed = sum(l.completed_qty for l in lines)
    remaining = sum(l.remaining_qty for l in lines)
    buildable = sum(l.total_buildable_qty for l in lines)
    additional = max(0, buildable - completed)
    blocked = sum(l.unbuildable_qty for l in lines)
    p_val = sum((l.planned_value for l in lines if l.planned_value is not None), Decimal("0.00"))
    b_val = sum((l.buildable_value for l in lines if l.buildable_value is not None), Decimal("0.00"))

    return ScenarioMetricsSummary(
        prs=_compute_prs(buildable, planned),
        planned_qty=planned,
        completed_qty=completed,
        remaining_qty=remaining,
        buildable_qty=buildable,
        additional_buildable_qty=additional,
        blocked_qty=blocked,
        planned_value=p_val,
        buildable_value=b_val,
        value_at_risk=p_val - b_val,
    )


def compare_baseline_and_scenario(
    baseline_lines: list[PlanLineReadiness],
    scenario_lines: list[PlanLineReadiness],
    baseline_avail: MaterialAvailabilityState,
    scenario_avail: MaterialAvailabilityState,
    product_names: dict[str, str],
) -> tuple[
    ScenarioComparisonMetrics,
    list[ImpactedOrderItem],
    list[ImpactedOrderItem],
    int,
    list[MaterialImpactItem],
]:
    base_sum = _summarize_lines(baseline_lines)
    scen_sum = _summarize_lines(scenario_lines)

    comparison = ScenarioComparisonMetrics(
        baseline=base_sum,
        scenario=scen_sum,
        prs_delta_points=round(scen_sum.prs - base_sum.prs, 2),
        buildable_qty_delta=scen_sum.buildable_qty - base_sum.buildable_qty,
        blocked_qty_delta=scen_sum.blocked_qty - base_sum.blocked_qty,
        value_at_risk_reduction=base_sum.value_at_risk - scen_sum.value_at_risk,
    )

    # Order-level comparison
    base_by_so: dict[str, list[PlanLineReadiness]] = defaultdict(list)
    scen_by_so: dict[str, list[PlanLineReadiness]] = defaultdict(list)
    for l in baseline_lines:
        base_by_so[l.so_id].append(l)
    for l in scenario_lines:
        scen_by_so[l.so_id].append(l)

    improved: list[ImpactedOrderItem] = []
    worsened: list[ImpactedOrderItem] = []
    unchanged_count = 0

    for so_id in sorted(base_by_so):
        b_grp = base_by_so[so_id]
        s_grp = scen_by_so[so_id]
        b_build = sum(l.total_buildable_qty for l in b_grp)
        s_build = sum(l.total_buildable_qty for l in s_grp)
        delta = s_build - b_build

        if delta == 0:
            unchanged_count += 1
            continue

        b_risk = sum((l.value_at_risk for l in b_grp if l.value_at_risk is not None), Decimal("0.00"))
        s_risk = sum((l.value_at_risk for l in s_grp if l.value_at_risk is not None), Decimal("0.00"))
        short_rms = sorted({m.rm_code for l in s_grp for m in l.materials if m.shortage_qty > 0})

        item = ImpactedOrderItem(
            so_id=so_id,
            customer_name=b_grp[0].customer_name,
            fg_codes=sorted({l.fg_code for l in b_grp}),
            planned_qty=sum(l.planned_qty for l in b_grp),
            completed_qty=sum(l.completed_qty for l in b_grp),
            baseline_buildable_qty=b_build,
            scenario_buildable_qty=s_build,
            buildable_qty_delta=delta,
            baseline_value_at_risk=b_risk,
            scenario_value_at_risk=s_risk,
            value_at_risk_delta=s_risk - b_risk,
            impact_category="improved" if delta > 0 else "worsened",
            constraining_materials=short_rms,
        )
        if delta > 0:
            improved.append(item)
        else:
            worsened.append(item)

    improved.sort(key=lambda x: (-x.buildable_qty_delta, x.so_id))
    worsened.sort(key=lambda x: (x.buildable_qty_delta, x.so_id))

    # Material-level comparison for RMs whose availability or shortage changed
    def _total_pool_for_rm(avail: MaterialAvailabilityState, rm: str) -> int:
        res = sum(qty for (_so, r), qty in avail.reserved_stock.items() if r == rm)
        return res + avail.free_stock.get(rm, 0)

    base_short_by_rm: dict[str, int] = defaultdict(int)
    scen_short_by_rm: dict[str, int] = defaultdict(int)
    for l in baseline_lines:
        for m in l.materials:
            base_short_by_rm[m.rm_code] += m.shortage_qty
    for l in scenario_lines:
        for m in l.materials:
            scen_short_by_rm[m.rm_code] += m.shortage_qty

    all_rms = set(base_short_by_rm) | set(scen_short_by_rm) | set(baseline_avail.free_stock) | set(scenario_avail.free_stock)
    mat_impacts: list[MaterialImpactItem] = []
    for rm in sorted(all_rms):
        b_av = _total_pool_for_rm(baseline_avail, rm)
        s_av = _total_pool_for_rm(scenario_avail, rm)
        b_sh = base_short_by_rm.get(rm, 0)
        s_sh = scen_short_by_rm.get(rm, 0)
        if b_av != s_av or b_sh != s_sh:
            mat_impacts.append(
                MaterialImpactItem(
                    rm_code=rm,
                    rm_name=product_names.get(rm, rm),
                    baseline_available_qty=b_av,
                    scenario_available_qty=s_av,
                    available_qty_delta=s_av - b_av,
                    baseline_shortage_qty=b_sh,
                    scenario_shortage_qty=s_sh,
                )
            )

    return comparison, improved, worsened, unchanged_count, mat_impacts

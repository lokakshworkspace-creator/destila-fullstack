from sqlalchemy.orm import Session

from app.schemas.simulator import ScenarioRunRequest, ScenarioRunResponse
from app.services.production_calculator import calculate_plan_line_readiness
from app.services.readiness_engine import evaluate_readiness
from app.services.scenario_calculator import apply_scenario_changes
from app.services.scenario_comparison import compare_baseline_and_scenario
from app.services.scenario_inputs import validate_scenario_changes

SIMULATION_NOTICE = (
    "Simulation only — these changes do not modify actual purchase orders, "
    "inventory, receipts or production records."
)


def run_simulation(session: Session, req: ScenarioRunRequest) -> ScenarioRunResponse:
    # 1. Validate inputs against real DB entities
    po_lines_by_id = validate_scenario_changes(session, req.as_of, req.changes)

    # 2. Fetch baseline readiness & loaded inputs using the existing PRS engine
    ctx = evaluate_readiness(session, as_of=req.as_of)
    baseline_lines = ctx["lines"]
    baseline_avail = ctx["availability"]
    product_names = ctx["product_names"]

    # 3. Apply hypothetical changes to an isolated copy of availability
    sim_avail, explanations, assumptions = apply_scenario_changes(
        session=session,
        as_of=req.as_of,
        baseline_availability=baseline_avail,
        changes=req.changes,
        po_lines_by_id=po_lines_by_id,
    )

    # 4. Recalculate buildability using the exact same allocation & PRS calculator
    scenario_lines = calculate_plan_line_readiness(
        as_of=req.as_of,
        sorted_plan_rows=ctx["eligible_rows"],
        bom_by_fg=ctx["bom_by_fg"],
        actuals_by_so_fg=ctx["actuals_by_so_fg"],
        availability=sim_avail,
        product_names=product_names,
    )

    # 5. Compare baseline vs. scenario
    comparison, improved, worsened, unchanged_count, mat_impacts = compare_baseline_and_scenario(
        baseline_lines=baseline_lines,
        scenario_lines=scenario_lines,
        baseline_avail=baseline_avail,
        scenario_avail=sim_avail,
        product_names=product_names,
    )

    return ScenarioRunResponse(
        scenario_name=req.scenario_name,
        as_of=req.as_of,
        simulation_notice=SIMULATION_NOTICE,
        assumptions=assumptions,
        comparison=comparison,
        change_explanations=explanations,
        improved_orders=improved,
        worsened_orders=worsened,
        unchanged_orders_count=unchanged_count,
        material_impacts=mat_impacts,
    )

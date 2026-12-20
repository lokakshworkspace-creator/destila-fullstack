from collections import defaultdict
from datetime import date
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ProductionActual
from app.schemas.backtesting import OrderBacktestOutcome, OrderOutcomeClass
from app.schemas.readiness import PlanLineReadiness


def _classify_order_outcome(
    planned_remaining: int,
    buildable_remaining: int,
    actual_subsequent: int,
) -> OrderOutcomeClass:
    if planned_remaining <= 0:
        return "No remaining demand"
    if actual_subsequent > buildable_remaining:
        return "Exceeded forecast buildability"
    if actual_subsequent >= planned_remaining:
        return "Fully realized"
    if actual_subsequent > 0:
        return "Partially realized"
    return "Not realized"


def _safe_pct(num: int, den: int) -> Optional[float]:
    if den <= 0:
        return None
    return round((num / den) * 100.0, 2)


def evaluate_realized_outcomes(
    session: Session,
    cutoff_date: date,
    window_end: date,
    historical_lines: list[PlanLineReadiness],
    order_id: Optional[str] = None,
    product_code: Optional[str] = None,
) -> tuple[list[OrderBacktestOutcome], int, list[str]]:
    """
    Evaluate actual production completed strictly AFTER `cutoff_date`
    (`cutoff_date < build_date <= window_end`) for the eligible (so_id, fg_code)
    pairs in `historical_lines`, preventing double-counting of pre-cutoff actuals.
    """
    warnings: list[str] = []
    max_actual_date: Optional[date] = session.scalar(select(func.max(ProductionActual.build_date)))
    if max_actual_date is not None and window_end > max_actual_date:
        warnings.append(
            f"Evaluation window ends on {window_end}, after latest recorded production actual "
            f"({max_actual_date}); subsequent outcomes are partial."
        )

    act_query = select(
        ProductionActual.so_id,
        ProductionActual.fg_code,
        func.sum(ProductionActual.built_qty).label("built_sum"),
    ).where(
        ProductionActual.build_date > cutoff_date,
        ProductionActual.build_date <= window_end,
    )
    if order_id is not None:
        act_query = act_query.where(ProductionActual.so_id == order_id)
    if product_code is not None:
        act_query = act_query.where(ProductionActual.fg_code == product_code)
    act_query = act_query.group_by(ProductionActual.so_id, ProductionActual.fg_code)

    subsequent_by_so_fg: dict[tuple[str, str], int] = {
        (r.so_id, r.fg_code): int(r.built_sum or 0)
        for r in session.execute(act_query).all()
    }

    lines_by_so: dict[str, list[PlanLineReadiness]] = defaultdict(list)
    for l in historical_lines:
        lines_by_so[l.so_id].append(l)

    order_outcomes: list[OrderBacktestOutcome] = []
    total_actual_subsequent = 0

    for so_id in sorted(lines_by_so):
        grp = lines_by_so[so_id]
        planned_qty = sum(l.planned_qty for l in grp)
        completed_cutoff = sum(l.completed_qty for l in grp)
        planned_remaining = sum(l.remaining_qty for l in grp)
        buildable_remaining = sum(l.remaining_buildable_qty for l in grp)

        fg_codes = sorted({l.fg_code for l in grp})
        actual_subsequent = sum(
            subsequent_by_so_fg.get((so_id, fg), 0) for fg in fg_codes
        )
        total_actual_subsequent += actual_subsequent

        unfulfilled = max(0, planned_remaining - actual_subsequent)
        outcome_cls = _classify_order_outcome(
            planned_remaining, buildable_remaining, actual_subsequent
        )

        order_outcomes.append(
            OrderBacktestOutcome(
                cutoff_date=cutoff_date,
                so_id=so_id,
                customer_name=grp[0].customer_name,
                fg_codes=fg_codes,
                planned_qty=planned_qty,
                completed_at_cutoff_qty=completed_cutoff,
                planned_remaining_qty=planned_remaining,
                buildable_remaining_qty=buildable_remaining,
                actual_subsequent_qty=actual_subsequent,
                unfulfilled_qty=unfulfilled,
                production_realization_pct=_safe_pct(actual_subsequent, planned_remaining),
                buildability_realization_pct=_safe_pct(actual_subsequent, buildable_remaining),
                quantity_error=actual_subsequent - buildable_remaining,
                outcome_classification=outcome_cls,
            )
        )

    return order_outcomes, total_actual_subsequent, warnings

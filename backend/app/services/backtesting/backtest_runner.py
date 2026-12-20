import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import InventorySnapshot, ProductionPlan
from app.schemas.backtesting import (
    BacktestRunRequest,
    BacktestRunResponse,
    CutoffBacktestResult,
    OrderBacktestOutcome,
)
from app.services.backtesting.backtest_metrics import (
    compute_cutoff_metrics,
    summarize_backtest,
)
from app.services.backtesting.historical_reconstructor import (
    HISTORICAL_LIMITATIONS,
    generate_cutoff_dates,
    reconstruct_historical_readiness,
)
from app.services.backtesting.outcome_evaluator import evaluate_realized_outcomes

# Lightweight in-memory store for recent backtest runs (stateless DB; zero source mutations)
_RECENT_RUNS: dict[str, BacktestRunResponse] = {}


def validate_backtest_request(session: Session, req: BacktestRunRequest) -> None:
    if req.start_date > req.end_date:
        raise ValueError("start_date must be on or before end_date.")

    min_plan_date, max_plan_date = session.execute(
        select(func.min(ProductionPlan.build_date), func.max(ProductionPlan.build_date)).where(
            ProductionPlan.plan_status == "final"
        )
    ).one()
    max_snap_date = session.scalar(select(func.max(InventorySnapshot.snapshot_date)))

    if min_plan_date is None or max_plan_date is None:
        raise ValueError("No finalized production plans exist in the database.")
    if max_snap_date and req.end_date > max_snap_date:
        raise ValueError(
            f"end_date ({req.end_date}) cannot exceed latest historical snapshot date ({max_snap_date})."
        )
    first_window_end = req.start_date + timedelta(days=req.evaluation_window_days - 1)
    if first_window_end < min_plan_date or req.start_date > max_plan_date:
        raise ValueError(
            f"Backtest window starting {req.start_date} does not overlap finalized plans "
            f"({min_plan_date} .. {max_plan_date})."
        )


def run_backtest(session: Session, req: BacktestRunRequest) -> BacktestRunResponse:
    validate_backtest_request(session, req)

    cutoff_dates = generate_cutoff_dates(req.start_date, req.end_date, req.cutoff_interval)
    cutoff_results: list[CutoffBacktestResult] = []
    all_order_outcomes: list[OrderBacktestOutcome] = []

    for cutoff in cutoff_dates:
        window_start = cutoff
        window_end = cutoff + timedelta(days=req.evaluation_window_days - 1)

        ctx = reconstruct_historical_readiness(
            session=session,
            cutoff_date=cutoff,
            window_start=window_start,
            window_end=window_end,
            order_id=req.order_id,
            product_code=req.product_code,
        )

        order_outcomes, actual_subsequent, eval_warnings = evaluate_realized_outcomes(
            session=session,
            cutoff_date=cutoff,
            window_end=window_end,
            historical_lines=ctx["lines"],
            order_id=req.order_id,
            product_code=req.product_code,
        )

        warnings = ctx["warnings"] + eval_warnings
        cutoff_res = compute_cutoff_metrics(
            cutoff_date=cutoff,
            window_start=window_start,
            window_end=window_end,
            latest_snapshot_date=ctx["latest_snapshot_date"],
            lines=ctx["lines"],
            order_outcomes=order_outcomes,
            actual_subsequent_qty=actual_subsequent,
            warnings=warnings,
        )
        cutoff_results.append(cutoff_res)
        all_order_outcomes.extend(order_outcomes)

    summary = summarize_backtest(cutoff_results, all_order_outcomes)
    run_id = f"BT-{uuid.uuid4().hex[:12]}"
    response = BacktestRunResponse(
        run_id=run_id,
        executed_at=datetime.now(timezone.utc),
        config=req,
        summary=summary,
        cutoffs=cutoff_results,
        order_outcomes=all_order_outcomes,
        total_order_outcomes=len(all_order_outcomes),
        limitations=HISTORICAL_LIMITATIONS,
    )
    _RECENT_RUNS[run_id] = response
    if len(_RECENT_RUNS) > 25:
        oldest = next(iter(_RECENT_RUNS))
        _RECENT_RUNS.pop(oldest, None)
    return response


def get_backtest_run(run_id: str) -> BacktestRunResponse | None:
    return _RECENT_RUNS.get(run_id)

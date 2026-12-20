from collections import Counter
from datetime import date
from decimal import Decimal
from typing import Optional

from app.schemas.backtesting import (
    BacktestSummaryMetrics,
    CutoffBacktestResult,
    OrderBacktestOutcome,
)
from app.schemas.readiness import PlanLineReadiness
from app.services.readiness_engine import _compute_prs


def _safe_pct(num: int, den: int) -> Optional[float]:
    if den <= 0:
        return None
    return round((num / den) * 100.0, 2)


def compute_cutoff_metrics(
    cutoff_date: date,
    window_start: date,
    window_end: date,
    latest_snapshot_date: Optional[date],
    lines: list[PlanLineReadiness],
    order_outcomes: list[OrderBacktestOutcome],
    actual_subsequent_qty: int,
    warnings: list[str],
) -> CutoffBacktestResult:
    planned = sum(l.planned_qty for l in lines)
    completed_cutoff = sum(l.completed_qty for l in lines)
    planned_remaining = sum(l.remaining_qty for l in lines)
    buildable_total = sum(l.total_buildable_qty for l in lines)
    buildable_remaining = sum(l.remaining_buildable_qty for l in lines)
    blocked_qty = sum(l.unbuildable_qty for l in lines)

    p_val = sum((l.planned_value for l in lines if l.planned_value is not None), Decimal("0.00"))
    b_val = sum((l.buildable_value for l in lines if l.buildable_value is not None), Decimal("0.00"))
    val_at_risk = p_val - b_val

    hist_prs = _compute_prs(buildable_total, planned)
    prod_real = _safe_pct(actual_subsequent_qty, planned_remaining)
    build_real = _safe_pct(actual_subsequent_qty, buildable_remaining)
    rem_buildable_pct = _safe_pct(buildable_remaining, planned_remaining)
    gap_pts = (
        round(rem_buildable_pct - prod_real, 2)
        if (rem_buildable_pct is not None and prod_real is not None)
        else None
    )
    qty_err = actual_subsequent_qty - buildable_remaining
    unfulfilled = max(0, planned_remaining - actual_subsequent_qty)

    return CutoffBacktestResult(
        cutoff_date=cutoff_date,
        window_start=window_start,
        window_end=window_end,
        latest_snapshot_date=latest_snapshot_date,
        plan_versions=sorted({l.plan_version for l in lines}),
        eligible_plan_lines=len(lines),
        blocked_plan_lines=sum(1 for l in lines if l.is_blocked),
        historical_prs=hist_prs,
        planned_qty=planned,
        completed_at_cutoff_qty=completed_cutoff,
        planned_remaining_qty=planned_remaining,
        buildable_total_qty=buildable_total,
        buildable_remaining_qty=buildable_remaining,
        blocked_qty=blocked_qty,
        value_at_risk=val_at_risk,
        actual_subsequent_qty=actual_subsequent_qty,
        unfulfilled_qty=unfulfilled,
        production_realization_pct=prod_real,
        buildability_realization_pct=build_real,
        readiness_gap_pts=gap_pts,
        quantity_error=qty_err,
        warnings=warnings,
        outcome_counts=dict(Counter(o.outcome_classification for o in order_outcomes)),
    )


def summarize_backtest(
    cutoffs: list[CutoffBacktestResult],
    order_outcomes: list[OrderBacktestOutcome],
) -> BacktestSummaryMetrics:
    n = len(cutoffs)
    avg_prs = round(sum(c.historical_prs for c in cutoffs) / n, 2) if n > 0 else 0.0

    prod_reals = [c.production_realization_pct for c in cutoffs if c.production_realization_pct is not None]
    build_reals = [c.buildability_realization_pct for c in cutoffs if c.buildability_realization_pct is not None]

    return BacktestSummaryMetrics(
        cutoff_count=n,
        avg_historical_prs=avg_prs,
        avg_production_realization_pct=round(sum(prod_reals) / len(prod_reals), 2) if prod_reals else None,
        avg_buildability_realization_pct=round(sum(build_reals) / len(build_reals), 2) if build_reals else None,
        total_planned_remaining_qty=sum(c.planned_remaining_qty for c in cutoffs),
        total_buildable_remaining_qty=sum(c.buildable_remaining_qty for c in cutoffs),
        total_actual_subsequent_qty=sum(c.actual_subsequent_qty for c in cutoffs),
        total_quantity_error=sum(c.quantity_error for c in cutoffs),
        outcome_distribution=dict(Counter(o.outcome_classification for o in order_outcomes)),
    )

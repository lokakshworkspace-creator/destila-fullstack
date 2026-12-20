from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field

CutoffInterval = Literal["weekly", "monthly"]
OrderOutcomeClass = Literal[
    "Fully realized",
    "Partially realized",
    "Not realized",
    "Exceeded forecast buildability",
    "No remaining demand",
]


class BacktestRunRequest(BaseModel):
    start_date: date = date(2026, 10, 5)
    end_date: date = date(2026, 12, 1)
    evaluation_window_days: int = Field(default=30, ge=1, le=90)
    cutoff_interval: CutoffInterval = "monthly"
    product_code: Optional[str] = None
    order_id: Optional[str] = None


class OrderBacktestOutcome(BaseModel):
    cutoff_date: date
    so_id: str
    customer_name: str
    fg_codes: list[str]
    planned_qty: int
    completed_at_cutoff_qty: int
    planned_remaining_qty: int
    buildable_remaining_qty: int
    actual_subsequent_qty: int
    unfulfilled_qty: int
    production_realization_pct: Optional[float] = None
    buildability_realization_pct: Optional[float] = None
    quantity_error: int
    outcome_classification: OrderOutcomeClass


class CutoffBacktestResult(BaseModel):
    cutoff_date: date
    window_start: date
    window_end: date
    latest_snapshot_date: Optional[date] = None
    plan_versions: list[str]
    eligible_plan_lines: int
    blocked_plan_lines: int
    historical_prs: float
    planned_qty: int
    completed_at_cutoff_qty: int
    planned_remaining_qty: int
    buildable_total_qty: int
    buildable_remaining_qty: int
    blocked_qty: int
    value_at_risk: Decimal
    actual_subsequent_qty: int
    unfulfilled_qty: int
    production_realization_pct: Optional[float] = None
    buildability_realization_pct: Optional[float] = None
    readiness_gap_pts: Optional[float] = None
    quantity_error: int
    warnings: list[str] = Field(default_factory=list)
    outcome_counts: dict[str, int] = Field(default_factory=dict)


class BacktestSummaryMetrics(BaseModel):
    cutoff_count: int
    avg_historical_prs: float
    avg_production_realization_pct: Optional[float] = None
    avg_buildability_realization_pct: Optional[float] = None
    total_planned_remaining_qty: int
    total_buildable_remaining_qty: int
    total_actual_subsequent_qty: int
    total_quantity_error: int
    outcome_distribution: dict[str, int] = Field(default_factory=dict)


class BacktestRunResponse(BaseModel):
    run_id: str
    executed_at: datetime
    config: BacktestRunRequest
    summary: BacktestSummaryMetrics
    cutoffs: list[CutoffBacktestResult]
    order_outcomes: list[OrderBacktestOutcome]
    total_order_outcomes: int
    limitations: list[str]


class AvailablePeriodsResponse(BaseModel):
    earliest_snapshot_date: Optional[date] = None
    latest_snapshot_date: Optional[date] = None
    snapshot_dates: list[date]
    actuals_min_date: Optional[date] = None
    actuals_max_date: Optional[date] = None
    final_plan_versions: list[dict]
    recommended_cutoffs_monthly: list[date]
    recommended_cutoffs_weekly: list[date]
    limitations: list[str]

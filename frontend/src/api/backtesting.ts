import { apiFetch, buildQueryString } from "./client";

export type CutoffInterval = "weekly" | "monthly";

export interface BacktestRunRequest {
  start_date: string;
  end_date: string;
  evaluation_window_days: number;
  cutoff_interval: CutoffInterval;
  product_code?: string;
  order_id?: string;
}

export interface OrderBacktestOutcome {
  cutoff_date: string;
  so_id: string;
  customer_name: string;
  fg_codes: string[];
  planned_qty: number;
  completed_at_cutoff_qty: number;
  planned_remaining_qty: number;
  buildable_remaining_qty: number;
  actual_subsequent_qty: number;
  unfulfilled_qty: number;
  production_realization_pct: number | null;
  buildability_realization_pct: number | null;
  quantity_error: number;
  outcome_classification: string;
}

export interface CutoffBacktestResult {
  cutoff_date: string;
  window_start: string;
  window_end: string;
  latest_snapshot_date: string | null;
  plan_versions: string[];
  eligible_plan_lines: number;
  blocked_plan_lines: number;
  historical_prs: number;
  planned_qty: number;
  completed_at_cutoff_qty: number;
  planned_remaining_qty: number;
  buildable_total_qty: number;
  buildable_remaining_qty: number;
  blocked_qty: number;
  value_at_risk: string;
  actual_subsequent_qty: number;
  unfulfilled_qty: number;
  production_realization_pct: number | null;
  buildability_realization_pct: number | null;
  readiness_gap_pts: number | null;
  quantity_error: number;
  warnings: string[];
  outcome_counts: Record<string, number>;
}

export interface BacktestSummaryMetrics {
  cutoff_count: number;
  avg_historical_prs: number;
  avg_production_realization_pct: number | null;
  avg_buildability_realization_pct: number | null;
  total_planned_remaining_qty: number;
  total_buildable_remaining_qty: number;
  total_actual_subsequent_qty: number;
  total_quantity_error: number;
  outcome_distribution: Record<string, number>;
}

export interface BacktestRunResponse {
  run_id: string;
  executed_at: string;
  config: BacktestRunRequest;
  summary: BacktestSummaryMetrics;
  cutoffs: CutoffBacktestResult[];
  order_outcomes: OrderBacktestOutcome[];
  total_order_outcomes: number;
  limitations: string[];
}

export interface AvailablePeriodsResponse {
  earliest_snapshot_date: string | null;
  latest_snapshot_date: string | null;
  snapshot_dates: string[];
  actuals_min_date: string | null;
  actuals_max_date: string | null;
  final_plan_versions: Array<{
    plan_version: string;
    plan_status: string;
    min_build_date: string;
    max_build_date: string;
    line_count: number;
  }>;
  recommended_cutoffs_monthly: string[];
  recommended_cutoffs_weekly: string[];
  limitations: string[];
}

export const fetchAvailablePeriods = () =>
  apiFetch<AvailablePeriodsResponse>("/api/backtesting/available-periods");

export const runBacktestApi = (
  payload: BacktestRunRequest,
  limit = 200,
  offset = 0
) =>
  apiFetch<BacktestRunResponse>(
    `/api/backtesting/run${buildQueryString({ limit, offset })}`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );

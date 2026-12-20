# Backtesting & Historical Validation Guide (`BACKTESTING_GUIDE.md`)

## 1. Methodology Overview
The Backtesting Engine (`backend/app/services/backtesting/`) evaluates historical Plan Readiness Score (PRS) assessments against subsequent realized production outcomes without future data leakage.

1. **Historical Readiness Assessment (`historical_reconstructor.py`):** Calls Phase 2's `evaluate_readiness(as_of=cutoff_date, start_date=window_start, end_date=window_end)` using only inventory snapshots (`<= cutoff_date`), receipts (`grn_date <= cutoff_date`), quality checks (`checked_at <= cutoff_date`), POs (`created_at / approved_at <= cutoff_date`), and finalized plans (`plan_status == 'final'`).
2. **Realized Outcome Evaluation (`outcome_evaluator.py`):** Aggregates `production_actuals` strictly **after** the cutoff (`cutoff_date < build_date <= window_end`) for the eligible `(so_id, fg_code)` pairs in the evaluation window. Pre-cutoff actuals (`build_date <= cutoff_date`) are attributed to `completed_at_cutoff_qty` and never counted twice as subsequent output.

## 2. Evaluation Metrics & Zero-Denominator Handling
- **Production Realization (%):** `(actual_subsequent_qty / planned_remaining_qty) * 100` (`None` if `planned_remaining_qty == 0`).
- **Buildability Realization (%):** `(actual_subsequent_qty / buildable_remaining_qty) * 100` (`None` if `buildable_remaining_qty == 0`).
- **Readiness Gap (pts):** `((buildable_remaining_qty / planned_remaining_qty) * 100) - production_realization_pct` (compares remaining buildable readiness and realized production on the exact same `planned_remaining_qty` denominator; `None` if `planned_remaining_qty == 0`).
- **Quantity Error:** `actual_subsequent_qty - buildable_remaining_qty`.
- **Order-Level Classifications:** `Fully realized`, `Partially realized`, `Not realized`, `Exceeded forecast buildability`, `No remaining demand`.

## 3. API Endpoints
- `GET /api/backtesting/available-periods` — Snapshot dates, actuals range, final plan versions, and recommended cutoffs.
- `POST /api/backtesting/run` — Executes a backtest and returns cutoff trends, summary metrics, paginated order outcomes, warnings, and limitations.
- `GET /api/backtesting/summary` — Returns summary metrics for a query configuration.
- `GET /api/backtesting/runs/{run_id}` — Returns a recently executed run from the in-memory session cache (stateless DB; no migrations required).

## 4. Historical Data Limitations
- `sales_orders` has no cancellation timestamp; cancelled orders are excluded across all historical cutoffs.
- `purchase_orders` lacks post-approval status transition history.
- Inventory snapshots exist on weekly Mondays (`2026-10-05`..`2026-12-14`) plus `2026-12-15`.
- `production_actuals` ends on `2026-12-14`; windows extending past `2026-12-14` emit a partial-actuals warning.
- Low or exceeded realization does not by itself prove the original readiness calculation was wrong—subsequent receipts, expedites, and shop-floor reprioritization also affect realized builds.

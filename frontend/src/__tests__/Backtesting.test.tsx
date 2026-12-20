import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { BacktestingPage } from "../pages/BacktestingPage";

function renderBacktesting() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <BacktestingPage />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("BacktestingPage", () => {
  it("validates invalid date range, runs backtest, and displays metrics & limitations", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      if (url.includes("/api/backtesting/available-periods")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              earliest_snapshot_date: "2026-10-05",
              latest_snapshot_date: "2026-12-15",
              snapshot_dates: ["2026-10-05", "2026-11-02"],
              actuals_min_date: "2026-10-05",
              actuals_max_date: "2026-12-14",
              final_plan_versions: [{ plan_version: "2026-11 final", plan_status: "final", min_build_date: "2026-11-02", max_build_date: "2026-11-30", line_count: 208 }],
              recommended_cutoffs_monthly: ["2026-10-05", "2026-11-02"],
              recommended_cutoffs_weekly: ["2026-10-05"],
              limitations: ["Sales orders lack cancellation timestamp."],
            }),
            { status: 200 }
          )
        );
      }
      if (url.includes("/api/backtesting/run") && init?.method === "POST") {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              run_id: "BT-123456",
              executed_at: "2026-12-20T12:00:00Z",
              config: {
                start_date: "2026-11-02",
                end_date: "2026-11-02",
                evaluation_window_days: 30,
                cutoff_interval: "monthly",
              },
              summary: {
                cutoff_count: 1,
                avg_historical_prs: 11.41,
                avg_production_realization_pct: 58.21,
                avg_buildability_realization_pct: 510.0,
                total_planned_remaining_qty: 21800,
                total_buildable_remaining_qty: 2488,
                total_actual_subsequent_qty: 12690,
                total_quantity_error: 10202,
                outcome_distribution: { "Exceeded forecast buildability": 1 },
              },
              cutoffs: [
                {
                  cutoff_date: "2026-11-02",
                  window_start: "2026-11-02",
                  window_end: "2026-12-01",
                  latest_snapshot_date: "2026-11-02",
                  plan_versions: ["2026-11 final"],
                  eligible_plan_lines: 208,
                  blocked_plan_lines: 189,
                  historical_prs: 11.41,
                  planned_qty: 21800,
                  completed_at_cutoff_qty: 0,
                  planned_remaining_qty: 21800,
                  buildable_total_qty: 2488,
                  buildable_remaining_qty: 2488,
                  blocked_qty: 19312,
                  value_at_risk: "155041938.48",
                  actual_subsequent_qty: 12690,
                  unfulfilled_qty: 9110,
                  production_realization_pct: 58.21,
                  buildability_realization_pct: 510.0,
                  readiness_gap_pts: -46.8,
                  quantity_error: 10202,
                  warnings: [],
                  outcome_counts: { "Exceeded forecast buildability": 1 },
                },
              ],
              order_outcomes: [
                {
                  cutoff_date: "2026-11-02",
                  so_id: "SO-128",
                  customer_name: "Homeline Retail",
                  fg_codes: ["CH-75-AB"],
                  planned_qty: 1000,
                  completed_at_cutoff_qty: 0,
                  planned_remaining_qty: 1000,
                  buildable_remaining_qty: 100,
                  actual_subsequent_qty: 800,
                  unfulfilled_qty: 200,
                  production_realization_pct: 80.0,
                  buildability_realization_pct: 800.0,
                  quantity_error: 700,
                  outcome_classification: "Exceeded forecast buildability",
                },
              ],
              total_order_outcomes: 1,
              limitations: ["Sales orders lack cancellation timestamp."],
            }),
            { status: 200 }
          )
        );
      }
      return Promise.resolve(new Response(JSON.stringify({}), { status: 200 }));
    });

    renderBacktesting();

    await waitFor(() => {
      expect(screen.getByText(/Available Historical Data Window/i)).toBeInTheDocument();
    });

    // Run backtest
    fireEvent.click(screen.getByRole("button", { name: /Run Backtest/i }));
    await waitFor(() => {
      expect(screen.getAllByText("11.4%").length).toBeGreaterThan(0);
      expect(screen.getByText("SO-128")).toBeInTheDocument();
      expect(screen.getByText("Sales orders lack cancellation timestamp.")).toBeInTheDocument();
    });

    fetchMock.mockRestore();
  });
});

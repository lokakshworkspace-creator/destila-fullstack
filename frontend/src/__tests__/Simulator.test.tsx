import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { DateFilterProvider } from "../context/DateFilterContext";
import { WhatIfSimulatorPage } from "../pages/WhatIfSimulatorPage";

function renderSimulator() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <DateFilterProvider>
        <MemoryRouter>
          <WhatIfSimulatorPage />
        </MemoryRouter>
      </DateFilterProvider>
    </QueryClientProvider>
  );
}

describe("WhatIfSimulatorPage", () => {
  it("validates empty changes, adds multiple changes, runs simulation, and resets", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      if (url.includes("/api/simulator/scenario-types")) {
        return Promise.resolve(
          new Response(
            JSON.stringify([
              {
                action_type: "add_hypothetical_supply",
                label: "Add Hypothetical Supply",
                description: "Add supply",
                required_fields: ["material_code", "quantity", "new_date"],
                optional_fields: [],
              },
            ]),
            { status: 200 }
          )
        );
      }
      if (url.includes("/api/simulator/materials")) {
        return Promise.resolve(
          new Response(
            JSON.stringify([
              { product_code: "RM-BKP-60", name: "Back panel 60cm", category: "Sheet metal", uom: "pcs" },
            ]),
            { status: 200 }
          )
        );
      }
      if (url.includes("/api/simulator/purchase-orders")) {
        return Promise.resolve(new Response(JSON.stringify([]), { status: 200 }));
      }
      if (url.includes("/api/simulator/run") && init?.method === "POST") {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              scenario_name: "Test Scenario",
              as_of: "2026-12-15",
              simulation_notice: "Simulation only",
              assumptions: ["Assumed QC passed"],
              comparison: {
                baseline: {
                  prs: 47.83,
                  planned_qty: 63800,
                  completed_qty: 28770,
                  remaining_qty: 35030,
                  buildable_qty: 30518,
                  additional_buildable_qty: 1748,
                  blocked_qty: 33282,
                  planned_value: "550730259.50",
                  buildable_value: "253173768.29",
                  value_at_risk: "297556491.21",
                },
                scenario: {
                  prs: 48.3,
                  planned_qty: 63800,
                  completed_qty: 28770,
                  remaining_qty: 35030,
                  buildable_qty: 30818,
                  additional_buildable_qty: 2048,
                  blocked_qty: 32982,
                  planned_value: "550730259.50",
                  buildable_value: "255656370.29",
                  value_at_risk: "295073889.21",
                },
                prs_delta_points: 0.47,
                buildable_qty_delta: 300,
                blocked_qty_delta: -300,
                value_at_risk_reduction: "2482602.00",
              },
              change_explanations: [
                {
                  change_index: 0,
                  action_type: "add_hypothetical_supply",
                  material_code: "RM-BKP-60",
                  po_line_id: null,
                  po_id: null,
                  qc_assumption: "Scenario assumption: passed IQC",
                  applied_to_as_of_pool: true,
                  summary: "Added hypothetical +300 units of RM-BKP-60",
                },
              ],
              improved_orders: [
                {
                  so_id: "SO-172",
                  customer_name: "BuildRight Projects",
                  fg_codes: ["CH-60-BB"],
                  planned_qty: 300,
                  completed_qty: 0,
                  baseline_buildable_qty: 0,
                  scenario_buildable_qty: 300,
                  buildable_qty_delta: 300,
                  baseline_value_at_risk: "2482602.00",
                  scenario_value_at_risk: "0.00",
                  value_at_risk_delta: "-2482602.00",
                  impact_category: "improved",
                  constraining_materials: [],
                },
              ],
              worsened_orders: [],
              unchanged_orders_count: 72,
              material_impacts: [],
            }),
            { status: 200 }
          )
        );
      }
      return Promise.resolve(new Response(JSON.stringify({}), { status: 200 }));
    });

    renderSimulator();

    // 1. Visible simulation-only notice
    expect(
      screen.getByText(/Simulation only — these changes do not modify actual purchase orders/i)
    ).toBeInTheDocument();

    // 2. Running without changes shows validation error
    fireEvent.click(screen.getByRole("button", { name: /Run Simulation/i }));
    expect(screen.getByText(/Add at least one hypothetical change/i)).toBeInTheDocument();

    // 3. Wait for RM option, add change, run simulation
    await waitFor(() => {
      expect(screen.getByRole("option", { name: /RM-BKP-60/i })).toBeInTheDocument();
    });
    const selects = screen.getAllByRole("combobox");
    fireEvent.change(selects[1], { target: { value: "RM-BKP-60" } });
    fireEvent.click(screen.getByRole("button", { name: /Add Change/i }));
    expect(screen.getByText(/Queued Changes \(1\)/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Run Simulation/i }));
    await waitFor(() => {
      expect(screen.getByText("48.3%")).toBeInTheDocument();
      expect(screen.getByText("SO-172")).toBeInTheDocument();
    });

    // 4. Reset clears queued changes and result
    fireEvent.click(screen.getByRole("button", { name: /Reset Scenario/i }));
    expect(screen.getByText(/No simulation run yet/i)).toBeInTheDocument();

    fetchMock.mockRestore();
  });
});

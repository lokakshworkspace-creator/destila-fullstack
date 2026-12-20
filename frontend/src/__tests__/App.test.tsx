import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { PrsGauge } from "../components/ui/PrsGauge";
import { DateFilterProvider } from "../context/DateFilterContext";
import { ChaseListPage } from "../pages/ChaseListPage";
import { OverviewPage } from "../pages/OverviewPage";
import { formatBlockerLabel, formatINR, formatPercent } from "../utils/format";

function renderWithProviders(ui: React.ReactElement) {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <DateFilterProvider>
        <MemoryRouter>{ui}</MemoryRouter>
      </DateFilterProvider>
    </QueryClientProvider>
  );
}

describe("Formatters", () => {
  it("formats INR, percent, and blocker labels cleanly", () => {
    expect(formatINR(null)).toBe("Unknown");
    expect(formatINR("100000")).toContain("1,00,000");
    expect(formatPercent(47.83)).toBe("47.8%");
    expect(formatBlockerLabel("supplier_delivery_overdue")).toBe(
      "Supplier Delivery Overdue"
    );
  });
});

describe("PrsGauge", () => {
  it("distinguishes completed from additional buildable units", () => {
    render(
      <PrsGauge
        prs={47.8}
        totalBuildable={30518}
        totalCompleted={28770}
        totalRemaining={35030}
        totalPlanned={63800}
      />
    );
    expect(screen.getByText("47.8%")).toBeInTheDocument();
    expect(screen.getByText("28,770 units")).toBeInTheDocument();
    expect(screen.getByText("1,748 units")).toBeInTheDocument();
  });
});

describe("OverviewPage & ChaseListPage API integration", () => {
  it("renders Overview KPIs from backend API", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation((input) => {
      const url = String(input);
      if (url.includes("/api/readiness/overview")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              as_of: "2026-12-15",
              start_date: null,
              end_date: null,
              latest_snapshot_date: "2026-12-15",
              total_planned_qty: 63800,
              total_completed_qty: 28770,
              total_remaining_qty: 35030,
              total_buildable_qty: 30518,
              unbuildable_qty: 33282,
              prs: 47.83,
              eligible_plan_lines: 597,
              blocked_plan_lines: 374,
              excluded_draft_lines: 225,
              excluded_cancelled_so_lines: 3,
              planned_value: "550730259.50",
              buildable_value: "253173768.29",
              value_at_risk: "297556491.21",
              lines_missing_price: 4,
              historical_limitation_note: "Note",
            }),
            { status: 200 }
          )
        );
      }
      return Promise.resolve(new Response(JSON.stringify([]), { status: 200 }));
    });

    renderWithProviders(<OverviewPage />);
    await waitFor(() => {
      expect(screen.getByText("Plan Readiness Overview")).toBeInTheDocument();
      expect(screen.getAllByText("47.8%").length).toBeGreaterThan(0);
      expect(screen.getByText("33,282")).toBeInTheDocument();
    });
    fetchMock.mockRestore();
  });

  it("renders ErrorState when overview API fails", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "DB offline" }), { status: 503 })
    );
    renderWithProviders(<OverviewPage />);
    await waitFor(() => {
      expect(screen.getByRole("alert")).toBeInTheDocument();
      expect(screen.getByText("DB offline")).toBeInTheDocument();
    });
    fetchMock.mockRestore();
  });

  it("loads Chase List and sends PATCH on status update", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      if (url.includes("/api/chase/summary")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              as_of: "2026-12-15",
              total_recommendations: 1,
              by_severity: { Critical: 1 },
              by_status: { Open: 1 },
              by_blocker_type: { supplier_delivery_overdue: 1 },
              total_affected_production_qty: 300,
              total_value_at_risk: "2482602.00",
              recommendations_missing_value: 0,
            }),
            { status: 200 }
          )
        );
      }
      if (url.includes("/api/chase/recommendations/CHS-1/status") && init?.method === "PATCH") {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              chase_id: "CHS-1",
              status: "In Progress",
              notes: null,
              updated_by: null,
              updated_at: "2026-12-20T12:00:00",
            }),
            { status: 200 }
          )
        );
      }
      if (url.includes("/api/chase/recommendations/CHS-1")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              chase_id: "CHS-1",
              material_code: "RM-BKP-60",
              material_description: "Back panel 60cm",
              fg_code: "CH-60-BB",
              so_id: "SO-172",
              po_id: "PO-4849",
              po_line_id: "PO-4849-2",
              vendor_id: "V24",
              vendor_name: "Ujjwal Steel Strips",
              buyer_id: "P10",
              buyer_name: "Arjun Bhatia",
              blocker_type: "supplier_delivery_overdue",
              severity: "Critical",
              priority_score: 96,
              required_qty: 300,
              available_qty: 0,
              shortage_qty: 300,
              ordered_qty: 300,
              received_qty: 180,
              pending_qty: 120,
              expected_delivery_date: "2026-10-21",
              days_overdue: 55,
              affected_order_count: 1,
              affected_production_qty: 300,
              value_at_risk: "2482602.00",
              recommended_action: "Escalate PO-4849",
              recommendation_reason: "Overdue 55 days",
              status: "Open",
              generated_at: "2026-12-20T12:00:00Z",
              affected_orders: [],
            }),
            { status: 200 }
          )
        );
      }
      return Promise.resolve(
        new Response(
          JSON.stringify({
            as_of: "2026-12-15",
            total: 1,
            limit: 25,
            offset: 0,
            items: [
              {
                chase_id: "CHS-1",
                material_code: "RM-BKP-60",
                material_description: "Back panel 60cm",
                fg_code: "CH-60-BB",
                so_id: "SO-172",
                po_id: "PO-4849",
                po_line_id: "PO-4849-2",
                vendor_id: "V24",
                vendor_name: "Ujjwal Steel Strips",
                buyer_id: "P10",
                buyer_name: "Arjun Bhatia",
                blocker_type: "supplier_delivery_overdue",
                severity: "Critical",
                priority_score: 96,
                required_qty: 300,
                available_qty: 0,
                shortage_qty: 300,
                ordered_qty: 300,
                received_qty: 180,
                pending_qty: 120,
                expected_delivery_date: "2026-10-21",
                days_overdue: 55,
                affected_order_count: 1,
                affected_production_qty: 300,
                value_at_risk: "2482602.00",
                recommended_action: "Escalate PO-4849",
                recommendation_reason: "Overdue 55 days",
                status: "Open",
                generated_at: "2026-12-20T12:00:00Z",
                affected_orders: [],
              },
            ],
          }),
          { status: 200 }
        )
      );
    });

    renderWithProviders(<ChaseListPage />);
    await waitFor(() => {
      expect(screen.getByText("RM-BKP-60")).toBeInTheDocument();
    });
    fireEvent.click(screen.getByText("RM-BKP-60"));
    const inProgressBtn = await screen.findByRole("button", { name: "In Progress" });
    fireEvent.click(inProgressBtn);
    await waitFor(() => {
      expect(screen.getByText(/Updated CHS-1 to "In Progress"/)).toBeInTheDocument();
    });
    fetchMock.mockRestore();
  });
});

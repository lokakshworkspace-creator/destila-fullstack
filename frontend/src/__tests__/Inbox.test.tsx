import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { DateFilterProvider } from "../context/DateFilterContext";
import { ValueChainInboxPage } from "../pages/ValueChainInboxPage";

function renderInbox() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <DateFilterProvider>
        <MemoryRouter>
          <ValueChainInboxPage />
        </MemoryRouter>
      </DateFilterProvider>
    </QueryClientProvider>
  );
}

describe("ValueChainInboxPage", () => {
  it("renders summary cards, table, detail view with related chases, and updates workflow", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation((input, init) => {
      const url = String(input);
      if (url.includes("/api/inbox/summary")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              total_records: 518,
              by_workflow_status: { Open: 518 },
              by_severity: { Critical: 90, Warning: 123, Watch: 305 },
              by_stage: { "PO not raised": 77 },
              high_priority_count: 90,
              missing_vendor_or_po_count: 105,
              missing_value_at_risk_count: 12,
              total_known_value_at_risk: "1000000.00",
            }),
            { status: 200 }
          )
        );
      }
      if (url.includes("/api/inbox/owners")) {
        return Promise.resolve(
          new Response(
            JSON.stringify([
              { person_id: "P08", name: "Rohan Mehta", department: "Procurement", role: "Buyer" },
            ]),
            { status: 200 }
          )
        );
      }
      if (url.includes("/api/inbox/1/workflow") && init?.method === "PATCH") {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              status: "Waiting on Supplier",
              assigned_owner: "Rohan Mehta",
              internal_notes: "Checking",
              updated_by: null,
              created_at: "2026-12-20T12:00:00",
              updated_at: "2026-12-20T12:00:00",
              resolved_at: null,
            }),
            { status: 200 }
          )
        );
      }
      if (url.includes("/api/inbox/1")) {
        return Promise.resolve(
          new Response(
            JSON.stringify({
              inbox_id: 1,
              customer: "Homeline Retail",
              so_id: "SO-128",
              so_due_date: "2026-12-25",
              so_value: "5000000.00",
              fg_code: "CH-60-BB",
              fg_name: "Chimney 60",
              build_date: "2026-12-18",
              planned_qty: 100,
              value_at_risk: null,
              rm_code: "RM-GLS-60B",
              rm_name: "Glass 60",
              qty_needed: 100,
              qty_usable: 0,
              stage: "PO not raised",
              source_owner: "Rohan Mehta",
              days_in_stage: 12,
              root_cause: "No PO for this order",
              severity: "Critical",
              vendor: null,
              po_id: null,
              workflow: { status: "Open", assigned_owner: "Rohan Mehta" },
              related_chases: [
                {
                  chase_id: "CHS-ABC",
                  blocker_type: "no_po_raised",
                  severity: "Critical",
                  priority_score: 85,
                  status: "Open",
                  po_id: null,
                  recommended_action: "Raise PO for RM-GLS-60B",
                },
              ],
              so_status: "confirmed",
              po_context: null,
              data_quality_warnings: ["value_at_risk is NULL in source inbox data."],
            }),
            { status: 200 }
          )
        );
      }
      return Promise.resolve(
        new Response(
          JSON.stringify({
            total: 1,
            limit: 25,
            offset: 0,
            items: [
              {
                inbox_id: 1,
                customer: "Homeline Retail",
                so_id: "SO-128",
                so_due_date: "2026-12-25",
                so_value: "5000000.00",
                fg_code: "CH-60-BB",
                fg_name: "Chimney 60",
                build_date: "2026-12-18",
                planned_qty: 100,
                value_at_risk: null,
                rm_code: "RM-GLS-60B",
                rm_name: "Glass 60",
                qty_needed: 100,
                qty_usable: 0,
                stage: "PO not raised",
                source_owner: "Rohan Mehta",
                days_in_stage: 12,
                root_cause: "No PO for this order",
                severity: "Critical",
                vendor: null,
                po_id: null,
                workflow: { status: "Open", assigned_owner: "Rohan Mehta" },
                related_chases: [],
              },
            ],
          }),
          { status: 200 }
        )
      );
    });

    renderInbox();

    await waitFor(() => {
      expect(screen.getAllByText("518").length).toBeGreaterThan(0);
      expect(screen.getByText("SO-128")).toBeInTheDocument();
      expect(screen.getAllByText("Unavailable").length).toBeGreaterThan(0);
    });

    fireEvent.click(screen.getByText("SO-128"));
    await waitFor(() => {
      expect(screen.getByText("Inbox Issue #1")).toBeInTheDocument();
      expect(screen.getByText("CHS-ABC")).toBeInTheDocument();
    });

    const waitBtns = screen.getAllByRole("button", { name: "Waiting on Supplier" });
    fireEvent.click(waitBtns[waitBtns.length - 1]);
    await waitFor(() => {
      expect(screen.getByText(/Workflow updated: Waiting on Supplier/i)).toBeInTheDocument();
    });

    fetchMock.mockRestore();
  });
});

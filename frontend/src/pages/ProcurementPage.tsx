import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { fetchChaseRecommendations, fetchChaseSummary } from "../api/chase";
import { useDateFilters } from "../context/DateFilterContext";
import { Badge, severityToVariant } from "../components/ui/Badge";
import { Card, KpiCard } from "../components/ui/Card";
import { EmptyState, ErrorState, LoadingState } from "../components/ui/StateFeedback";
import { formatBlockerLabel, formatINR, formatNumber } from "../utils/format";

const PROCUREMENT_BLOCKERS = [
  "supplier_delivery_overdue",
  "no_po_raised",
  "po_awaiting_approval",
  "partial_receipt",
  "quality_inspection_pending",
  "quality_inspection_failed",
  "within_lead_time",
];

export function ProcurementPage() {
  const { asOf } = useDateFilters();

  const summaryQuery = useQuery({
    queryKey: ["chase", "summary", { as_of: asOf }],
    queryFn: () => fetchChaseSummary({ as_of: asOf }),
  });

  const recsQuery = useQuery({
    queryKey: ["chase", "recommendations", { as_of: asOf, limit: 100, offset: 0 }],
    queryFn: () => fetchChaseRecommendations({ as_of: asOf, limit: 100, offset: 0 }),
  });

  if (summaryQuery.isLoading || recsQuery.isLoading) {
    return <LoadingState message="Loading procurement visibility…" />;
  }

  if (summaryQuery.isError) {
    return (
      <ErrorState
        message={(summaryQuery.error as Error).message}
        onRetry={() => summaryQuery.refetch()}
      />
    );
  }

  const summary = summaryQuery.data;
  const items = (recsQuery.data?.items ?? []).filter((r) =>
    PROCUREMENT_BLOCKERS.includes(r.blocker_type)
  );

  const overdueCount = summary?.by_blocker_type["supplier_delivery_overdue"] ?? 0;
  const noPoCount = summary?.by_blocker_type["no_po_raised"] ?? 0;
  const draftPoCount = summary?.by_blocker_type["po_awaiting_approval"] ?? 0;
  const qcCount =
    (summary?.by_blocker_type["quality_inspection_pending"] ?? 0) +
    (summary?.by_blocker_type["quality_inspection_failed"] ?? 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Procurement Visibility</h1>
          <p className="text-xs text-slate-500">
            Material shortages, pending PO approvals, overdue deliveries, and IQC constraints as of{" "}
            <span className="font-mono font-medium">{asOf}</span>
          </p>
        </div>
        <Link
          to="/chase"
          className="inline-flex items-center gap-1.5 rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
        >
          Manage in Chase List <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <KpiCard
          label="Overdue Supplier POs"
          value={formatNumber(overdueCount)}
          subtext="Approved POs past promised date"
          accent={overdueCount > 0 ? "danger" : "success"}
        />
        <KpiCard
          label="No PO Raised"
          value={formatNumber(noPoCount)}
          subtext="RM shortages with no PO coverage"
          accent={noPoCount > 0 ? "danger" : "success"}
        />
        <KpiCard
          label="PO Awaiting Approval"
          value={formatNumber(draftPoCount)}
          subtext="Draft POs excluded from confirmed supply"
          accent={draftPoCount > 0 ? "warning" : "default"}
        />
        <KpiCard
          label="IQC Pending / Rejected"
          value={formatNumber(qcCount)}
          subtext="Receipts awaiting or failing quality check"
          accent={qcCount > 0 ? "warning" : "default"}
        />
      </div>

      <Card
        title="Procurement & Quality Constraints"
        subtitle="Derived directly from readiness blockers and PO/receipt records (top 100 by priority)"
      >
        {!items.length ? (
          <EmptyState title="No procurement constraints" />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 text-slate-500">
                <tr>
                  <th className="py-2 pr-4 font-medium">Severity</th>
                  <th className="py-2 pr-4 font-medium">Issue Type</th>
                  <th className="py-2 pr-4 font-medium">Material</th>
                  <th className="py-2 pr-4 font-medium">PO / Line</th>
                  <th className="py-2 pr-4 font-medium">Supplier</th>
                  <th className="py-2 pr-4 text-right font-medium">Shortage</th>
                  <th className="py-2 pr-4 text-right font-medium">Pending PO Qty</th>
                  <th className="py-2 pr-4 text-right font-medium">Days Overdue</th>
                  <th className="py-2 text-right font-medium">Value at Risk</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((r) => (
                  <tr key={r.chase_id} className="hover:bg-slate-50">
                    <td className="py-2.5 pr-4">
                      <Badge variant={severityToVariant(r.severity)}>{r.severity}</Badge>
                    </td>
                    <td className="py-2.5 pr-4 font-medium text-slate-800">
                      {formatBlockerLabel(r.blocker_type)}
                    </td>
                    <td className="py-2.5 pr-4">
                      <div className="font-mono font-medium text-slate-900">{r.material_code ?? "—"}</div>
                      {r.material_description && (
                        <div className="text-[11px] text-slate-500">{r.material_description}</div>
                      )}
                    </td>
                    <td className="py-2.5 pr-4 font-mono text-slate-700">{r.po_line_id ?? r.po_id ?? "—"}</td>
                    <td className="py-2.5 pr-4 text-slate-700">{r.vendor_name ?? "Unassigned"}</td>
                    <td className="py-2.5 pr-4 text-right tabular-nums">{formatNumber(r.shortage_qty)}</td>
                    <td className="py-2.5 pr-4 text-right tabular-nums">{formatNumber(r.pending_qty)}</td>
                    <td className="py-2.5 pr-4 text-right tabular-nums">
                      {r.days_overdue > 0 ? (
                        <span className="font-semibold text-rose-700">{r.days_overdue}d</span>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="py-2.5 text-right tabular-nums">{formatINR(r.value_at_risk)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}

import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ArrowRight } from "lucide-react";
import { fetchBlockers, fetchMonthly, fetchOverview } from "../api/readiness";
import { useDateFilters } from "../context/DateFilterContext";
import { Badge, prsToVariant, severityToVariant } from "../components/ui/Badge";
import { Card, KpiCard } from "../components/ui/Card";
import { PrsGauge } from "../components/ui/PrsGauge";
import { EmptyState, ErrorState, LoadingState } from "../components/ui/StateFeedback";
import { formatBlockerLabel, formatINR, formatNumber, formatPercent } from "../utils/format";

export function OverviewPage() {
  const { asOf, startDate, endDate } = useDateFilters();
  const filters = {
    as_of: asOf,
    start_date: startDate || undefined,
    end_date: endDate || undefined,
  };

  const overviewQuery = useQuery({
    queryKey: ["readiness", "overview", filters],
    queryFn: () => fetchOverview(filters),
  });

  const monthlyQuery = useQuery({
    queryKey: ["readiness", "monthly", filters],
    queryFn: () => fetchMonthly(filters),
  });

  const blockersQuery = useQuery({
    queryKey: ["readiness", "blockers", filters],
    queryFn: () => fetchBlockers(filters),
  });

  if (overviewQuery.isLoading) {
    return <LoadingState message="Loading Plan Readiness overview…" />;
  }

  if (overviewQuery.isError) {
    return (
      <ErrorState
        message={(overviewQuery.error as Error).message}
        onRetry={() => overviewQuery.refetch()}
      />
    );
  }

  const ov = overviewQuery.data;
  if (!ov) return <EmptyState />;

  const additionalBuildable = Math.max(0, ov.total_buildable_qty - ov.total_completed_qty);
  const criticalBlockers = (blockersQuery.data ?? [])
    .filter((b) => b.severity === "Critical")
    .slice(0, 8);

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Plan Readiness Overview</h1>
          <p className="text-xs text-slate-500">
            Confirmed final plans as of <span className="font-mono font-medium text-slate-700">{ov.as_of}</span>
            {ov.latest_snapshot_date && (
              <> · Latest inventory snapshot: <span className="font-mono font-medium text-slate-700">{ov.latest_snapshot_date}</span></>
            )}
          </p>
        </div>
        <div className="flex gap-2">
          <Link
            to="/chase"
            className="inline-flex items-center gap-1.5 rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
          >
            Open Chase List <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <KpiCard
          label="Plan Readiness Score"
          value={formatPercent(ov.prs)}
          subtext={`${formatNumber(ov.total_buildable_qty)} / ${formatNumber(ov.total_planned_qty)} units`}
          accent={ov.prs >= 80 ? "success" : ov.prs >= 50 ? "warning" : "danger"}
        />
        <KpiCard
          label="Completed / Additional Buildable"
          value={`${formatNumber(ov.total_completed_qty)} + ${formatNumber(additionalBuildable)}`}
          subtext={`Total buildable: ${formatNumber(ov.total_buildable_qty)} · Remaining: ${formatNumber(ov.total_remaining_qty)}`}
        />
        <KpiCard
          label="Unbuildable (Blocked)"
          value={formatNumber(ov.unbuildable_qty)}
          subtext={`${formatNumber(ov.blocked_plan_lines)} of ${formatNumber(ov.eligible_plan_lines)} eligible lines blocked`}
          accent={ov.unbuildable_qty > 0 ? "danger" : "success"}
        />
        <KpiCard
          label="Value at Risk"
          value={formatINR(ov.value_at_risk)}
          subtext={`Planned: ${formatINR(ov.planned_value)} · Buildable: ${formatINR(ov.buildable_value)}`}
          accent="warning"
        />
      </div>

      {/* PRS Gauge + Operational Summary */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card
          title="Readiness Score Breakdown"
          subtitle="PRS = (Total Buildable FG Qty / Total Planned FG Qty) × 100"
          className="lg:col-span-2"
        >
          <PrsGauge
            prs={ov.prs}
            totalBuildable={ov.total_buildable_qty}
            totalCompleted={ov.total_completed_qty}
            totalRemaining={ov.total_remaining_qty}
            totalPlanned={ov.total_planned_qty}
          />
        </Card>

        <Card title="Operational Scope" subtitle="Plan eligibility & data notes">
          <dl className="space-y-2.5 text-xs">
            <div className="flex justify-between">
              <dt className="text-slate-500">Eligible final plan lines</dt>
              <dd className="font-semibold tabular-nums text-slate-900">{formatNumber(ov.eligible_plan_lines)}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-slate-500">Excluded draft lines</dt>
              <dd className="font-semibold tabular-nums text-slate-700">{formatNumber(ov.excluded_draft_lines)}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-slate-500">Excluded cancelled SO lines</dt>
              <dd className="font-semibold tabular-nums text-slate-700">{formatNumber(ov.excluded_cancelled_so_lines)}</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-slate-500">Lines missing SO unit price</dt>
              <dd className="font-semibold tabular-nums text-slate-700">{formatNumber(ov.lines_missing_price)}</dd>
            </div>
          </dl>
          <p className="mt-4 rounded-md bg-slate-50 p-2.5 text-[11px] leading-relaxed text-slate-600 border border-slate-200">
            {ov.historical_limitation_note}
          </p>
        </Card>
      </div>

      {/* Monthly Readiness Chart */}
      <Card
        title="Monthly Planned vs. Buildable Quantities"
        subtitle="Final production plans grouped by build month"
      >
        {monthlyQuery.isLoading ? (
          <LoadingState message="Loading monthly chart…" />
        ) : monthlyQuery.isError ? (
          <ErrorState message={(monthlyQuery.error as Error).message} />
        ) : !monthlyQuery.data?.length ? (
          <EmptyState title="No monthly data" />
        ) : (
          <div className="space-y-5">
            <div className="h-72 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={monthlyQuery.data} margin={{ top: 8, right: 16, left: 8, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="month" tick={{ fontSize: 12, fill: "#475569" }} />
                  <YAxis tick={{ fontSize: 12, fill: "#475569" }} />
                  <Tooltip
                    formatter={(value: number, name: string) => [formatNumber(value), name]}
                    contentStyle={{ fontSize: 12, borderRadius: 6, borderColor: "#cbd5e1" }}
                  />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar dataKey="planned_qty" name="Planned Qty" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="buildable_qty" name="Buildable Qty" fill="#0f172a" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 text-slate-500">
                  <tr>
                    <th className="py-2 pr-4 font-medium">Month</th>
                    <th className="py-2 pr-4 font-medium">Plan Version</th>
                    <th className="py-2 pr-4 text-right font-medium">Planned</th>
                    <th className="py-2 pr-4 text-right font-medium">Completed</th>
                    <th className="py-2 pr-4 text-right font-medium">Buildable</th>
                    <th className="py-2 pr-4 text-right font-medium">PRS</th>
                    <th className="py-2 text-right font-medium">Value at Risk</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {monthlyQuery.data.map((m) => (
                    <tr key={m.month}>
                      <td className="py-2.5 pr-4 font-mono font-medium text-slate-900">{m.month}</td>
                      <td className="py-2.5 pr-4 text-slate-600">{m.plan_versions.join(", ")}</td>
                      <td className="py-2.5 pr-4 text-right tabular-nums">{formatNumber(m.planned_qty)}</td>
                      <td className="py-2.5 pr-4 text-right tabular-nums">{formatNumber(m.completed_qty)}</td>
                      <td className="py-2.5 pr-4 text-right tabular-nums font-medium text-slate-900">{formatNumber(m.buildable_qty)}</td>
                      <td className="py-2.5 pr-4 text-right">
                        <Badge variant={prsToVariant(m.prs)}>{formatPercent(m.prs)}</Badge>
                      </td>
                      <td className="py-2.5 text-right tabular-nums text-slate-700">{formatINR(m.value_at_risk)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </Card>

      {/* Critical Blockers */}
      <Card
        title="Critical Production Blockers"
        subtitle="Top critical issues returned by the readiness blocker service"
        action={
          <div className="flex gap-3 text-xs font-medium">
            <Link to="/orders" className="text-slate-700 hover:text-slate-900 underline">
              View Orders
            </Link>
            <Link to="/chase" className="text-amber-700 hover:text-amber-900 underline">
              Chase Recommendations
            </Link>
          </div>
        }
      >
        {blockersQuery.isLoading ? (
          <LoadingState message="Loading blockers…" />
        ) : blockersQuery.isError ? (
          <ErrorState message={(blockersQuery.error as Error).message} />
        ) : criticalBlockers.length === 0 ? (
          <EmptyState title="No critical blockers" description="No critical blockers found for the selected scope." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 text-slate-500">
                <tr>
                  <th className="py-2 pr-4 font-medium">Severity</th>
                  <th className="py-2 pr-4 font-medium">Blocker Type</th>
                  <th className="py-2 pr-4 font-medium">Order / FG</th>
                  <th className="py-2 pr-4 font-medium">Material</th>
                  <th className="py-2 pr-4 text-right font-medium">Shortage</th>
                  <th className="py-2 font-medium">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {criticalBlockers.map((b, idx) => (
                  <tr key={`${b.plan_line_id}-${b.rm_code}-${b.blocker_type}-${idx}`}>
                    <td className="py-2.5 pr-4">
                      <Badge variant={severityToVariant(b.severity)}>{b.severity}</Badge>
                    </td>
                    <td className="py-2.5 pr-4 font-medium text-slate-800">
                      {formatBlockerLabel(b.blocker_type)}
                    </td>
                    <td className="py-2.5 pr-4 font-mono text-slate-700">
                      {b.so_id ?? "—"} {b.fg_code ? `· ${b.fg_code}` : ""}
                    </td>
                    <td className="py-2.5 pr-4 font-mono text-slate-700">{b.rm_code ?? "—"}</td>
                    <td className="py-2.5 pr-4 text-right tabular-nums">
                      {formatNumber(b.shortage_qty)}
                    </td>
                    <td className="py-2.5 text-slate-600">{b.explanation}</td>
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

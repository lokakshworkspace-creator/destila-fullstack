import { useMemo, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertCircle, History, Play } from "lucide-react";
import {
  fetchAvailablePeriods,
  runBacktestApi,
  type BacktestRunResponse,
  type CutoffInterval,
} from "../api/backtesting";
import { Badge } from "../components/ui/Badge";
import { Card, KpiCard } from "../components/ui/Card";
import { EmptyState, ErrorState } from "../components/ui/StateFeedback";
import { formatINR, formatNumber, formatPercent } from "../utils/format";

function outcomeToVariant(cls: string): "success" | "warning" | "danger" | "info" | "neutral" {
  switch (cls) {
    case "Fully realized":
      return "success";
    case "Exceeded forecast buildability":
      return "info";
    case "Partially realized":
      return "warning";
    case "Not realized":
      return "danger";
    default:
      return "neutral";
  }
}

export function BacktestingPage() {
  const [startDate, setStartDate] = useState("2026-10-05");
  const [endDate, setEndDate] = useState("2026-12-01");
  const [windowDays, setWindowDays] = useState("30");
  const [interval, setInterval] = useState<CutoffInterval>("monthly");
  const [productCode, setProductCode] = useState("");
  const [orderId, setOrderId] = useState("");
  const [outcomeFilter, setOutcomeFilter] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [result, setResult] = useState<BacktestRunResponse | null>(null);

  const periodsQuery = useQuery({
    queryKey: ["backtesting", "available-periods"],
    queryFn: fetchAvailablePeriods,
  });

  const runMutation = useMutation({
    mutationFn: () =>
      runBacktestApi({
        start_date: startDate,
        end_date: endDate,
        evaluation_window_days: Number(windowDays),
        cutoff_interval: interval,
        product_code: productCode.trim() || undefined,
        order_id: orderId.trim() || undefined,
      }),
    onSuccess: (data) => {
      setResult(data);
      setFormError(null);
    },
    onError: (err: Error) => {
      setFormError(err.message);
    },
  });

  const handleRun = () => {
    setFormError(null);
    if (!startDate || !endDate) {
      setFormError("Start date and end date are required.");
      return;
    }
    if (startDate > endDate) {
      setFormError("Start date must precede end date.");
      return;
    }
    const days = Number(windowDays);
    if (!Number.isInteger(days) || days <= 0 || days > 90) {
      setFormError("Evaluation window must be between 1 and 90 days.");
      return;
    }
    runMutation.mutate();
  };

  const filteredOutcomes = useMemo(() => {
    const rows = result?.order_outcomes ?? [];
    if (!outcomeFilter) return rows;
    return rows.filter((o) => o.outcome_classification === outcomeFilter);
  }, [result, outcomeFilter]);

  const periods = periodsQuery.data;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">
          Backtesting &amp; Historical Validation
        </h1>
        <p className="text-xs text-slate-500">
          Compare historical PRS assessments at past cutoffs against subsequent realized production outcomes
        </p>
      </div>

      {/* Available Periods Banner */}
      {periods && (
        <Card title="Available Historical Data Window" subtitle="Reconstructed strictly from imported snapshots, receipts, QC, and actuals">
          <div className="grid grid-cols-1 gap-3 text-xs sm:grid-cols-3">
            <div className="rounded border border-slate-200 bg-slate-50 p-3">
              <div className="text-slate-500">Inventory Snapshots ({periods.snapshot_dates.length})</div>
              <div className="mt-1 font-mono font-semibold text-slate-900">
                {periods.earliest_snapshot_date ?? "—"} .. {periods.latest_snapshot_date ?? "—"}
              </div>
            </div>
            <div className="rounded border border-slate-200 bg-slate-50 p-3">
              <div className="text-slate-500">Production Actuals Window</div>
              <div className="mt-1 font-mono font-semibold text-slate-900">
                {periods.actuals_min_date ?? "—"} .. {periods.actuals_max_date ?? "—"}
              </div>
            </div>
            <div className="rounded border border-slate-200 bg-slate-50 p-3">
              <div className="text-slate-500">Final Plan Versions</div>
              <div className="mt-1 font-mono text-slate-900">
                {periods.final_plan_versions.map((v) => v.plan_version).join(", ") || "None"}
              </div>
            </div>
          </div>
        </Card>
      )}

      {/* Configuration */}
      <Card title="Backtest Configuration">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-7">
          <div>
            <label className="block text-[11px] font-medium text-slate-600">Start Cutoff</label>
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs"
            />
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-600">End Cutoff</label>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs"
            />
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-600">Window (Days)</label>
            <input
              type="number"
              min={1}
              max={90}
              value={windowDays}
              onChange={(e) => setWindowDays(e.target.value)}
              className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs"
            />
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-600">Interval</label>
            <select
              value={interval}
              onChange={(e) => setInterval(e.target.value as CutoffInterval)}
              className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            >
              <option value="monthly">Monthly</option>
              <option value="weekly">Weekly</option>
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-600">Product (FG)</label>
            <input
              type="text"
              placeholder="Optional"
              value={productCode}
              onChange={(e) => setProductCode(e.target.value)}
              className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs"
            />
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-600">Sales Order</label>
            <input
              type="text"
              placeholder="Optional"
              value={orderId}
              onChange={(e) => setOrderId(e.target.value)}
              className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs"
            />
          </div>
          <div className="flex items-end">
            <button
              type="button"
              disabled={runMutation.isPending}
              onClick={handleRun}
              className="inline-flex w-full items-center justify-center gap-1.5 rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              {runMutation.isPending ? "Running…" : "Run Backtest"}
            </button>
          </div>
        </div>
        {formError && (
          <div className="mt-3">
            <ErrorState title="Backtest Validation / Execution Error" message={formError} />
          </div>
        )}
      </Card>

      {/* Results */}
      {!result ? (
        <EmptyState
          title="No backtest executed yet"
          description="Configure historical cutoffs above and click Run Backtest to evaluate readiness vs. realized production."
        />
      ) : (
        <div className="space-y-6">
          {/* Summary KPIs */}
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <KpiCard
              label="Avg Historical PRS"
              value={formatPercent(result.summary.avg_historical_prs)}
              subtext={`Across ${result.summary.cutoff_count} cutoff(s)`}
            />
            <KpiCard
              label="Avg Production Realization"
              value={
                result.summary.avg_production_realization_pct !== null
                  ? formatPercent(result.summary.avg_production_realization_pct)
                  : "N/A"
              }
              subtext={`Actual / Planned Remaining (${formatNumber(result.summary.total_actual_subsequent_qty)} / ${formatNumber(result.summary.total_planned_remaining_qty)})`}
            />
            <KpiCard
              label="Historical Buildable Remaining"
              value={formatNumber(result.summary.total_buildable_remaining_qty)}
              subtext={`Avg Buildability Realization: ${
                result.summary.avg_buildability_realization_pct !== null
                  ? formatPercent(result.summary.avg_buildability_realization_pct)
                  : "N/A"
              }`}
            />
            <KpiCard
              label="Net Quantity Error"
              value={`${result.summary.total_quantity_error >= 0 ? "+" : ""}${formatNumber(result.summary.total_quantity_error)}`}
              subtext="Actual Subsequent − Buildable Remaining"
            />
          </div>

          {/* Trend Charts */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card title="Historical PRS vs. Production Realization (%)" subtitle="Cutoff-level trend">
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={result.cutoffs} margin={{ top: 8, right: 16, left: 8, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="cutoff_date" tick={{ fontSize: 11, fill: "#475569" }} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: "#475569" }} />
                    <Tooltip contentStyle={{ fontSize: 12, borderRadius: 6 }} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Line type="monotone" dataKey="historical_prs" name="Historical PRS (%)" stroke="#0f172a" strokeWidth={2} />
                    <Line type="monotone" dataKey="production_realization_pct" name="Prod. Realization (%)" stroke="#d97706" strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card title="Planned vs. Buildable vs. Actual Subsequent Qty" subtitle="Within each cutoff evaluation window">
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={result.cutoffs} margin={{ top: 8, right: 16, left: 8, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="cutoff_date" tick={{ fontSize: 11, fill: "#475569" }} />
                    <YAxis tick={{ fontSize: 11, fill: "#475569" }} />
                    <Tooltip contentStyle={{ fontSize: 12, borderRadius: 6 }} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="planned_remaining_qty" name="Planned Remaining" fill="#94a3b8" />
                    <Bar dataKey="buildable_remaining_qty" name="Buildable Remaining" fill="#0f172a" />
                    <Bar dataKey="actual_subsequent_qty" name="Actual Subsequent" fill="#059669" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>

          {/* Cutoff Table */}
          <Card title="Cutoff Comparison Table">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 text-slate-500">
                  <tr>
                    <th className="py-2 pr-4 font-medium">Cutoff</th>
                    <th className="py-2 pr-4 font-medium">Eval Window</th>
                    <th className="py-2 pr-4 font-medium">Snapshot</th>
                    <th className="py-2 pr-4 text-right font-medium">Hist PRS</th>
                    <th className="py-2 pr-4 text-right font-medium">Planned Rem.</th>
                    <th className="py-2 pr-4 text-right font-medium">Buildable Rem.</th>
                    <th className="py-2 pr-4 text-right font-medium">Actual Subseq.</th>
                    <th className="py-2 pr-4 text-right font-medium">Prod. Realiz.</th>
                    <th className="py-2 pr-4 text-right font-medium">Qty Error</th>
                    <th className="py-2 text-right font-medium">Value at Risk</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {result.cutoffs.map((c) => (
                    <tr key={c.cutoff_date}>
                      <td className="py-2.5 pr-4 font-mono font-semibold text-slate-900">{c.cutoff_date}</td>
                      <td className="py-2.5 pr-4 font-mono text-slate-600">{c.window_start} .. {c.window_end}</td>
                      <td className="py-2.5 pr-4 font-mono text-slate-600">{c.latest_snapshot_date ?? "None"}</td>
                      <td className="py-2.5 pr-4 text-right font-medium">{formatPercent(c.historical_prs)}</td>
                      <td className="py-2.5 pr-4 text-right tabular-nums">{formatNumber(c.planned_remaining_qty)}</td>
                      <td className="py-2.5 pr-4 text-right tabular-nums">{formatNumber(c.buildable_remaining_qty)}</td>
                      <td className="py-2.5 pr-4 text-right tabular-nums font-medium">{formatNumber(c.actual_subsequent_qty)}</td>
                      <td className="py-2.5 pr-4 text-right tabular-nums">
                        {c.production_realization_pct !== null ? formatPercent(c.production_realization_pct) : "N/A"}
                      </td>
                      <td className="py-2.5 pr-4 text-right tabular-nums">
                        {c.quantity_error >= 0 ? "+" : ""}{formatNumber(c.quantity_error)}
                      </td>
                      <td className="py-2.5 text-right tabular-nums">{formatINR(c.value_at_risk)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          {/* Order-Level Outcomes */}
          <Card
            title={`Order-Level Outcomes (${filteredOutcomes.length})`}
            action={
              <select
                value={outcomeFilter}
                onChange={(e) => setOutcomeFilter(e.target.value)}
                className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs"
              >
                <option value="">All Classifications</option>
                <option value="Fully realized">Fully realized</option>
                <option value="Partially realized">Partially realized</option>
                <option value="Not realized">Not realized</option>
                <option value="Exceeded forecast buildability">Exceeded forecast buildability</option>
              </select>
            }
          >
            {filteredOutcomes.length === 0 ? (
              <EmptyState title="No order outcomes match this classification" />
            ) : (
              <div className="max-h-96 overflow-auto">
                <table className="w-full text-left text-xs">
                  <thead className="sticky top-0 border-b border-slate-200 bg-white text-slate-500">
                    <tr>
                      <th className="py-2 pr-4 font-medium">Cutoff</th>
                      <th className="py-2 pr-4 font-medium">SO ID</th>
                      <th className="py-2 pr-4 font-medium">Customer</th>
                      <th className="py-2 pr-4 font-medium">FG Codes</th>
                      <th className="py-2 pr-4 text-right font-medium">Planned Rem.</th>
                      <th className="py-2 pr-4 text-right font-medium">Buildable Rem.</th>
                      <th className="py-2 pr-4 text-right font-medium">Actual Subseq.</th>
                      <th className="py-2 pr-4 text-right font-medium">Realiz. %</th>
                      <th className="py-2 font-medium">Classification</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {filteredOutcomes.map((o, idx) => (
                      <tr key={`${o.cutoff_date}-${o.so_id}-${idx}`}>
                        <td className="py-2 pr-4 font-mono text-slate-600">{o.cutoff_date}</td>
                        <td className="py-2 pr-4 font-mono font-semibold text-slate-900">{o.so_id}</td>
                        <td className="py-2 pr-4 text-slate-700">{o.customer_name}</td>
                        <td className="py-2 pr-4 font-mono text-slate-600">{o.fg_codes.join(", ")}</td>
                        <td className="py-2 pr-4 text-right tabular-nums">{formatNumber(o.planned_remaining_qty)}</td>
                        <td className="py-2 pr-4 text-right tabular-nums">{formatNumber(o.buildable_remaining_qty)}</td>
                        <td className="py-2 pr-4 text-right tabular-nums font-medium">{formatNumber(o.actual_subsequent_qty)}</td>
                        <td className="py-2 pr-4 text-right tabular-nums">
                          {o.production_realization_pct !== null ? formatPercent(o.production_realization_pct) : "N/A"}
                        </td>
                        <td className="py-2">
                          <Badge variant={outcomeToVariant(o.outcome_classification)}>
                            {o.outcome_classification}
                          </Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          {/* Visible Limitations & Warnings */}
          <Card title="Historical Data Limitations & Warnings" subtitle="Explicit methodological caveats">
            <div className="space-y-2 text-xs text-slate-700">
              {result.cutoffs.flatMap((c) =>
                c.warnings.map((w, i) => (
                  <div key={`${c.cutoff_date}-${i}`} className="flex items-start gap-2 rounded border border-amber-200 bg-amber-50 p-2.5 text-amber-900">
                    <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
                    <span><strong className="font-mono">{c.cutoff_date}:</strong> {w}</span>
                  </div>
                ))
              )}
              <ul className="list-disc space-y-1 pl-5 pt-1 text-slate-600">
                {result.limitations.map((lim, i) => (
                  <li key={i}>{lim}</li>
                ))}
              </ul>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}

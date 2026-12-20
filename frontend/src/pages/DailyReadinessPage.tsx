import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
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
import { ArrowUpDown } from "lucide-react";
import { fetchDaily, type DailyReadinessItem } from "../api/readiness";
import { useDateFilters } from "../context/DateFilterContext";
import { Badge, prsToVariant } from "../components/ui/Badge";
import { Card } from "../components/ui/Card";
import { EmptyState, ErrorState, LoadingState } from "../components/ui/StateFeedback";
import { formatINR, formatNumber, formatPercent } from "../utils/format";

type SortKey = "build_date" | "planned_qty" | "buildable_qty" | "prs" | "unbuildable_qty";

export function DailyReadinessPage() {
  const { asOf, startDate, setStartDate, endDate, setEndDate, resetDateRange } = useDateFilters();
  const [sortKey, setSortKey] = useState<SortKey>("build_date");
  const [sortAsc, setSortAsc] = useState<boolean>(true);

  const filters = {
    as_of: asOf,
    start_date: startDate || undefined,
    end_date: endDate || undefined,
  };

  const query = useQuery({
    queryKey: ["readiness", "daily", filters],
    queryFn: () => fetchDaily(filters),
  });

  const sortedData = useMemo(() => {
    const rows = [...(query.data ?? [])];
    rows.sort((a: DailyReadinessItem, b: DailyReadinessItem) => {
      const av = a[sortKey];
      const bv = b[sortKey];
      if (av < bv) return sortAsc ? -1 : 1;
      if (av > bv) return sortAsc ? 1 : -1;
      return 0;
    });
    return rows;
  }, [query.data, sortKey, sortAsc]);

  const toggleSort = (key: SortKey) => {
    if (sortKey === key) setSortAsc((p) => !p);
    else {
      setSortKey(key);
      setSortAsc(true);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">Daily Readiness</h1>
          <p className="text-xs text-slate-500">
            Daily planned vs. buildable schedule as of <span className="font-mono font-medium">{asOf}</span>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label className="text-xs text-slate-600">
            From:
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="ml-1.5 rounded-md border border-slate-300 bg-white px-2 py-1 text-xs"
            />
          </label>
          <label className="text-xs text-slate-600">
            To:
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="ml-1.5 rounded-md border border-slate-300 bg-white px-2 py-1 text-xs"
            />
          </label>
          {(startDate || endDate) && (
            <button
              type="button"
              onClick={resetDateRange}
              className="rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs text-slate-600 hover:bg-slate-100"
            >
              Clear Range
            </button>
          )}
        </div>
      </div>

      {query.isLoading ? (
        <LoadingState message="Loading daily readiness…" />
      ) : query.isError ? (
        <ErrorState message={(query.error as Error).message} onRetry={() => query.refetch()} />
      ) : !sortedData.length ? (
        <EmptyState title="No daily plan lines" description="No eligible final plan lines match this date range." />
      ) : (
        <>
          <Card title="Daily Planned vs. Buildable Trend">
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={query.data} margin={{ top: 8, right: 16, left: 8, bottom: 4 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="build_date" tick={{ fontSize: 11, fill: "#475569" }} />
                  <YAxis tick={{ fontSize: 11, fill: "#475569" }} />
                  <Tooltip contentStyle={{ fontSize: 12, borderRadius: 6 }} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Bar dataKey="planned_qty" name="Planned" fill="#94a3b8" />
                  <Bar dataKey="buildable_qty" name="Buildable" fill="#0f172a" />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card title={`Daily Schedule (${sortedData.length} days)`}>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 text-slate-500">
                  <tr>
                    {(
                      [
                        ["build_date", "Build Date"],
                        ["planned_qty", "Planned"],
                        ["completed_qty", "Completed"],
                        ["remaining_qty", "Remaining"],
                        ["buildable_qty", "Buildable"],
                        ["unbuildable_qty", "Blocked Qty"],
                        ["prs", "PRS"],
                      ] as const
                    ).map(([key, label]) => (
                      <th key={key} className="py-2 pr-4 font-medium">
                        {key === "completed_qty" || key === "remaining_qty" ? (
                          <span className="block text-right">{label}</span>
                        ) : (
                          <button
                            type="button"
                            onClick={() => toggleSort(key)}
                            className="inline-flex items-center gap-1 hover:text-slate-900"
                          >
                            {label}
                            <ArrowUpDown className="h-3 w-3" />
                          </button>
                        )}
                      </th>
                    ))}
                    <th className="py-2 pr-4 text-right font-medium">RM Shortage</th>
                    <th className="py-2 text-right font-medium">Value at Risk</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {sortedData.map((d) => (
                    <tr key={d.build_date} className="hover:bg-slate-50">
                      <td className="py-2.5 pr-4 font-mono font-medium text-slate-900">{d.build_date}</td>
                      <td className="py-2.5 pr-4 text-right tabular-nums">{formatNumber(d.planned_qty)}</td>
                      <td className="py-2.5 pr-4 text-right tabular-nums">{formatNumber(d.completed_qty)}</td>
                      <td className="py-2.5 pr-4 text-right tabular-nums">{formatNumber(d.remaining_qty)}</td>
                      <td className="py-2.5 pr-4 text-right tabular-nums font-medium">{formatNumber(d.buildable_qty)}</td>
                      <td className="py-2.5 pr-4 text-right tabular-nums text-rose-700">{formatNumber(d.unbuildable_qty)}</td>
                      <td className="py-2.5 pr-4">
                        <Badge variant={prsToVariant(d.prs)}>{formatPercent(d.prs)}</Badge>
                      </td>
                      <td className="py-2.5 pr-4 text-right tabular-nums">{formatNumber(d.total_rm_shortage_qty)}</td>
                      <td className="py-2.5 text-right tabular-nums">{formatINR(d.value_at_risk)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}

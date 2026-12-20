import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { X } from "lucide-react";
import {
  fetchChaseDetail,
  fetchChaseRecommendations,
  fetchChaseSummary,
  updateChaseStatus,
  type ChaseStatus,
} from "../api/chase";
import { useDateFilters } from "../context/DateFilterContext";
import { Badge, severityToVariant, statusToVariant } from "../components/ui/Badge";
import { Card, KpiCard } from "../components/ui/Card";
import { EmptyState, ErrorState, LoadingState } from "../components/ui/StateFeedback";
import { formatBlockerLabel, formatINR, formatNumber } from "../utils/format";

const PAGE_SIZE = 25;
const STATUS_OPTIONS: ChaseStatus[] = ["Open", "In Progress", "Resolved", "Dismissed"];

export function ChaseListPage() {
  const { asOf } = useDateFilters();
  const queryClient = useQueryClient();

  const [severity, setSeverity] = useState("");
  const [status, setStatus] = useState("");
  const [blockerType, setBlockerType] = useState("");
  const [vendorId, setVendorId] = useState("");
  const [buyerId, setBuyerId] = useState("");
  const [materialCode, setMaterialCode] = useState("");
  const [soId, setSoId] = useState("");
  const [offset, setOffset] = useState(0);

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [notes, setNotes] = useState("");
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const baseFilters = {
    as_of: asOf,
    severity: severity || undefined,
    status: status || undefined,
    blocker_type: blockerType || undefined,
    vendor_id: vendorId.trim() || undefined,
    buyer_id: buyerId.trim() || undefined,
    material_code: materialCode.trim() || undefined,
    so_id: soId.trim() || undefined,
  };

  const summaryQuery = useQuery({
    queryKey: ["chase", "summary", baseFilters],
    queryFn: () => fetchChaseSummary(baseFilters),
  });

  const listQuery = useQuery({
    queryKey: ["chase", "recommendations", { ...baseFilters, limit: PAGE_SIZE, offset }],
    queryFn: () =>
      fetchChaseRecommendations({ ...baseFilters, limit: PAGE_SIZE, offset }),
  });

  const detailQuery = useQuery({
    queryKey: ["chase", "detail", selectedId, asOf],
    queryFn: () => fetchChaseDetail(selectedId!, asOf),
    enabled: Boolean(selectedId),
  });

  const statusMutation = useMutation({
    mutationFn: ({ chaseId, nextStatus }: { chaseId: string; nextStatus: ChaseStatus }) =>
      updateChaseStatus(chaseId, { status: nextStatus, notes: notes.trim() || undefined }, asOf),
    onSuccess: (res) => {
      setFeedback({ type: "ok", text: `Updated ${res.chase_id} to "${res.status}".` });
      setNotes("");
      queryClient.invalidateQueries({ queryKey: ["chase"] });
    },
    onError: (err: Error) => {
      setFeedback({ type: "err", text: err.message });
    },
  });

  const resetFilters = () => {
    setSeverity("");
    setStatus("");
    setBlockerType("");
    setVendorId("");
    setBuyerId("");
    setMaterialCode("");
    setSoId("");
    setOffset(0);
  };

  const summary = summaryQuery.data;
  const pageData = listQuery.data;
  const total = pageData?.total ?? 0;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Chase List</h1>
        <p className="text-xs text-slate-500">
          Prioritized procurement &amp; operational follow-ups as of{" "}
          <span className="font-mono font-medium">{asOf}</span>
        </p>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
        <KpiCard
          label="Total Recommendations"
          value={formatNumber(summary?.total_recommendations ?? 0)}
          subtext={`Value at risk: ${formatINR(summary?.total_value_at_risk)}`}
        />
        <KpiCard
          label="Critical"
          value={formatNumber(summary?.by_severity["Critical"] ?? 0)}
          accent="danger"
        />
        <KpiCard
          label="Warning"
          value={formatNumber(summary?.by_severity["Warning"] ?? 0)}
          accent="warning"
        />
        <KpiCard
          label="Watch"
          value={formatNumber(summary?.by_severity["Watch"] ?? 0)}
        />
        <KpiCard
          label="Open / In Progress"
          value={`${formatNumber(summary?.by_status["Open"] ?? 0)} / ${formatNumber(summary?.by_status["In Progress"] ?? 0)}`}
        />
      </div>

      {/* Filters */}
      <Card>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-8">
          <div>
            <label className="block text-[11px] font-medium text-slate-500">Severity</label>
            <select
              value={severity}
              onChange={(e) => { setSeverity(e.target.value); setOffset(0); }}
              className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs"
            >
              <option value="">All</option>
              <option value="Critical">Critical</option>
              <option value="Warning">Warning</option>
              <option value="Watch">Watch</option>
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-500">Status</label>
            <select
              value={status}
              onChange={(e) => { setStatus(e.target.value); setOffset(0); }}
              className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs"
            >
              <option value="">All</option>
              {STATUS_OPTIONS.map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-500">Blocker Type</label>
            <select
              value={blockerType}
              onChange={(e) => { setBlockerType(e.target.value); setOffset(0); }}
              className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs"
            >
              <option value="">All</option>
              {Object.keys(summary?.by_blocker_type ?? {}).sort().map((bt) => (
                <option key={bt} value={bt}>{formatBlockerLabel(bt)}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-500">Vendor ID</label>
            <input
              type="text"
              placeholder="e.g. V24"
              value={vendorId}
              onChange={(e) => { setVendorId(e.target.value); setOffset(0); }}
              className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5 text-xs"
            />
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-500">Buyer ID</label>
            <input
              type="text"
              placeholder="e.g. P08"
              value={buyerId}
              onChange={(e) => { setBuyerId(e.target.value); setOffset(0); }}
              className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5 text-xs"
            />
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-500">Material</label>
            <input
              type="text"
              placeholder="e.g. RM-BKP-60"
              value={materialCode}
              onChange={(e) => { setMaterialCode(e.target.value); setOffset(0); }}
              className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5 text-xs"
            />
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-500">Sales Order</label>
            <input
              type="text"
              placeholder="e.g. SO-172"
              value={soId}
              onChange={(e) => { setSoId(e.target.value); setOffset(0); }}
              className="mt-1 w-full rounded-md border border-slate-300 px-2 py-1.5 text-xs"
            />
          </div>
          <div className="flex items-end">
            <button
              type="button"
              onClick={resetFilters}
              className="w-full rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              Reset
            </button>
          </div>
        </div>
      </Card>

      {feedback && (
        <div
          className={`flex items-center justify-between rounded-md border px-4 py-2.5 text-xs ${
            feedback.type === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
              : "border-rose-200 bg-rose-50 text-rose-800"
          }`}
        >
          <span>{feedback.text}</span>
          <button type="button" onClick={() => setFeedback(null)} className="font-medium underline">
            Dismiss
          </button>
        </div>
      )}

      {/* Table + Optional Detail Panel */}
      <div className={`grid grid-cols-1 gap-6 ${selectedId ? "xl:grid-cols-3" : ""}`}>
        <Card
          title={`Recommendations (${formatNumber(total)})`}
          subtitle="Click a row to inspect affected orders and update status"
          className={selectedId ? "xl:col-span-2" : ""}
        >
          {listQuery.isLoading ? (
            <LoadingState message="Loading chase recommendations…" />
          ) : listQuery.isError ? (
            <ErrorState message={(listQuery.error as Error).message} onRetry={() => listQuery.refetch()} />
          ) : !pageData?.items.length ? (
            <EmptyState title="No chase recommendations match these filters" />
          ) : (
            <div className="space-y-4">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 text-slate-500">
                    <tr>
                      <th className="py-2 pr-3 font-medium">Priority</th>
                      <th className="py-2 pr-3 font-medium">Severity</th>
                      <th className="py-2 pr-3 font-medium">Material</th>
                      <th className="py-2 pr-3 font-medium">Blocker</th>
                      <th className="py-2 pr-3 font-medium">PO</th>
                      <th className="py-2 pr-3 font-medium">Supplier / Buyer</th>
                      <th className="py-2 pr-3 text-right font-medium">Shortage</th>
                      <th className="py-2 pr-3 text-right font-medium">Overdue</th>
                      <th className="py-2 pr-3 text-right font-medium">FG Qty</th>
                      <th className="py-2 pr-3 text-right font-medium">Value at Risk</th>
                      <th className="py-2 font-medium">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {pageData.items.map((item) => (
                      <tr
                        key={item.chase_id}
                        onClick={() => setSelectedId(item.chase_id)}
                        className={`cursor-pointer hover:bg-slate-50 ${
                          selectedId === item.chase_id ? "bg-amber-50/60" : ""
                        }`}
                      >
                        <td className="py-2.5 pr-3 font-mono font-semibold tabular-nums text-slate-900">
                          {item.priority_score.toFixed(0)}
                        </td>
                        <td className="py-2.5 pr-3">
                          <Badge variant={severityToVariant(item.severity)}>{item.severity}</Badge>
                        </td>
                        <td className="py-2.5 pr-3 font-mono text-slate-900">
                          {item.material_code ?? item.fg_code ?? "—"}
                        </td>
                        <td className="py-2.5 pr-3 text-slate-700">
                          {formatBlockerLabel(item.blocker_type)}
                        </td>
                        <td className="py-2.5 pr-3 font-mono text-slate-700">{item.po_id ?? "—"}</td>
                        <td className="py-2.5 pr-3 text-slate-700">
                          <div>{item.vendor_name ?? "—"}</div>
                          {item.buyer_name && (
                            <div className="text-[11px] text-slate-500">{item.buyer_name}</div>
                          )}
                        </td>
                        <td className="py-2.5 pr-3 text-right tabular-nums">{formatNumber(item.shortage_qty)}</td>
                        <td className="py-2.5 pr-3 text-right tabular-nums">
                          {item.days_overdue > 0 ? `${item.days_overdue}d` : "—"}
                        </td>
                        <td className="py-2.5 pr-3 text-right tabular-nums">{formatNumber(item.affected_production_qty)}</td>
                        <td className="py-2.5 pr-3 text-right tabular-nums">{formatINR(item.value_at_risk)}</td>
                        <td className="py-2.5">
                          <Badge variant={statusToVariant(item.status)}>{item.status}</Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Pagination */}
              <div className="flex items-center justify-between border-t border-slate-100 pt-3 text-xs text-slate-600">
                <span>
                  Showing {offset + 1}–{Math.min(offset + PAGE_SIZE, total)} of {formatNumber(total)}
                </span>
                <div className="flex gap-2">
                  <button
                    type="button"
                    disabled={offset === 0}
                    onClick={() => setOffset((o) => Math.max(0, o - PAGE_SIZE))}
                    className="rounded border border-slate-200 px-2.5 py-1 disabled:opacity-40 hover:bg-slate-50"
                  >
                    Previous
                  </button>
                  <button
                    type="button"
                    disabled={offset + PAGE_SIZE >= total}
                    onClick={() => setOffset((o) => o + PAGE_SIZE)}
                    className="rounded border border-slate-200 px-2.5 py-1 disabled:opacity-40 hover:bg-slate-50"
                  >
                    Next
                  </button>
                </div>
              </div>
            </div>
          )}
        </Card>

        {/* Detail Panel */}
        {selectedId && (
          <Card
            title="Recommendation Detail"
            subtitle={selectedId}
            action={
              <button
                type="button"
                aria-label="Close detail"
                onClick={() => setSelectedId(null)}
                className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              >
                <X className="h-4 w-4" />
              </button>
            }
          >
            {detailQuery.isLoading ? (
              <LoadingState message="Loading detail…" />
            ) : detailQuery.isError ? (
              <ErrorState message={(detailQuery.error as Error).message} />
            ) : detailQuery.data ? (
              <div className="space-y-4 text-xs">
                <div className="flex items-center gap-2">
                  <Badge variant={severityToVariant(detailQuery.data.severity)}>
                    {detailQuery.data.severity} ({detailQuery.data.priority_score})
                  </Badge>
                  <Badge variant={statusToVariant(detailQuery.data.status)}>
                    {detailQuery.data.status}
                  </Badge>
                </div>

                <div>
                  <div className="font-semibold text-slate-900">Recommended Action</div>
                  <p className="mt-1 rounded-md bg-slate-50 p-2.5 text-slate-800 border border-slate-200">
                    {detailQuery.data.recommended_action}
                  </p>
                </div>

                <div>
                  <div className="font-semibold text-slate-900">Reason</div>
                  <p className="mt-1 text-slate-600">{detailQuery.data.recommendation_reason}</p>
                </div>

                <dl className="grid grid-cols-2 gap-2 rounded-md border border-slate-200 p-3">
                  <div>
                    <dt className="text-slate-500">Material</dt>
                    <dd className="font-mono font-medium">{detailQuery.data.material_code ?? "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">PO / Line</dt>
                    <dd className="font-mono font-medium">{detailQuery.data.po_line_id ?? detailQuery.data.po_id ?? "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">Expected Delivery</dt>
                    <dd className="font-mono">{detailQuery.data.expected_delivery_date ?? "—"}</dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">Value at Risk</dt>
                    <dd className="font-medium">{formatINR(detailQuery.data.value_at_risk)}</dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">Ordered / Received / Open</dt>
                    <dd className="tabular-nums">
                      {formatNumber(detailQuery.data.ordered_qty)} / {formatNumber(detailQuery.data.received_qty)} / {formatNumber(detailQuery.data.pending_qty)}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">Required / Avail / Short</dt>
                    <dd className="tabular-nums">
                      {formatNumber(detailQuery.data.required_qty)} / {formatNumber(detailQuery.data.available_qty)} / {formatNumber(detailQuery.data.shortage_qty)}
                    </dd>
                  </div>
                </dl>

                {/* Status Update */}
                <div className="space-y-2 border-t border-slate-100 pt-3">
                  <div className="font-semibold text-slate-900">Update Status</div>
                  <input
                    type="text"
                    placeholder="Optional note…"
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                    className="w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs"
                  />
                  <div className="grid grid-cols-2 gap-2">
                    {STATUS_OPTIONS.map((st) => (
                      <button
                        key={st}
                        type="button"
                        disabled={statusMutation.isPending || detailQuery.data.status === st}
                        onClick={() =>
                          statusMutation.mutate({
                            chaseId: detailQuery.data!.chase_id,
                            nextStatus: st,
                          })
                        }
                        className={`rounded-md border px-2.5 py-1.5 text-xs font-medium transition-colors ${
                          detailQuery.data?.status === st
                            ? "border-slate-900 bg-slate-900 text-white"
                            : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                        } disabled:opacity-60`}
                      >
                        {st}
                      </button>
                    ))}
                  </div>
                </div>

                {/* Affected Orders */}
                <div className="border-t border-slate-100 pt-3">
                  <div className="font-semibold text-slate-900">
                    Affected Plan Lines ({detailQuery.data.affected_orders.length})
                  </div>
                  <div className="mt-2 max-h-48 space-y-1.5 overflow-y-auto">
                    {detailQuery.data.affected_orders.map((o) => (
                      <div
                        key={o.plan_line_id}
                        className="flex items-center justify-between rounded border border-slate-200 px-2.5 py-1.5"
                      >
                        <div>
                          <div className="font-mono font-medium text-slate-900">
                            {o.so_id} · {o.fg_code}
                          </div>
                          <div className="text-[11px] text-slate-500">
                            {o.build_date} · {o.customer_name}
                          </div>
                        </div>
                        <div className="text-right tabular-nums">
                          <div className="font-medium text-rose-700">
                            -{formatNumber(o.unbuildable_qty)} FG
                          </div>
                          <div className="text-[11px] text-slate-500">
                            {formatINR(o.value_at_risk)}
                          </div>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            ) : null}
          </Card>
        )}
      </div>
    </div>
  );
}

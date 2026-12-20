import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { AlertTriangle, ExternalLink, Search, X } from "lucide-react";
import {
  fetchInboxDetail,
  fetchInboxList,
  fetchInboxOwners,
  fetchInboxSummary,
  updateInboxWorkflowApi,
  type InboxWorkflowStatus,
} from "../api/inbox";
import { useDateFilters } from "../context/DateFilterContext";
import { Badge, severityToVariant, statusToVariant } from "../components/ui/Badge";
import { Card, KpiCard } from "../components/ui/Card";
import { EmptyState, ErrorState, LoadingState } from "../components/ui/StateFeedback";
import { formatBlockerLabel, formatINR, formatNumber } from "../utils/format";

const PAGE_SIZE = 25;
const WORKFLOW_STATUSES: InboxWorkflowStatus[] = [
  "Open",
  "In Progress",
  "Waiting on Supplier",
  "Waiting on Internal Team",
  "Resolved",
  "Dismissed",
];

function workflowBadgeVariant(st: string) {
  if (st === "Waiting on Supplier" || st === "Waiting on Internal Team") return "warning";
  return statusToVariant(st);
}

export function ValueChainInboxPage() {
  const { asOf } = useDateFilters();
  const queryClient = useQueryClient();

  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [severity, setSeverity] = useState("");
  const [owner, setOwner] = useState("");
  const [stage, setStage] = useState("");
  const [sortBy, setSortBy] = useState("severity");
  const [offset, setOffset] = useState(0);

  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [editOwner, setEditOwner] = useState("");
  const [editNotes, setEditNotes] = useState("");
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const summaryQuery = useQuery({
    queryKey: ["inbox", "summary"],
    queryFn: fetchInboxSummary,
  });

  const ownersQuery = useQuery({
    queryKey: ["inbox", "owners"],
    queryFn: fetchInboxOwners,
  });

  const listFilters = {
    as_of: asOf,
    search: search.trim() || undefined,
    status: status || undefined,
    severity: severity || undefined,
    owner: owner || undefined,
    stage: stage || undefined,
    sort_by: sortBy,
    sort_desc: true,
    limit: PAGE_SIZE,
    offset,
  };

  const listQuery = useQuery({
    queryKey: ["inbox", "list", listFilters],
    queryFn: () => fetchInboxList(listFilters),
  });

  const detailQuery = useQuery({
    queryKey: ["inbox", "detail", selectedId, asOf],
    queryFn: () => fetchInboxDetail(selectedId!, asOf),
    enabled: selectedId !== null,
  });

  const workflowMutation = useMutation({
    mutationFn: ({
      inboxId,
      nextStatus,
    }: {
      inboxId: number;
      nextStatus?: InboxWorkflowStatus;
    }) =>
      updateInboxWorkflowApi(inboxId, {
        status: nextStatus,
        assigned_owner: editOwner || undefined,
        internal_notes: editNotes.trim() || undefined,
      }),
    onSuccess: (wf) => {
      setFeedback({ type: "ok", text: `Workflow updated: ${wf.status} (${wf.assigned_owner ?? "Unassigned"}).` });
      queryClient.invalidateQueries({ queryKey: ["inbox"] });
    },
    onError: (err: Error) => {
      setFeedback({ type: "err", text: err.message });
    },
  });

  const summary = summaryQuery.data;
  const pageData = listQuery.data;
  const total = pageData?.total ?? 0;

  const waitingCount =
    (summary?.by_workflow_status["Waiting on Supplier"] ?? 0) +
    (summary?.by_workflow_status["Waiting on Internal Team"] ?? 0);

  const applyQuickView = (preset: "all" | "open" | "high" | "sup" | "int" | "res") => {
    setOffset(0);
    setSearch("");
    setOwner("");
    setStage("");
    if (preset === "all") {
      setStatus("");
      setSeverity("");
    } else if (preset === "open") {
      setStatus("Open");
      setSeverity("");
    } else if (preset === "high") {
      setStatus("");
      setSeverity("Critical");
    } else if (preset === "sup") {
      setStatus("Waiting on Supplier");
      setSeverity("");
    } else if (preset === "int") {
      setStatus("Waiting on Internal Team");
      setSeverity("");
    } else if (preset === "res") {
      setStatus("Resolved");
      setSeverity("");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Value Chain Inbox</h1>
        <p className="text-xs text-slate-500">
          Operational workspace over imported supply-chain exceptions (source records remain immutable; workflow state is tracked separately)
        </p>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
        <KpiCard
          label="Total Source Issues"
          value={formatNumber(summary?.total_records ?? 0)}
          subtext={`Deduplicated Risk: ${formatINR(summary?.total_known_value_at_risk)}`}
        />
        <KpiCard
          label="Open"
          value={formatNumber(summary?.by_workflow_status["Open"] ?? 0)}
          accent="warning"
        />
        <KpiCard
          label="In Progress"
          value={formatNumber(summary?.by_workflow_status["In Progress"] ?? 0)}
        />
        <KpiCard
          label="Waiting"
          value={formatNumber(waitingCount)}
          subtext="Supplier + Internal"
        />
        <KpiCard
          label="Resolved"
          value={formatNumber(summary?.by_workflow_status["Resolved"] ?? 0)}
          accent="success"
        />
        <KpiCard
          label="High Priority (Critical)"
          value={formatNumber(summary?.high_priority_count ?? 0)}
          subtext={`${formatNumber(summary?.missing_value_at_risk_count ?? 0)} missing risk`}
          accent="danger"
        />
      </div>

      {/* Quick Operational Views */}
      <div className="flex flex-wrap gap-2">
        {[
          { key: "all", label: "All Issues" },
          { key: "open", label: "Open Issues" },
          { key: "high", label: "High Priority" },
          { key: "sup", label: "Waiting on Supplier" },
          { key: "int", label: "Waiting on Internal Team" },
          { key: "res", label: "Resolved" },
        ].map((v) => (
          <button
            key={v.key}
            type="button"
            onClick={() => applyQuickView(v.key as "all" | "open" | "high" | "sup" | "int" | "res")}
            className="rounded-md border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            {v.label}
          </button>
        ))}
      </div>

      {/* Filters */}
      <Card>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
          <div className="lg:col-span-2">
            <label className="block text-[11px] font-medium text-slate-500">Search</label>
            <div className="relative mt-1">
              <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
              <input
                type="text"
                placeholder="SO, FG, RM, vendor, PO, root cause…"
                value={search}
                onChange={(e) => { setSearch(e.target.value); setOffset(0); }}
                className="w-full rounded-md border border-slate-300 pl-8 pr-2.5 py-1.5 text-xs"
              />
            </div>
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-500">Workflow Status</label>
            <select
              value={status}
              onChange={(e) => { setStatus(e.target.value); setOffset(0); }}
              className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs"
            >
              <option value="">All</option>
              {WORKFLOW_STATUSES.map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </div>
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
            <label className="block text-[11px] font-medium text-slate-500">Assigned Owner</label>
            <select
              value={owner}
              onChange={(e) => { setOwner(e.target.value); setOffset(0); }}
              className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs"
            >
              <option value="">All</option>
              {(ownersQuery.data ?? []).map((o) => (
                <option key={o.person_id} value={o.name}>{o.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-500">Stage / Category</label>
            <select
              value={stage}
              onChange={(e) => { setStage(e.target.value); setOffset(0); }}
              className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2 py-1.5 text-xs"
            >
              <option value="">All</option>
              {Object.keys(summary?.by_stage ?? {}).sort().map((st) => (
                <option key={st} value={st}>{st}</option>
              ))}
            </select>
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
          <button type="button" onClick={() => setFeedback(null)} className="underline">
            Dismiss
          </button>
        </div>
      )}

      <div className={`grid grid-cols-1 gap-6 ${selectedId !== null ? "xl:grid-cols-3" : ""}`}>
        <Card
          title={`Inbox Issues (${formatNumber(total)})`}
          action={
            <select
              aria-label="Sort by"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value)}
              className="rounded-md border border-slate-300 bg-white px-2 py-1 text-xs"
            >
              <option value="severity">Sort: Severity</option>
              <option value="value_at_risk">Sort: Value at Risk</option>
              <option value="days_in_stage">Sort: Days in Stage</option>
              <option value="build_date">Sort: Build Date</option>
            </select>
          }
          className={selectedId !== null ? "xl:col-span-2" : ""}
        >
          {listQuery.isLoading ? (
            <LoadingState message="Loading Value Chain Inbox…" />
          ) : listQuery.isError ? (
            <ErrorState message={(listQuery.error as Error).message} onRetry={() => listQuery.refetch()} />
          ) : !pageData?.items.length ? (
            <EmptyState title="No inbox issues match your filters" />
          ) : (
            <div className="space-y-4">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 text-slate-500">
                    <tr>
                      <th className="py-2 pr-3 font-medium">ID</th>
                      <th className="py-2 pr-3 font-medium">Stage &amp; Root Cause</th>
                      <th className="py-2 pr-3 font-medium">Order / FG</th>
                      <th className="py-2 pr-3 font-medium">Material</th>
                      <th className="py-2 pr-3 font-medium">Supplier / PO</th>
                      <th className="py-2 pr-3 text-right font-medium">Value at Risk</th>
                      <th className="py-2 pr-3 font-medium">Severity</th>
                      <th className="py-2 pr-3 font-medium">Workflow</th>
                      <th className="py-2 font-medium">Owner</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {pageData.items.map((item) => (
                      <tr
                        key={item.inbox_id}
                        onClick={() => {
                          setSelectedId(item.inbox_id);
                          setEditOwner(item.workflow.assigned_owner ?? item.source_owner);
                          setEditNotes(item.workflow.internal_notes ?? "");
                        }}
                        className={`cursor-pointer hover:bg-slate-50 ${
                          selectedId === item.inbox_id ? "bg-amber-50/60" : ""
                        }`}
                      >
                        <td className="py-2.5 pr-3 font-mono text-slate-600">#{item.inbox_id}</td>
                        <td className="py-2.5 pr-3">
                          <div className="font-medium text-slate-900">{item.stage}</div>
                          <div className="text-[11px] text-slate-500">{item.root_cause} ({item.days_in_stage}d)</div>
                        </td>
                        <td className="py-2.5 pr-3 font-mono">
                          <div className="font-semibold text-slate-900">{item.so_id}</div>
                          <div className="text-[11px] text-slate-500">{item.fg_code}</div>
                        </td>
                        <td className="py-2.5 pr-3 font-mono text-slate-800">{item.rm_code}</td>
                        <td className="py-2.5 pr-3 text-slate-700">
                          <div>{item.vendor ?? "Unavailable"}</div>
                          <div className="font-mono text-[11px] text-slate-500">{item.po_id ?? "No PO"}</div>
                        </td>
                        <td className="py-2.5 pr-3 text-right tabular-nums">
                          {item.value_at_risk !== null ? formatINR(item.value_at_risk) : (
                            <span className="text-slate-400">Unavailable</span>
                          )}
                        </td>
                        <td className="py-2.5 pr-3">
                          <Badge variant={severityToVariant(item.severity)}>{item.severity}</Badge>
                        </td>
                        <td className="py-2.5 pr-3">
                          <Badge variant={workflowBadgeVariant(item.workflow.status)}>
                            {item.workflow.status}
                          </Badge>
                        </td>
                        <td className="py-2.5 text-slate-700">
                          {item.workflow.assigned_owner ?? item.source_owner}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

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
        {selectedId !== null && (
          <Card
            title={`Inbox Issue #${selectedId}`}
            subtitle="Source record + independent workflow state"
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
              <LoadingState message="Loading issue detail…" />
            ) : detailQuery.isError ? (
              <ErrorState message={(detailQuery.error as Error).message} />
            ) : detailQuery.data ? (
              <div className="space-y-4 text-xs">
                <div className="flex flex-wrap gap-2">
                  <Badge variant={severityToVariant(detailQuery.data.severity)}>
                    {detailQuery.data.severity}
                  </Badge>
                  <Badge variant={workflowBadgeVariant(detailQuery.data.workflow.status)}>
                    {detailQuery.data.workflow.status}
                  </Badge>
                </div>

                {detailQuery.data.data_quality_warnings.length > 0 && (
                  <div className="space-y-1 rounded border border-amber-200 bg-amber-50 p-2.5 text-amber-900">
                    {detailQuery.data.data_quality_warnings.map((w, i) => (
                      <div key={i} className="flex items-start gap-1.5">
                        <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
                        <span>{w}</span>
                      </div>
                    ))}
                  </div>
                )}

                <dl className="grid grid-cols-2 gap-2 rounded border border-slate-200 p-3">
                  <div>
                    <dt className="text-slate-500">Customer / SO</dt>
                    <dd className="font-medium">{detailQuery.data.customer} ({detailQuery.data.so_id})</dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">Build Date / Qty</dt>
                    <dd className="font-mono">{detailQuery.data.build_date} · {detailQuery.data.planned_qty} FG</dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">Raw Material</dt>
                    <dd className="font-mono">{detailQuery.data.rm_code} ({detailQuery.data.qty_usable}/{detailQuery.data.qty_needed})</dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">Value at Risk</dt>
                    <dd className="font-medium">
                      {detailQuery.data.value_at_risk !== null
                        ? formatINR(detailQuery.data.value_at_risk)
                        : "Unavailable"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">PO / Vendor</dt>
                    <dd>
                      {detailQuery.data.po_context
                        ? `${detailQuery.data.po_context.po_id} · ${detailQuery.data.po_context.vendor_name} (${detailQuery.data.po_context.status})`
                        : detailQuery.data.vendor ?? "Unavailable"}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-slate-500">Root Cause</dt>
                    <dd>{detailQuery.data.root_cause}</dd>
                  </div>
                </dl>

                {/* Related Chase Recommendations */}
                <div className="border-t border-slate-100 pt-3">
                  <div className="font-semibold text-slate-900">
                    Related Chase Recommendations ({detailQuery.data.related_chases.length})
                  </div>
                  {detailQuery.data.related_chases.length === 0 ? (
                    <p className="mt-1 text-slate-500">No matching chase recommendation.</p>
                  ) : (
                    <div className="mt-2 space-y-2">
                      {detailQuery.data.related_chases.map((c) => (
                        <div key={c.chase_id} className="rounded border border-slate-200 p-2.5">
                          <div className="flex items-center justify-between">
                            <span className="font-mono font-semibold text-slate-900">{c.chase_id}</span>
                            <Badge variant={severityToVariant(c.severity)}>
                              {c.severity} ({c.priority_score})
                            </Badge>
                          </div>
                          <div className="mt-1 text-slate-700">
                            {formatBlockerLabel(c.blocker_type)} · Status: <strong>{c.status}</strong>
                          </div>
                          <p className="mt-0.5 text-[11px] text-slate-500">{c.recommended_action}</p>
                          <Link
                            to="/chase"
                            className="mt-1.5 inline-flex items-center gap-1 text-[11px] font-medium text-amber-700 hover:underline"
                          >
                            View in Chase List <ExternalLink className="h-3 w-3" />
                          </Link>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Workflow Update */}
                <div className="space-y-2 border-t border-slate-100 pt-3">
                  <div className="font-semibold text-slate-900">Update Workflow</div>
                  <div>
                    <label className="block text-[11px] text-slate-500">Assigned Owner</label>
                    <select
                      value={editOwner}
                      onChange={(e) => setEditOwner(e.target.value)}
                      className="mt-1 w-full rounded border border-slate-300 bg-white px-2 py-1.5 text-xs"
                    >
                      {(ownersQuery.data ?? []).map((o) => (
                        <option key={o.person_id} value={o.name}>{o.name} ({o.role})</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] text-slate-500">Internal Notes</label>
                    <textarea
                      rows={2}
                      value={editNotes}
                      onChange={(e) => setEditNotes(e.target.value)}
                      placeholder="Add internal operational notes…"
                      className="mt-1 w-full rounded border border-slate-300 px-2 py-1.5 text-xs"
                    />
                  </div>
                  <div className="grid grid-cols-2 gap-1.5">
                    {WORKFLOW_STATUSES.map((st) => (
                      <button
                        key={st}
                        type="button"
                        disabled={workflowMutation.isPending}
                        onClick={() =>
                          workflowMutation.mutate({
                            inboxId: detailQuery.data!.inbox_id,
                            nextStatus: st,
                          })
                        }
                        className={`rounded border px-2 py-1.5 text-[11px] font-medium ${
                          detailQuery.data?.workflow.status === st
                            ? "border-slate-900 bg-slate-900 text-white"
                            : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                        }`}
                      >
                        {st}
                      </button>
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

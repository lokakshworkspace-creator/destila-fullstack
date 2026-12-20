import { Fragment, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronRight } from "lucide-react";
import { fetchOrders } from "../api/readiness";
import { useDateFilters } from "../context/DateFilterContext";
import { Badge, prsToVariant } from "../components/ui/Badge";
import { Card } from "../components/ui/Card";
import { EmptyState, ErrorState, LoadingState } from "../components/ui/StateFeedback";
import { formatINR, formatNumber, formatPercent } from "../utils/format";

export function OrdersPage() {
  const { asOf, startDate, setStartDate, endDate, setEndDate, resetDateRange } = useDateFilters();
  const [orderId, setOrderId] = useState("");
  const [productCode, setProductCode] = useState("");
  const [expandedSo, setExpandedSo] = useState<string | null>(null);

  const filters = {
    as_of: asOf,
    start_date: startDate || undefined,
    end_date: endDate || undefined,
    order_id: orderId.trim() || undefined,
    product_code: productCode.trim() || undefined,
  };

  const query = useQuery({
    queryKey: ["readiness", "orders", filters],
    queryFn: () => fetchOrders(filters),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-slate-900">Sales Order Readiness</h1>
        <p className="text-xs text-slate-500">
          Order-level buildability, material shortages, and financial exposure as of{" "}
          <span className="font-mono font-medium">{asOf}</span>
        </p>
      </div>

      {/* Filters */}
      <Card>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label className="block text-[11px] font-medium text-slate-500">Sales Order ID</label>
            <input
              type="text"
              placeholder="e.g. SO-172"
              value={orderId}
              onChange={(e) => setOrderId(e.target.value)}
              className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs"
            />
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-500">Product Code (FG)</label>
            <input
              type="text"
              placeholder="e.g. CH-60-BB"
              value={productCode}
              onChange={(e) => setProductCode(e.target.value)}
              className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs"
            />
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-500">Build From</label>
            <input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs"
            />
          </div>
          <div>
            <label className="block text-[11px] font-medium text-slate-500">Build To</label>
            <input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs"
            />
          </div>
          <div className="flex items-end">
            <button
              type="button"
              onClick={() => {
                setOrderId("");
                setProductCode("");
                resetDateRange();
              }}
              className="w-full rounded-md border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              Reset Filters
            </button>
          </div>
        </div>
      </Card>

      {query.isLoading ? (
        <LoadingState message="Loading sales orders…" />
      ) : query.isError ? (
        <ErrorState message={(query.error as Error).message} onRetry={() => query.refetch()} />
      ) : !query.data?.length ? (
        <EmptyState title="No matching sales orders" />
      ) : (
        <Card title={`Orders (${query.data.length})`} subtitle="Click any order row to expand material shortages and blockers">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 text-slate-500">
                <tr>
                  <th className="py-2 pr-2 font-medium w-6" />
                  <th className="py-2 pr-4 font-medium">SO ID</th>
                  <th className="py-2 pr-4 font-medium">Customer</th>
                  <th className="py-2 pr-4 font-medium">Finished Goods</th>
                  <th className="py-2 pr-4 font-medium">Due Date</th>
                  <th className="py-2 pr-4 text-right font-medium">Planned</th>
                  <th className="py-2 pr-4 text-right font-medium">Completed</th>
                  <th className="py-2 pr-4 text-right font-medium">Remaining</th>
                  <th className="py-2 pr-4 text-right font-medium">Buildable</th>
                  <th className="py-2 pr-4 font-medium">PRS</th>
                  <th className="py-2 text-right font-medium">Value at Risk</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {query.data.map((o) => {
                  const isExpanded = expandedSo === o.so_id;
                  return (
                    <Fragment key={o.so_id}>
                      <tr
                        onClick={() => setExpandedSo(isExpanded ? null : o.so_id)}
                        className="cursor-pointer hover:bg-slate-50"
                      >
                        <td className="py-2.5 pr-2 text-slate-400">
                          {isExpanded ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
                        </td>
                        <td className="py-2.5 pr-4 font-mono font-semibold text-slate-900">{o.so_id}</td>
                        <td className="py-2.5 pr-4 text-slate-700">{o.customer_name}</td>
                        <td className="py-2.5 pr-4 font-mono text-slate-600">{o.fg_codes.join(", ") || "—"}</td>
                        <td className="py-2.5 pr-4 font-mono text-slate-600">{o.due_date}</td>
                        <td className="py-2.5 pr-4 text-right tabular-nums">{formatNumber(o.planned_qty)}</td>
                        <td className="py-2.5 pr-4 text-right tabular-nums">{formatNumber(o.completed_qty)}</td>
                        <td className="py-2.5 pr-4 text-right tabular-nums">{formatNumber(o.remaining_qty)}</td>
                        <td className="py-2.5 pr-4 text-right tabular-nums font-medium">{formatNumber(o.buildable_qty)}</td>
                        <td className="py-2.5 pr-4">
                          <Badge variant={prsToVariant(o.prs)}>{formatPercent(o.prs)}</Badge>
                        </td>
                        <td className="py-2.5 text-right tabular-nums text-slate-700">{formatINR(o.value_at_risk)}</td>
                      </tr>
                      {isExpanded && (
                        <tr className="bg-slate-50/80">
                          <td colSpan={11} className="px-6 py-4">
                            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                              <div>
                                <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                                  Shortage Raw Materials ({o.shortage_rms.length})
                                </div>
                                {o.shortage_rms.length ? (
                                  <div className="mt-1.5 flex flex-wrap gap-1.5">
                                    {o.shortage_rms.map((rm) => (
                                      <Badge key={rm} variant="danger">{rm}</Badge>
                                    ))}
                                  </div>
                                ) : (
                                  <p className="mt-1 text-xs text-slate-500">No material shortages.</p>
                                )}
                              </div>
                              <div>
                                <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                                  Blocker Explanations ({o.blocker_descriptions.length})
                                </div>
                                {o.blocker_descriptions.length ? (
                                  <ul className="mt-1.5 list-disc space-y-1 pl-4 text-xs text-slate-700">
                                    {o.blocker_descriptions.slice(0, 6).map((desc, idx) => (
                                      <li key={idx}>{desc}</li>
                                    ))}
                                    {o.blocker_descriptions.length > 6 && (
                                      <li className="text-slate-500">
                                        …and {o.blocker_descriptions.length - 6} more blockers.
                                      </li>
                                    )}
                                  </ul>
                                ) : (
                                  <p className="mt-1 text-xs text-emerald-700">Order is fully covered.</p>
                                )}
                              </div>
                            </div>
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  );
                })}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  );
}

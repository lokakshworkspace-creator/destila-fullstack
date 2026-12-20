import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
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
import { AlertTriangle, FlaskConical, Play, Plus, RotateCcw, Trash2 } from "lucide-react";
import {
  fetchScenarioTypes,
  fetchSimulatorMaterials,
  fetchSimulatorPoLines,
  runSimulator,
  type ScenarioActionType,
  type ScenarioChangeInput,
  type ScenarioRunResponse,
} from "../api/simulator";
import { useDateFilters } from "../context/DateFilterContext";
import { Badge } from "../components/ui/Badge";
import { Card, KpiCard } from "../components/ui/Card";
import { EmptyState, ErrorState } from "../components/ui/StateFeedback";
import { formatINR, formatNumber, formatPercent } from "../utils/format";

export function WhatIfSimulatorPage() {
  const { asOf } = useDateFilters();

  const [scenarioName, setScenarioName] = useState("Expedite & Supply Scenario");
  const [actionType, setActionType] = useState<ScenarioActionType>("add_hypothetical_supply");
  const [poLineId, setPoLineId] = useState("");
  const [materialCode, setMaterialCode] = useState("");
  const [soId, setSoId] = useState("");
  const [quantity, setQuantity] = useState("100");
  const [newDate, setNewDate] = useState(asOf);
  const [assumeQcPassed, setAssumeQcPassed] = useState(true);

  const [changes, setChanges] = useState<ScenarioChangeInput[]>([]);
  const [formError, setFormError] = useState<string | null>(null);
  const [result, setResult] = useState<ScenarioRunResponse | null>(null);

  const typesQuery = useQuery({
    queryKey: ["simulator", "types"],
    queryFn: fetchScenarioTypes,
  });

  const materialsQuery = useQuery({
    queryKey: ["simulator", "materials"],
    queryFn: fetchSimulatorMaterials,
  });

  const poLinesQuery = useQuery({
    queryKey: ["simulator", "po-lines"],
    queryFn: () => fetchSimulatorPoLines(),
  });

  const simMutation = useMutation({
    mutationFn: runSimulator,
    onSuccess: (data) => {
      setResult(data);
      setFormError(null);
    },
    onError: (err: Error) => {
      setFormError(err.message);
    },
  });

  const needsPo =
    actionType === "expedite_po" ||
    actionType === "delay_po" ||
    actionType === "increase_po_qty";
  const needsMaterial =
    actionType === "add_hypothetical_supply" || actionType === "adjust_inventory";
  const needsDate =
    actionType === "expedite_po" ||
    actionType === "delay_po" ||
    actionType === "add_hypothetical_supply";
  const needsQty =
    actionType === "increase_po_qty" ||
    actionType === "add_hypothetical_supply" ||
    actionType === "adjust_inventory";

  const handleAddChange = () => {
    setFormError(null);
    if (needsPo && !poLineId) {
      setFormError("Please select a PO line.");
      return;
    }
    if (needsMaterial && !materialCode) {
      setFormError("Please select a raw material.");
      return;
    }
    const parsedQty = Number(quantity);
    if (needsQty) {
      if (!Number.isInteger(parsedQty) || parsedQty === 0) {
        setFormError("Quantity must be a non-zero integer.");
        return;
      }
      if (actionType !== "adjust_inventory" && parsedQty < 0) {
        setFormError("Quantity must be positive for this action.");
        return;
      }
    }
    if (needsDate && !newDate) {
      setFormError("Please provide a valid date.");
      return;
    }

    const item: ScenarioChangeInput = {
      action_type: actionType,
      po_line_id: needsPo ? poLineId : undefined,
      material_code: needsMaterial ? materialCode : undefined,
      so_id: actionType === "add_hypothetical_supply" && soId.trim() ? soId.trim() : undefined,
      quantity: needsQty ? parsedQty : undefined,
      new_date: needsDate ? newDate : undefined,
      assume_qc_passed:
        actionType === "expedite_po" ||
        actionType === "increase_po_qty" ||
        actionType === "add_hypothetical_supply"
          ? assumeQcPassed
          : true,
    };

    setChanges((prev) => [...prev, item]);
  };

  const handleRun = () => {
    setFormError(null);
    if (!scenarioName.trim()) {
      setFormError("Please enter a scenario name.");
      return;
    }
    if (changes.length === 0) {
      setFormError("Add at least one hypothetical change before running the simulation.");
      return;
    }
    simMutation.mutate({
      as_of: asOf,
      scenario_name: scenarioName.trim(),
      changes,
    });
  };

  const handleReset = () => {
    setChanges([]);
    setResult(null);
    setFormError(null);
  };

  const activeTypeInfo = (typesQuery.data ?? []).find((t) => t.action_type === actionType);
  const impactedOrders = result ? [...result.improved_orders, ...result.worsened_orders] : [];
  const chartData = result
    ? [
        {
          name: "Total Buildable FG",
          Baseline: result.comparison.baseline.buildable_qty,
          Scenario: result.comparison.scenario.buildable_qty,
        },
        {
          name: "Blocked FG",
          Baseline: result.comparison.baseline.blocked_qty,
          Scenario: result.comparison.scenario.blocked_qty,
        },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
        <div>
          <h1 className="text-xl font-semibold text-slate-900">What-if Simulator</h1>
          <p className="text-xs text-slate-500">
            Evaluate hypothetical supply-chain changes against baseline readiness as of{" "}
            <span className="font-mono font-medium text-slate-700">{asOf}</span>
          </p>
        </div>
        <button
          type="button"
          onClick={handleReset}
          className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
        >
          <RotateCcw className="h-3.5 w-3.5" /> Reset Scenario
        </button>
      </div>

      {/* Mandatory Simulation Notice */}
      <div
        role="note"
        className="flex items-start gap-2.5 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900"
      >
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
        <div>
          <span className="font-semibold">
            Simulation only — these changes do not modify actual purchase orders, inventory,
            receipts or production records.
          </span>{" "}
          Baseline is computed using actual data as of <span className="font-mono">{asOf}</span>.
        </div>
      </div>

      {/* Scenario Builder */}
      <Card
        title="Scenario Builder"
        subtitle="Add one or more hypothetical changes, then run the simulation"
      >
        <div className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label className="block text-[11px] font-medium text-slate-600">
                Scenario Name
              </label>
              <input
                type="text"
                value={scenarioName}
                onChange={(e) => setScenarioName(e.target.value)}
                className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs"
              />
            </div>
            <div>
              <label className="block text-[11px] font-medium text-slate-600">
                Action Type
              </label>
              <select
                value={actionType}
                onChange={(e) => {
                  setActionType(e.target.value as ScenarioActionType);
                  setFormError(null);
                }}
                className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
              >
                {(typesQuery.data ?? [
                  { action_type: "expedite_po", label: "Expedite Incoming PO" },
                  { action_type: "delay_po", label: "Delay Incoming PO" },
                  { action_type: "increase_po_qty", label: "Increase PO Line Quantity" },
                  { action_type: "add_hypothetical_supply", label: "Add Hypothetical Supply" },
                  { action_type: "adjust_inventory", label: "Adjust Material Availability" },
                ]).map((t) => (
                  <option key={t.action_type} value={t.action_type}>
                    {t.label}
                  </option>
                ))}
              </select>
            </div>

            {needsPo && (
              <div className="sm:col-span-2">
                <label className="block text-[11px] font-medium text-slate-600">
                  PO Line
                </label>
                <select
                  value={poLineId}
                  onChange={(e) => setPoLineId(e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                >
                  <option value="">Select PO line…</option>
                  {(poLinesQuery.data ?? []).map((p) => (
                    <option key={p.po_line_id} value={p.po_line_id}>
                      {p.po_line_id} · {p.rm_code} ({p.so_id}) · promised {p.promised_date} · open {p.open_qty}
                    </option>
                  ))}
                </select>
              </div>
            )}

            {needsMaterial && (
              <div>
                <label className="block text-[11px] font-medium text-slate-600">
                  Raw Material
                </label>
                <select
                  value={materialCode}
                  onChange={(e) => setMaterialCode(e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                >
                  <option value="">Select RM…</option>
                  {(materialsQuery.data ?? []).map((m) => (
                    <option key={m.product_code} value={m.product_code}>
                      {m.product_code} — {m.name}
                    </option>
                  ))}
                </select>
              </div>
            )}

            {needsQty && (
              <div>
                <label className="block text-[11px] font-medium text-slate-600">
                  {actionType === "adjust_inventory" ? "Quantity Delta (+/-)" : "Quantity"}
                </label>
                <input
                  type="number"
                  value={quantity}
                  onChange={(e) => setQuantity(e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs"
                />
              </div>
            )}

            {needsDate && (
              <div>
                <label className="block text-[11px] font-medium text-slate-600">
                  {actionType === "add_hypothetical_supply" ? "Availability Date" : "New Delivery Date"}
                </label>
                <input
                  type="date"
                  value={newDate}
                  onChange={(e) => setNewDate(e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs"
                />
              </div>
            )}

            {actionType === "add_hypothetical_supply" && (
              <div>
                <label className="block text-[11px] font-medium text-slate-600">
                  Sales Order (optional)
                </label>
                <input
                  type="text"
                  placeholder="Blank = free stock"
                  value={soId}
                  onChange={(e) => setSoId(e.target.value)}
                  className="mt-1 w-full rounded-md border border-slate-300 px-2.5 py-1.5 text-xs"
                />
              </div>
            )}
          </div>

          {activeTypeInfo && (
            <p className="text-[11px] text-slate-500">{activeTypeInfo.description}</p>
          )}

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <label className="inline-flex items-center gap-2 text-xs text-slate-700">
              <input
                type="checkbox"
                checked={assumeQcPassed}
                onChange={(e) => setAssumeQcPassed(e.target.checked)}
                className="rounded border-slate-300"
              />
              Assume incoming / hypothetical supply passes IQC (scenario assumption)
            </label>

            <div className="flex gap-2">
              <button
                type="button"
                onClick={handleAddChange}
                className="inline-flex items-center gap-1.5 rounded-md border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                <Plus className="h-3.5 w-3.5" /> Add Change
              </button>
              <button
                type="button"
                disabled={simMutation.isPending}
                onClick={handleRun}
                className="inline-flex items-center gap-1.5 rounded-md bg-slate-900 px-4 py-1.5 text-xs font-medium text-white hover:bg-slate-800 disabled:opacity-50"
              >
                <Play className="h-3.5 w-3.5" />
                {simMutation.isPending ? "Simulating…" : "Run Simulation"}
              </button>
            </div>
          </div>

          {formError && <ErrorState title="Validation / Simulation Error" message={formError} />}

          {/* Queued Changes */}
          {changes.length > 0 && (
            <div className="border-t border-slate-100 pt-3">
              <div className="text-xs font-semibold text-slate-700">
                Queued Changes ({changes.length})
              </div>
              <div className="mt-2 space-y-1.5">
                {changes.map((c, idx) => (
                  <div
                    key={idx}
                    className="flex items-center justify-between rounded-md border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge variant="info">{c.action_type}</Badge>
                      {c.po_line_id && <span className="font-mono">{c.po_line_id}</span>}
                      {c.material_code && <span className="font-mono">{c.material_code}</span>}
                      {c.quantity !== undefined && <span>qty: {c.quantity}</span>}
                      {c.new_date && <span className="font-mono">date: {c.new_date}</span>}
                      {c.so_id && <span className="font-mono">SO: {c.so_id}</span>}
                    </div>
                    <button
                      type="button"
                      aria-label={`Remove change ${idx + 1}`}
                      onClick={() => setChanges((prev) => prev.filter((_, i) => i !== idx))}
                      className="rounded p-1 text-slate-400 hover:bg-slate-200 hover:text-rose-700"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </Card>

      {/* Results */}
      {!result ? (
        <EmptyState
          title="No simulation run yet"
          description="Add one or more hypothetical changes above and click Run Simulation to compare against baseline."
        />
      ) : (
        <div className="space-y-6">
          {/* Baseline vs Scenario KPIs */}
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <KpiCard
              label="Scenario PRS (vs Baseline)"
              value={formatPercent(result.comparison.scenario.prs)}
              subtext={`Baseline: ${formatPercent(result.comparison.baseline.prs)} (${result.comparison.prs_delta_points >= 0 ? "+" : ""}${result.comparison.prs_delta_points.toFixed(2)} pts)`}
              accent={
                result.comparison.prs_delta_points > 0
                  ? "success"
                  : result.comparison.prs_delta_points < 0
                  ? "danger"
                  : "default"
              }
            />
            <KpiCard
              label="Buildable Qty Change"
              value={`${result.comparison.buildable_qty_delta >= 0 ? "+" : ""}${formatNumber(result.comparison.buildable_qty_delta)}`}
              subtext={`Baseline: ${formatNumber(result.comparison.baseline.buildable_qty)} → Scenario: ${formatNumber(result.comparison.scenario.buildable_qty)} (Completed: ${formatNumber(result.comparison.baseline.completed_qty)})`}
              accent={
                result.comparison.buildable_qty_delta > 0
                  ? "success"
                  : result.comparison.buildable_qty_delta < 0
                  ? "danger"
                  : "default"
              }
            />
            <KpiCard
              label="Blocked Qty Change"
              value={`${result.comparison.blocked_qty_delta >= 0 ? "+" : ""}${formatNumber(result.comparison.blocked_qty_delta)}`}
              subtext={`Baseline: ${formatNumber(result.comparison.baseline.blocked_qty)} → Scenario: ${formatNumber(result.comparison.scenario.blocked_qty)}`}
            />
            <KpiCard
              label="Value at Risk Reduction"
              value={formatINR(result.comparison.value_at_risk_reduction)}
              subtext={`Baseline Risk: ${formatINR(result.comparison.baseline.value_at_risk)}`}
              accent={Number(result.comparison.value_at_risk_reduction) > 0 ? "success" : "default"}
            />
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card title="Baseline vs. Scenario Comparison" subtitle={`Scenario: ${result.scenario_name}`}>
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData} margin={{ top: 8, right: 16, left: 8, bottom: 4 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="name" tick={{ fontSize: 12, fill: "#475569" }} />
                    <YAxis tick={{ fontSize: 12, fill: "#475569" }} />
                    <Tooltip contentStyle={{ fontSize: 12, borderRadius: 6 }} />
                    <Legend wrapperStyle={{ fontSize: 12 }} />
                    <Bar dataKey="Baseline" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="Scenario" fill="#0f172a" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card title="Scenario Explanations & Assumptions" subtitle="Deterministic trace of applied changes">
              <div className="space-y-3 text-xs">
                {result.change_explanations.map((ex) => (
                  <div key={ex.change_index} className="rounded-md border border-slate-200 p-3">
                    <div className="flex items-center justify-between gap-2">
                      <Badge variant={ex.applied_to_as_of_pool ? "success" : "warning"}>
                        {ex.action_type}
                      </Badge>
                      <span className="font-mono text-[11px] text-slate-500">
                        {ex.applied_to_as_of_pool ? "Applied to as-of pool" : "Not applied to as-of pool"}
                      </span>
                    </div>
                    <p className="mt-1.5 font-medium text-slate-900">{ex.summary}</p>
                    <p className="mt-0.5 text-[11px] text-slate-500">{ex.qc_assumption}</p>
                  </div>
                ))}
              </div>
            </Card>
          </div>

          {/* Impacted Orders */}
          <Card
            title={`Impacted Orders (${impactedOrders.length} changed, ${result.unchanged_orders_count} unchanged)`}
            subtitle="Orders whose buildable quantity improved or worsened under this scenario"
          >
            {impactedOrders.length === 0 ? (
              <EmptyState
                title="No orders changed"
                description="All eligible sales orders had unchanged buildable quantities under this scenario."
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 text-slate-500">
                    <tr>
                      <th className="py-2 pr-4 font-medium">Impact</th>
                      <th className="py-2 pr-4 font-medium">SO ID</th>
                      <th className="py-2 pr-4 font-medium">Customer</th>
                      <th className="py-2 pr-4 font-medium">Finished Goods</th>
                      <th className="py-2 pr-4 text-right font-medium">Planned</th>
                      <th className="py-2 pr-4 text-right font-medium">Baseline Buildable</th>
                      <th className="py-2 pr-4 text-right font-medium">Scenario Buildable</th>
                      <th className="py-2 pr-4 text-right font-medium">Delta</th>
                      <th className="py-2 text-right font-medium">Risk Delta</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {impactedOrders.map((o) => (
                      <tr key={o.so_id} className="hover:bg-slate-50">
                        <td className="py-2.5 pr-4">
                          <Badge variant={o.impact_category === "improved" ? "success" : "danger"}>
                            {o.impact_category}
                          </Badge>
                        </td>
                        <td className="py-2.5 pr-4 font-mono font-semibold text-slate-900">{o.so_id}</td>
                        <td className="py-2.5 pr-4 text-slate-700">{o.customer_name}</td>
                        <td className="py-2.5 pr-4 font-mono text-slate-600">{o.fg_codes.join(", ")}</td>
                        <td className="py-2.5 pr-4 text-right tabular-nums">{formatNumber(o.planned_qty)}</td>
                        <td className="py-2.5 pr-4 text-right tabular-nums">{formatNumber(o.baseline_buildable_qty)}</td>
                        <td className="py-2.5 pr-4 text-right tabular-nums font-medium">{formatNumber(o.scenario_buildable_qty)}</td>
                        <td
                          className={`py-2.5 pr-4 text-right tabular-nums font-semibold ${
                            o.buildable_qty_delta > 0 ? "text-emerald-700" : "text-rose-700"
                          }`}
                        >
                          {o.buildable_qty_delta > 0 ? "+" : ""}
                          {formatNumber(o.buildable_qty_delta)}
                        </td>
                        <td className="py-2.5 text-right tabular-nums">{formatINR(o.value_at_risk_delta)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          {/* Material Impacts */}
          {result.material_impacts.length > 0 && (
            <Card title="Material Pool Impacts" subtitle="Raw materials with changed availability or shortage">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-200 text-slate-500">
                    <tr>
                      <th className="py-2 pr-4 font-medium">RM Code</th>
                      <th className="py-2 pr-4 font-medium">Description</th>
                      <th className="py-2 pr-4 text-right font-medium">Baseline Avail</th>
                      <th className="py-2 pr-4 text-right font-medium">Scenario Avail</th>
                      <th className="py-2 pr-4 text-right font-medium">Baseline Shortage</th>
                      <th className="py-2 text-right font-medium">Scenario Shortage</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {result.material_impacts.map((m) => (
                      <tr key={m.rm_code}>
                        <td className="py-2 pr-4 font-mono font-medium text-slate-900">{m.rm_code}</td>
                        <td className="py-2 pr-4 text-slate-700">{m.rm_name}</td>
                        <td className="py-2 pr-4 text-right tabular-nums">{formatNumber(m.baseline_available_qty)}</td>
                        <td className="py-2 pr-4 text-right tabular-nums font-medium">{formatNumber(m.scenario_available_qty)}</td>
                        <td className="py-2 pr-4 text-right tabular-nums">{formatNumber(m.baseline_shortage_qty)}</td>
                        <td className="py-2 text-right tabular-nums">{formatNumber(m.scenario_shortage_qty)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </div>
      )}
    </div>
  );
}

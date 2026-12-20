import { apiFetch, buildQueryString } from "./client";

export type ScenarioActionType =
  | "expedite_po"
  | "delay_po"
  | "increase_po_qty"
  | "add_hypothetical_supply"
  | "adjust_inventory";

export interface ScenarioChangeInput {
  action_type: ScenarioActionType;
  po_line_id?: string;
  material_code?: string;
  so_id?: string;
  quantity?: number;
  new_date?: string;
  vendor_id?: string;
  assume_qc_passed?: boolean;
}

export interface ScenarioRunRequest {
  as_of: string;
  scenario_name: string;
  changes: ScenarioChangeInput[];
}

export interface ScenarioMetricsSummary {
  prs: number;
  planned_qty: number;
  completed_qty: number;
  remaining_qty: number;
  buildable_qty: number;
  additional_buildable_qty: number;
  blocked_qty: number;
  planned_value: string;
  buildable_value: string;
  value_at_risk: string;
}

export interface ScenarioComparisonMetrics {
  baseline: ScenarioMetricsSummary;
  scenario: ScenarioMetricsSummary;
  prs_delta_points: number;
  buildable_qty_delta: number;
  blocked_qty_delta: number;
  value_at_risk_reduction: string;
}

export interface ImpactedOrderItem {
  so_id: string;
  customer_name: string;
  fg_codes: string[];
  planned_qty: number;
  completed_qty: number;
  baseline_buildable_qty: number;
  scenario_buildable_qty: number;
  buildable_qty_delta: number;
  baseline_value_at_risk: string;
  scenario_value_at_risk: string;
  value_at_risk_delta: string;
  impact_category: "improved" | "worsened" | "unchanged";
  constraining_materials: string[];
}

export interface MaterialImpactItem {
  rm_code: string;
  rm_name: string;
  baseline_available_qty: number;
  scenario_available_qty: number;
  available_qty_delta: number;
  baseline_shortage_qty: number;
  scenario_shortage_qty: number;
}

export interface ScenarioChangeExplanation {
  change_index: number;
  action_type: ScenarioActionType;
  material_code: string | null;
  po_line_id: string | null;
  po_id: string | null;
  qc_assumption: string;
  applied_to_as_of_pool: boolean;
  summary: string;
}

export interface ScenarioRunResponse {
  scenario_name: string;
  as_of: string;
  simulation_notice: string;
  assumptions: string[];
  comparison: ScenarioComparisonMetrics;
  change_explanations: ScenarioChangeExplanation[];
  improved_orders: ImpactedOrderItem[];
  worsened_orders: ImpactedOrderItem[];
  unchanged_orders_count: number;
  material_impacts: MaterialImpactItem[];
}

export interface SimulatorMaterialOption {
  product_code: string;
  name: string;
  category: string;
  uom: string;
}

export interface SimulatorPoLineOption {
  po_line_id: string;
  po_id: string;
  so_id: string;
  rm_code: string;
  rm_name: string;
  vendor_id: string;
  vendor_name: string;
  po_status: string;
  promised_date: string;
  ordered_qty: number;
  received_qty: number;
  open_qty: number;
}

export interface SimulatorActionTypeInfo {
  action_type: ScenarioActionType;
  label: string;
  description: string;
  required_fields: string[];
  optional_fields: string[];
}

export const fetchScenarioTypes = () =>
  apiFetch<SimulatorActionTypeInfo[]>("/api/simulator/scenario-types");

export const fetchSimulatorMaterials = () =>
  apiFetch<SimulatorMaterialOption[]>("/api/simulator/materials");

export const fetchSimulatorPoLines = (materialCode?: string) =>
  apiFetch<SimulatorPoLineOption[]>(
    `/api/simulator/purchase-orders${buildQueryString({ material_code: materialCode })}`
  );

export const runSimulator = (payload: ScenarioRunRequest) =>
  apiFetch<ScenarioRunResponse>("/api/simulator/run", {
    method: "POST",
    body: JSON.stringify(payload),
  });

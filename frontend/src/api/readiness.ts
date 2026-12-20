import { apiFetch, buildQueryString } from "./client";

export interface ReadinessFilters {
  as_of?: string;
  start_date?: string;
  end_date?: string;
  order_id?: string;
  product_code?: string;
}

export interface ReadinessOverviewResponse {
  as_of: string;
  start_date: string | null;
  end_date: string | null;
  latest_snapshot_date: string | null;
  total_planned_qty: number;
  total_completed_qty: number;
  total_remaining_qty: number;
  total_buildable_qty: number;
  unbuildable_qty: number;
  prs: number;
  eligible_plan_lines: number;
  blocked_plan_lines: number;
  excluded_draft_lines: number;
  excluded_cancelled_so_lines: number;
  planned_value: string;
  buildable_value: string;
  value_at_risk: string;
  lines_missing_price: number;
  historical_limitation_note: string;
}

export interface DailyReadinessItem {
  build_date: string;
  planned_qty: number;
  completed_qty: number;
  remaining_qty: number;
  buildable_qty: number;
  unbuildable_qty: number;
  prs: number;
  total_rm_shortage_qty: number;
  blocked_lines: number;
  planned_value: string;
  buildable_value: string;
  value_at_risk: string;
}

export interface MonthlyReadinessItem {
  month: string;
  plan_versions: string[];
  planned_qty: number;
  completed_qty: number;
  remaining_qty: number;
  buildable_qty: number;
  unbuildable_qty: number;
  prs: number;
  blocked_lines: number;
  planned_value: string;
  buildable_value: string;
  value_at_risk: string;
  major_blockers: string[];
}

export interface OrderReadinessItem {
  so_id: string;
  customer_id: string;
  customer_name: string;
  due_date: string;
  fg_codes: string[];
  planned_qty: number;
  completed_qty: number;
  remaining_qty: number;
  buildable_qty: number;
  unbuildable_qty: number;
  prs: number;
  planned_value: string;
  buildable_value: string;
  value_at_risk: string;
  shortage_rms: string[];
  blocker_descriptions: string[];
}

export interface ProductReadinessItem {
  fg_code: string;
  fg_name: string;
  bom_status: string;
  planned_qty: number;
  completed_qty: number;
  remaining_qty: number;
  buildable_qty: number;
  unbuildable_qty: number;
  prs: number;
  constraining_rms: string[];
}

export interface BlockerItem {
  blocker_type: string;
  severity: string;
  is_estimate: boolean;
  plan_line_id: string | null;
  so_id: string | null;
  fg_code: string | null;
  rm_code: string | null;
  shortage_qty: number | null;
  po_id: string | null;
  vendor_id: string | null;
  vendor_name: string | null;
  relevant_date: string | null;
  explanation: string;
}

function toQs(filters: ReadinessFilters): string {
  return buildQueryString({
    as_of: filters.as_of,
    start_date: filters.start_date,
    end_date: filters.end_date,
    order_id: filters.order_id,
    product_code: filters.product_code,
  });
}

export const fetchOverview = (filters: ReadinessFilters) =>
  apiFetch<ReadinessOverviewResponse>(`/api/readiness/overview${toQs(filters)}`);

export const fetchDaily = (filters: ReadinessFilters) =>
  apiFetch<DailyReadinessItem[]>(`/api/readiness/daily${toQs(filters)}`);

export const fetchMonthly = (filters: ReadinessFilters) =>
  apiFetch<MonthlyReadinessItem[]>(`/api/readiness/monthly${toQs(filters)}`);

export const fetchOrders = (filters: ReadinessFilters) =>
  apiFetch<OrderReadinessItem[]>(`/api/readiness/orders${toQs(filters)}`);

export const fetchProducts = (filters: ReadinessFilters) =>
  apiFetch<ProductReadinessItem[]>(`/api/readiness/products${toQs(filters)}`);

export const fetchBlockers = (filters: ReadinessFilters) =>
  apiFetch<BlockerItem[]>(`/api/readiness/blockers${toQs(filters)}`);

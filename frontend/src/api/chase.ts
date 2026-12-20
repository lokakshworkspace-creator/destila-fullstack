import { apiFetch, buildQueryString } from "./client";

export type ChaseStatus = "Open" | "In Progress" | "Resolved" | "Dismissed";
export type ChaseSeverity = "Critical" | "Warning" | "Watch";

export interface AffectedOrderDetail {
  so_id: string;
  customer_name: string;
  fg_code: string;
  plan_line_id: string;
  build_date: string;
  planned_qty: number;
  unbuildable_qty: number;
  required_qty: number | null;
  shortage_qty: number | null;
  value_at_risk: string | null;
}

export interface ChaseRecommendation {
  chase_id: string;
  material_code: string | null;
  material_description: string | null;
  fg_code: string | null;
  so_id: string | null;
  po_id: string | null;
  po_line_id: string | null;
  vendor_id: string | null;
  vendor_name: string | null;
  buyer_id: string | null;
  buyer_name: string | null;
  blocker_type: string;
  severity: ChaseSeverity;
  priority_score: number;
  required_qty: number | null;
  available_qty: number | null;
  shortage_qty: number | null;
  ordered_qty: number | null;
  received_qty: number | null;
  pending_qty: number | null;
  expected_delivery_date: string | null;
  days_overdue: number;
  affected_order_count: number;
  affected_production_qty: number;
  value_at_risk: string | null;
  recommended_action: string;
  recommendation_reason: string;
  status: ChaseStatus;
  generated_at: string;
  affected_orders: AffectedOrderDetail[];
}

export interface PaginatedChaseRecommendations {
  as_of: string;
  total: number;
  limit: number;
  offset: number;
  items: ChaseRecommendation[];
}

export interface ChaseSummaryResponse {
  as_of: string;
  total_recommendations: number;
  by_severity: Record<string, number>;
  by_status: Record<string, number>;
  by_blocker_type: Record<string, number>;
  total_affected_production_qty: number;
  total_value_at_risk: string;
  recommendations_missing_value: number;
}

export interface ChaseFilters {
  as_of?: string;
  severity?: string;
  status?: string;
  blocker_type?: string;
  vendor_id?: string;
  buyer_id?: string;
  material_code?: string;
  so_id?: string;
  limit?: number;
  offset?: number;
}

export interface ChaseStatusUpdateRequest {
  status: ChaseStatus;
  notes?: string;
  updated_by?: string;
}

export interface ChaseStatusUpdateResponse {
  chase_id: string;
  status: ChaseStatus;
  notes: string | null;
  updated_by: string | null;
  updated_at: string;
}

export const fetchChaseRecommendations = (filters: ChaseFilters) =>
  apiFetch<PaginatedChaseRecommendations>(
    `/api/chase/recommendations${buildQueryString({ ...filters })}`
  );

export const fetchChaseSummary = (filters: Omit<ChaseFilters, "limit" | "offset">) =>
  apiFetch<ChaseSummaryResponse>(
    `/api/chase/summary${buildQueryString({ ...filters })}`
  );

export const fetchChaseDetail = (chaseId: string, asOf?: string) =>
  apiFetch<ChaseRecommendation>(
    `/api/chase/recommendations/${encodeURIComponent(chaseId)}${buildQueryString({ as_of: asOf })}`
  );

export const updateChaseStatus = (
  chaseId: string,
  payload: ChaseStatusUpdateRequest,
  asOf?: string
) =>
  apiFetch<ChaseStatusUpdateResponse>(
    `/api/chase/recommendations/${encodeURIComponent(chaseId)}/status${buildQueryString({ as_of: asOf })}`,
    {
      method: "PATCH",
      body: JSON.stringify(payload),
    }
  );

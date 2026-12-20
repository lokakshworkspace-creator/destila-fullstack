import { apiFetch, buildQueryString } from "./client";

export type InboxWorkflowStatus =
  | "Open"
  | "In Progress"
  | "Waiting on Supplier"
  | "Waiting on Internal Team"
  | "Resolved"
  | "Dismissed";

export interface RelatedChaseSummary {
  chase_id: string;
  blocker_type: string;
  severity: string;
  priority_score: number;
  status: string;
  po_id: string | null;
  recommended_action: string;
}

export interface InboxWorkflowOut {
  status: InboxWorkflowStatus;
  assigned_owner: string | null;
  internal_notes: string | null;
  updated_by: string | null;
  created_at: string | null;
  updated_at: string | null;
  resolved_at: string | null;
}

export interface InboxListItem {
  inbox_id: number;
  customer: string;
  so_id: string;
  so_due_date: string;
  so_value: string;
  fg_code: string;
  fg_name: string;
  build_date: string;
  planned_qty: number;
  value_at_risk: string | null;
  rm_code: string;
  rm_name: string;
  qty_needed: number;
  qty_usable: number;
  stage: string;
  source_owner: string;
  days_in_stage: number;
  root_cause: string;
  severity: string;
  vendor: string | null;
  po_id: string | null;
  workflow: InboxWorkflowOut;
  related_chases: RelatedChaseSummary[];
}

export interface PaginatedInboxResponse {
  total: number;
  limit: number;
  offset: number;
  items: InboxListItem[];
}

export interface InboxPoContext {
  po_id: string;
  status: string;
  vendor_id: string;
  vendor_name: string;
  vendor_country: string;
  vendor_lane: string;
  created_at: string;
  approved_at: string | null;
  ordered_rm_qty: number | null;
  received_rm_qty: number | null;
  promised_date: string | null;
}

export interface InboxDetailResponse extends InboxListItem {
  so_status: string | null;
  po_context: InboxPoContext | null;
  data_quality_warnings: string[];
}

export interface InboxSummaryResponse {
  total_records: number;
  by_workflow_status: Record<string, number>;
  by_severity: Record<string, number>;
  by_stage: Record<string, number>;
  high_priority_count: number;
  missing_vendor_or_po_count: number;
  missing_value_at_risk_count: number;
  total_known_value_at_risk: string;
}

export interface InboxOwnerOption {
  person_id: string;
  name: string;
  department: string;
  role: string;
}

export interface InboxFilters {
  as_of?: string;
  search?: string;
  status?: string;
  severity?: string;
  owner?: string;
  vendor?: string;
  stage?: string;
  blocker_type?: string;
  has_value_at_risk?: boolean;
  sort_by?: string;
  sort_desc?: boolean;
  limit?: number;
  offset?: number;
}

export interface InboxWorkflowUpdateRequest {
  status?: InboxWorkflowStatus;
  assigned_owner?: string;
  internal_notes?: string;
  updated_by?: string;
}

export const fetchInboxSummary = () =>
  apiFetch<InboxSummaryResponse>("/api/inbox/summary");

export const fetchInboxOwners = () =>
  apiFetch<InboxOwnerOption[]>("/api/inbox/owners");

export const fetchInboxList = (filters: InboxFilters) =>
  apiFetch<PaginatedInboxResponse>(
    `/api/inbox${buildQueryString({
      ...filters,
      sort_desc:
        filters.sort_desc === undefined ? undefined : String(filters.sort_desc),
      has_value_at_risk:
        filters.has_value_at_risk === undefined
          ? undefined
          : String(filters.has_value_at_risk),
    })}`
  );

export const fetchInboxDetail = (inboxId: number, asOf?: string) =>
  apiFetch<InboxDetailResponse>(
    `/api/inbox/${inboxId}${buildQueryString({ as_of: asOf })}`
  );

export const updateInboxWorkflowApi = (
  inboxId: number,
  payload: InboxWorkflowUpdateRequest
) =>
  apiFetch<InboxWorkflowOut>(`/api/inbox/${inboxId}/workflow`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });

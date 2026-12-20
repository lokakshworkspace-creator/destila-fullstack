from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field

InboxWorkflowStatus = Literal[
    "Open",
    "In Progress",
    "Waiting on Supplier",
    "Waiting on Internal Team",
    "Resolved",
    "Dismissed",
]


class RelatedChaseSummary(BaseModel):
    chase_id: str
    blocker_type: str
    severity: str
    priority_score: float
    status: str
    po_id: Optional[str] = None
    recommended_action: str


class InboxWorkflowOut(BaseModel):
    status: InboxWorkflowStatus = "Open"
    assigned_owner: Optional[str] = None
    internal_notes: Optional[str] = None
    updated_by: Optional[str] = None
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None


class InboxListItem(BaseModel):
    inbox_id: int
    customer: str
    so_id: str
    so_due_date: date
    so_value: Decimal
    fg_code: str
    fg_name: str
    build_date: date
    planned_qty: int
    value_at_risk: Optional[Decimal] = None
    rm_code: str
    rm_name: str
    qty_needed: int
    qty_usable: int
    stage: str
    source_owner: str
    days_in_stage: int
    root_cause: str
    severity: str
    vendor: Optional[str] = None
    po_id: Optional[str] = None
    workflow: InboxWorkflowOut
    related_chases: list[RelatedChaseSummary] = Field(default_factory=list)


class PaginatedInboxResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[InboxListItem]


class InboxPoContext(BaseModel):
    po_id: str
    status: str
    vendor_id: str
    vendor_name: str
    vendor_country: str
    vendor_lane: str
    created_at: datetime
    approved_at: Optional[datetime] = None
    ordered_rm_qty: Optional[int] = None
    received_rm_qty: Optional[int] = None
    promised_date: Optional[date] = None


class InboxDetailResponse(InboxListItem):
    so_status: Optional[str] = None
    po_context: Optional[InboxPoContext] = None
    data_quality_warnings: list[str] = Field(default_factory=list)


class InboxSummaryResponse(BaseModel):
    total_records: int
    by_workflow_status: dict[str, int]
    by_severity: dict[str, int]
    by_stage: dict[str, int]
    high_priority_count: int
    missing_vendor_or_po_count: int
    missing_value_at_risk_count: int
    total_known_value_at_risk: Decimal


class InboxWorkflowUpdateRequest(BaseModel):
    status: Optional[InboxWorkflowStatus] = None
    assigned_owner: Optional[str] = None
    internal_notes: Optional[str] = None
    updated_by: Optional[str] = None


class InboxOwnerOption(BaseModel):
    person_id: str
    name: str
    department: str
    role: str

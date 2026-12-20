from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field

ChaseStatus = Literal["Open", "In Progress", "Resolved", "Dismissed"]
ChaseSeverity = Literal["Critical", "Warning", "Watch"]


class AffectedOrderDetail(BaseModel):
    so_id: str
    customer_name: str
    fg_code: str
    plan_line_id: str
    build_date: date
    planned_qty: int
    unbuildable_qty: int
    required_qty: Optional[int] = None
    shortage_qty: Optional[int] = None
    value_at_risk: Optional[Decimal] = None


class ChaseRecommendation(BaseModel):
    chase_id: str
    material_code: Optional[str] = None
    material_description: Optional[str] = None
    fg_code: Optional[str] = None
    so_id: Optional[str] = None
    po_id: Optional[str] = None
    po_line_id: Optional[str] = None
    vendor_id: Optional[str] = None
    vendor_name: Optional[str] = None
    buyer_id: Optional[str] = None
    buyer_name: Optional[str] = None
    blocker_type: str
    severity: ChaseSeverity
    priority_score: float
    required_qty: Optional[int] = None
    available_qty: Optional[int] = None
    shortage_qty: Optional[int] = None
    ordered_qty: Optional[int] = None
    received_qty: Optional[int] = None
    pending_qty: Optional[int] = None
    expected_delivery_date: Optional[date] = None
    days_overdue: int = 0
    affected_order_count: int
    affected_production_qty: int
    value_at_risk: Optional[Decimal] = None
    recommended_action: str
    recommendation_reason: str
    status: ChaseStatus = "Open"
    generated_at: datetime
    affected_orders: list[AffectedOrderDetail] = Field(default_factory=list)


class PaginatedChaseRecommendations(BaseModel):
    as_of: date
    total: int
    limit: int
    offset: int
    items: list[ChaseRecommendation]


class ChaseSummaryResponse(BaseModel):
    as_of: date
    total_recommendations: int
    by_severity: dict[str, int]
    by_status: dict[str, int]
    by_blocker_type: dict[str, int]
    total_affected_production_qty: int
    total_value_at_risk: Decimal
    recommendations_missing_value: int


class ChaseStatusUpdateRequest(BaseModel):
    status: ChaseStatus
    notes: Optional[str] = None
    updated_by: Optional[str] = None


class ChaseStatusUpdateResponse(BaseModel):
    chase_id: str
    status: ChaseStatus
    notes: Optional[str] = None
    updated_by: Optional[str] = None
    updated_at: datetime

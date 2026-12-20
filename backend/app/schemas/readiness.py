from datetime import date
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, Field


class MaterialRequirementReadiness(BaseModel):
    rm_code: str
    rm_name: str
    qty_per_fg: int
    required_qty: int
    usable_available_qty: int
    shortage_qty: int
    confirmed_incoming_po_qty: int = 0
    draft_po_qty: int = 0
    in_qc_qty: int = 0
    rejected_qc_qty: int = 0
    inventory_known: bool = True
    po_references: list[str] = Field(default_factory=list)
    receipt_references: list[str] = Field(default_factory=list)


class BlockerItem(BaseModel):
    blocker_type: str
    severity: str
    is_estimate: bool = False
    plan_line_id: Optional[str] = None
    so_id: Optional[str] = None
    fg_code: Optional[str] = None
    rm_code: Optional[str] = None
    shortage_qty: Optional[int] = None
    po_id: Optional[str] = None
    vendor_id: Optional[str] = None
    vendor_name: Optional[str] = None
    relevant_date: Optional[date] = None
    explanation: str


class PlanLineReadiness(BaseModel):
    plan_line_id: str
    plan_version: str
    plan_status: str
    build_date: date
    so_id: str
    customer_id: str
    customer_name: str
    fg_code: str
    fg_name: str
    bom_status: str
    planned_qty: int
    completed_qty: int
    remaining_qty: int
    remaining_buildable_qty: int
    total_buildable_qty: int
    unbuildable_qty: int
    prs: float
    unit_price: Optional[Decimal] = None
    planned_value: Optional[Decimal] = None
    buildable_value: Optional[Decimal] = None
    value_at_risk: Optional[Decimal] = None
    is_blocked: bool
    materials: list[MaterialRequirementReadiness] = Field(default_factory=list)
    blockers: list[BlockerItem] = Field(default_factory=list)


class ReadinessOverviewResponse(BaseModel):
    as_of: date
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    latest_snapshot_date: Optional[date] = None
    total_planned_qty: int
    total_completed_qty: int
    total_remaining_qty: int
    total_buildable_qty: int
    unbuildable_qty: int
    prs: float
    eligible_plan_lines: int
    blocked_plan_lines: int
    excluded_draft_lines: int
    excluded_cancelled_so_lines: int
    planned_value: Decimal
    buildable_value: Decimal
    value_at_risk: Decimal
    lines_missing_price: int
    historical_limitation_note: str


class DailyReadinessItem(BaseModel):
    build_date: date
    planned_qty: int
    completed_qty: int
    remaining_qty: int
    buildable_qty: int
    unbuildable_qty: int
    prs: float
    total_rm_shortage_qty: int
    blocked_lines: int
    planned_value: Decimal
    buildable_value: Decimal
    value_at_risk: Decimal


class MonthlyReadinessItem(BaseModel):
    month: str  # YYYY-MM
    plan_versions: list[str]
    planned_qty: int
    completed_qty: int
    remaining_qty: int
    buildable_qty: int
    unbuildable_qty: int
    prs: float
    blocked_lines: int
    planned_value: Decimal
    buildable_value: Decimal
    value_at_risk: Decimal
    major_blockers: list[str]


class OrderReadinessItem(BaseModel):
    so_id: str
    customer_id: str
    customer_name: str
    due_date: date
    fg_codes: list[str] = Field(default_factory=list)
    planned_qty: int
    completed_qty: int
    remaining_qty: int
    buildable_qty: int
    unbuildable_qty: int
    prs: float
    planned_value: Decimal
    buildable_value: Decimal
    value_at_risk: Decimal
    shortage_rms: list[str]
    blocker_descriptions: list[str]


class ProductReadinessItem(BaseModel):
    fg_code: str
    fg_name: str
    bom_status: str
    planned_qty: int
    completed_qty: int
    remaining_qty: int
    buildable_qty: int
    unbuildable_qty: int
    prs: float
    constraining_rms: list[str]


class SupplierPerformanceItem(BaseModel):
    vendor_id: str
    vendor_name: str
    lane: str
    completed_lines: int
    on_time_lines: int
    on_time_rate: float
    avg_delay_days: float

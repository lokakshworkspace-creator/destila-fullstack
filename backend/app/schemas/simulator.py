from datetime import date
from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, Field

ScenarioActionType = Literal[
    "expedite_po",
    "delay_po",
    "increase_po_qty",
    "add_hypothetical_supply",
    "adjust_inventory",
]


class ScenarioChangeInput(BaseModel):
    action_type: ScenarioActionType
    po_line_id: Optional[str] = None
    material_code: Optional[str] = None
    so_id: Optional[str] = None
    quantity: Optional[int] = None
    new_date: Optional[date] = None
    vendor_id: Optional[str] = None
    assume_qc_passed: bool = True


class ScenarioRunRequest(BaseModel):
    as_of: date = date(2026, 12, 15)
    scenario_name: str = Field(min_length=1, max_length=120)
    changes: list[ScenarioChangeInput] = Field(min_length=1)


class ScenarioMetricsSummary(BaseModel):
    prs: float
    planned_qty: int
    completed_qty: int
    remaining_qty: int
    buildable_qty: int
    additional_buildable_qty: int
    blocked_qty: int
    planned_value: Decimal
    buildable_value: Decimal
    value_at_risk: Decimal


class ScenarioComparisonMetrics(BaseModel):
    baseline: ScenarioMetricsSummary
    scenario: ScenarioMetricsSummary
    prs_delta_points: float
    buildable_qty_delta: int
    blocked_qty_delta: int
    value_at_risk_reduction: Decimal


class ImpactedOrderItem(BaseModel):
    so_id: str
    customer_name: str
    fg_codes: list[str]
    planned_qty: int
    completed_qty: int
    baseline_buildable_qty: int
    scenario_buildable_qty: int
    buildable_qty_delta: int
    baseline_value_at_risk: Decimal
    scenario_value_at_risk: Decimal
    value_at_risk_delta: Decimal
    impact_category: Literal["improved", "worsened", "unchanged"]
    constraining_materials: list[str] = Field(default_factory=list)


class MaterialImpactItem(BaseModel):
    rm_code: str
    rm_name: str
    baseline_available_qty: int
    scenario_available_qty: int
    available_qty_delta: int
    baseline_shortage_qty: int
    scenario_shortage_qty: int


class ScenarioChangeExplanation(BaseModel):
    change_index: int
    action_type: ScenarioActionType
    material_code: Optional[str] = None
    po_line_id: Optional[str] = None
    po_id: Optional[str] = None
    qc_assumption: str
    applied_to_as_of_pool: bool
    summary: str


class ScenarioRunResponse(BaseModel):
    scenario_name: str
    as_of: date
    simulation_notice: str
    assumptions: list[str]
    comparison: ScenarioComparisonMetrics
    change_explanations: list[ScenarioChangeExplanation]
    improved_orders: list[ImpactedOrderItem]
    worsened_orders: list[ImpactedOrderItem]
    unchanged_orders_count: int
    material_impacts: list[MaterialImpactItem]


class SimulatorMaterialOption(BaseModel):
    product_code: str
    name: str
    category: str
    uom: str


class SimulatorPoLineOption(BaseModel):
    po_line_id: str
    po_id: str
    so_id: str
    rm_code: str
    rm_name: str
    vendor_id: str
    vendor_name: str
    po_status: str
    promised_date: date
    ordered_qty: int
    received_qty: int
    open_qty: int


class SimulatorActionTypeInfo(BaseModel):
    action_type: ScenarioActionType
    label: str
    description: str
    required_fields: list[str]
    optional_fields: list[str]

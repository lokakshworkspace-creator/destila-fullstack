from datetime import date
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Product, PurchaseOrder, PurchaseOrderLine, SalesOrder, Vendor
from app.schemas.simulator import (
    ScenarioChangeInput,
    SimulatorActionTypeInfo,
    SimulatorMaterialOption,
    SimulatorPoLineOption,
)


SCENARIO_ACTION_TYPES: list[SimulatorActionTypeInfo] = [
    SimulatorActionTypeInfo(
        action_type="expedite_po",
        label="Expedite Incoming PO",
        description="Move an existing PO line's promised delivery date earlier. Open qty becomes usable as of `as_of` only if new_date <= as_of and QC pass is assumed.",
        required_fields=["po_line_id", "new_date"],
        optional_fields=["assume_qc_passed"],
    ),
    SimulatorActionTypeInfo(
        action_type="delay_po",
        label="Delay Incoming PO",
        description="Push an existing PO line's delivery date later. Removes incremental post-snapshot QC-passed supply if delayed past `as_of`.",
        required_fields=["po_line_id", "new_date"],
        optional_fields=[],
    ),
    SimulatorActionTypeInfo(
        action_type="increase_po_qty",
        label="Increase PO Line Quantity",
        description="Simulate additional incoming quantity on an existing PO line (usable as of `as_of` only if promised_date <= as_of and approved).",
        required_fields=["po_line_id", "quantity"],
        optional_fields=["assume_qc_passed"],
    ),
    SimulatorActionTypeInfo(
        action_type="add_hypothetical_supply",
        label="Add Hypothetical Supply",
        description="Simulate an additional raw-material supply lot (never persisted as a real PO or receipt). Counted only if new_date <= as_of and QC pass is assumed.",
        required_fields=["material_code", "quantity", "new_date"],
        optional_fields=["so_id", "vendor_id", "assume_qc_passed"],
    ),
    SimulatorActionTypeInfo(
        action_type="adjust_inventory",
        label="Adjust Material Availability",
        description="Hypothetically increase or decrease free usable inventory for a raw material (scenario assumption only; floored at 0).",
        required_fields=["material_code", "quantity"],
        optional_fields=[],
    ),
]


def validate_scenario_changes(
    session: Session,
    as_of: date,
    changes: list[ScenarioChangeInput],
) -> dict[str, dict]:
    """
    Validate all scenario changes against real database entities.
    Returns lookup metadata (valid PO lines keyed by po_line_id).
    Raises ValueError with clear, actionable messages on invalid inputs.
    """
    rm_codes = {
        p.product_code
        for p in session.scalars(select(Product).where(Product.type == "RM")).all()
    }
    so_ids = {s.so_id for s in session.scalars(select(SalesOrder)).all()}
    vendor_ids = {v.vendor_id for v in session.scalars(select(Vendor)).all()}

    po_line_rows = session.execute(
        select(
            PurchaseOrderLine.po_line_id,
            PurchaseOrderLine.po_id,
            PurchaseOrderLine.rm_code,
            PurchaseOrderLine.qty,
            PurchaseOrderLine.promised_date,
            PurchaseOrderLine.qty_received,
            PurchaseOrder.so_id,
            PurchaseOrder.vendor_id,
            PurchaseOrder.status,
        )
        .join(PurchaseOrder, PurchaseOrder.po_id == PurchaseOrderLine.po_id)
        .where(PurchaseOrderLine.is_duplicate.is_(False))
    ).all()

    po_lines_by_id: dict[str, dict] = {
        r.po_line_id: {
            "po_line_id": r.po_line_id,
            "po_id": r.po_id,
            "rm_code": r.rm_code,
            "ordered_qty": r.qty,
            "promised_date": r.promised_date,
            "qty_received": r.qty_received,
            "so_id": r.so_id,
            "vendor_id": r.vendor_id,
            "po_status": r.status,
        }
        for r in po_line_rows
    }

    for idx, ch in enumerate(changes):
        prefix = f"Change #{idx + 1} ({ch.action_type})"

        if ch.action_type in ("expedite_po", "delay_po", "increase_po_qty"):
            if not ch.po_line_id or ch.po_line_id not in po_lines_by_id:
                raise ValueError(f"{prefix}: Invalid or unknown po_line_id '{ch.po_line_id}'.")

        if ch.action_type in ("expedite_po", "delay_po"):
            if ch.new_date is None:
                raise ValueError(f"{prefix}: new_date is required.")
            orig_date = po_lines_by_id[ch.po_line_id]["promised_date"]  # type: ignore[index]
            if ch.action_type == "expedite_po" and ch.new_date > orig_date:
                raise ValueError(
                    f"{prefix}: expedite_po new_date ({ch.new_date}) must be on or before "
                    f"original promised_date ({orig_date})."
                )
            if ch.action_type == "delay_po" and ch.new_date < orig_date:
                raise ValueError(
                    f"{prefix}: delay_po new_date ({ch.new_date}) must be on or after "
                    f"original promised_date ({orig_date})."
                )

        if ch.action_type in ("increase_po_qty", "add_hypothetical_supply"):
            if ch.quantity is None or ch.quantity <= 0:
                raise ValueError(f"{prefix}: quantity must be a positive integer.")

        if ch.action_type in ("add_hypothetical_supply", "adjust_inventory"):
            if not ch.material_code or ch.material_code not in rm_codes:
                raise ValueError(f"{prefix}: Invalid or unknown RM material_code '{ch.material_code}'.")

        if ch.action_type == "add_hypothetical_supply":
            if ch.new_date is None:
                raise ValueError(f"{prefix}: new_date (availability date) is required.")
            if ch.so_id is not None and ch.so_id not in so_ids:
                raise ValueError(f"{prefix}: Invalid sales order '{ch.so_id}'.")
            if ch.vendor_id is not None and ch.vendor_id not in vendor_ids:
                raise ValueError(f"{prefix}: Invalid vendor_id '{ch.vendor_id}'.")

        if ch.action_type == "adjust_inventory":
            if ch.quantity is None or ch.quantity == 0:
                raise ValueError(f"{prefix}: quantity adjustment must be non-zero.")

    return po_lines_by_id


def get_simulator_materials(session: Session) -> list[SimulatorMaterialOption]:
    rows = session.scalars(
        select(Product).where(Product.type == "RM").order_by(Product.product_code)
    ).all()
    return [
        SimulatorMaterialOption(
            product_code=p.product_code,
            name=p.name,
            category=p.category,
            uom=p.uom,
        )
        for p in rows
    ]


def get_simulator_po_lines(
    session: Session,
    material_code: Optional[str] = None,
) -> list[SimulatorPoLineOption]:
    vendors = {v.vendor_id: v.name for v in session.scalars(select(Vendor)).all()}
    rms = {p.product_code: p.name for p in session.scalars(select(Product).where(Product.type == "RM")).all()}

    q = (
        select(
            PurchaseOrderLine.po_line_id,
            PurchaseOrderLine.po_id,
            PurchaseOrder.so_id,
            PurchaseOrderLine.rm_code,
            PurchaseOrder.vendor_id,
            PurchaseOrder.status,
            PurchaseOrderLine.promised_date,
            PurchaseOrderLine.qty,
            PurchaseOrderLine.qty_received,
        )
        .join(PurchaseOrder, PurchaseOrder.po_id == PurchaseOrderLine.po_id)
        .where(PurchaseOrderLine.is_duplicate.is_(False))
        .order_by(PurchaseOrderLine.promised_date.asc(), PurchaseOrderLine.po_line_id.asc())
    )
    if material_code:
        q = q.where(PurchaseOrderLine.rm_code == material_code)

    rows = session.execute(q).all()
    return [
        SimulatorPoLineOption(
            po_line_id=r.po_line_id,
            po_id=r.po_id,
            so_id=r.so_id,
            rm_code=r.rm_code,
            rm_name=rms.get(r.rm_code, r.rm_code),
            vendor_id=r.vendor_id,
            vendor_name=vendors.get(r.vendor_id, r.vendor_id),
            po_status=r.status,
            promised_date=r.promised_date,
            ordered_qty=r.qty,
            received_qty=r.qty_received,
            open_qty=max(0, r.qty - r.qty_received),
        )
        for r in rows
    ]

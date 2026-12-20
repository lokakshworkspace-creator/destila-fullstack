from collections import Counter
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ChaseRecommendationState
from app.schemas.chase import (
    ChaseRecommendation,
    ChaseSeverity,
    ChaseStatus,
    ChaseStatusUpdateResponse,
    ChaseSummaryResponse,
    PaginatedChaseRecommendations,
)
from app.services.chase_grouping import group_blockers_into_chases
from app.services.chase_prioritizer import calculate_priority_score
from app.services.chase_recommender import build_recommendation_text
from app.services.readiness_engine import DEFAULT_AS_OF, evaluate_readiness


def generate_all_recommendations(
    session: Session,
    as_of: date = DEFAULT_AS_OF,
) -> list[ChaseRecommendation]:
    ctx = evaluate_readiness(session, as_of=as_of)
    groups = group_blockers_into_chases(
        as_of=as_of,
        lines=ctx["lines"],
        availability=ctx["availability"],
        product_names=ctx["product_names"],
    )

    saved_states: dict[str, str] = {
        s.chase_id: s.status
        for s in session.scalars(select(ChaseRecommendationState)).all()
    }
    now = datetime.now(timezone.utc)
    recommendations: list[ChaseRecommendation] = []

    for grp in groups:
        unique_sos = sorted({o.so_id for o in grp.affected_orders})
        affected_order_count = len(unique_sos)
        affected_prod_qty = sum(o.unbuildable_qty for o in grp.affected_orders)
        val_at_risk: Optional[Decimal] = (
            None if grp.has_missing_price else grp.known_value_at_risk
        )
        is_bom = grp.blocker_type in ("no_approved_bom", "bom_not_found")
        req_qty = None if is_bom else grp.required_qty
        avail_qty = None if is_bom else grp.available_qty
        short_qty = None if is_bom else grp.shortage_qty

        score, severity = calculate_priority_score(
            as_of=as_of,
            earliest_build_date=grp.earliest_build_date or as_of,
            blocker_type=grp.blocker_type,
            days_overdue=grp.days_overdue,
            completely_blocks_line=grp.completely_blocks_line,
            affected_order_count=affected_order_count,
            shortage_qty=short_qty,
            required_qty=req_qty,
            value_at_risk=val_at_risk,
        )

        action, reason = build_recommendation_text(
            blocker_type=grp.blocker_type,
            material_code=grp.material_code,
            fg_code=grp.fg_code,
            po_id=grp.po_id,
            vendor_name=grp.vendor_name,
            buyer_name=grp.buyer_name,
            shortage_qty=short_qty,
            pending_qty=grp.pending_qty,
            expected_delivery_date=grp.expected_delivery_date,
            days_overdue=grp.days_overdue,
            affected_order_count=affected_order_count,
            affected_production_qty=affected_prod_qty,
        )

        status: ChaseStatus = saved_states.get(grp.chase_id, "Open")  # type: ignore[assignment]

        recommendations.append(
            ChaseRecommendation(
                chase_id=grp.chase_id,
                material_code=grp.material_code,
                material_description=grp.material_description,
                fg_code=grp.fg_code or (grp.affected_orders[0].fg_code if len({o.fg_code for o in grp.affected_orders}) == 1 else None),
                so_id=unique_sos[0] if len(unique_sos) == 1 else None,
                po_id=grp.po_id,
                po_line_id=grp.po_line_id,
                vendor_id=grp.vendor_id,
                vendor_name=grp.vendor_name,
                buyer_id=grp.buyer_id,
                buyer_name=grp.buyer_name,
                blocker_type=grp.blocker_type,
                severity=severity,
                priority_score=score,
                required_qty=req_qty,
                available_qty=avail_qty,
                shortage_qty=short_qty,
                ordered_qty=grp.ordered_qty,
                received_qty=grp.received_qty,
                pending_qty=grp.pending_qty,
                expected_delivery_date=grp.expected_delivery_date,
                days_overdue=grp.days_overdue,
                affected_order_count=affected_order_count,
                affected_production_qty=affected_prod_qty,
                value_at_risk=val_at_risk,
                recommended_action=action,
                recommendation_reason=reason,
                status=status,
                generated_at=now,
                affected_orders=sorted(grp.affected_orders, key=lambda o: (o.build_date, o.so_id, o.plan_line_id)),
            )
        )

    recommendations.sort(key=lambda r: (-r.priority_score, r.chase_id))
    return recommendations


def _apply_filters(
    items: list[ChaseRecommendation],
    severity: Optional[ChaseSeverity] = None,
    status: Optional[ChaseStatus] = None,
    blocker_type: Optional[str] = None,
    vendor_id: Optional[str] = None,
    buyer_id: Optional[str] = None,
    material_code: Optional[str] = None,
    so_id: Optional[str] = None,
) -> list[ChaseRecommendation]:
    filtered = items
    if severity is not None:
        filtered = [i for i in filtered if i.severity == severity]
    if status is not None:
        filtered = [i for i in filtered if i.status == status]
    if blocker_type is not None:
        filtered = [i for i in filtered if i.blocker_type == blocker_type]
    if vendor_id is not None:
        filtered = [i for i in filtered if i.vendor_id == vendor_id]
    if buyer_id is not None:
        filtered = [i for i in filtered if i.buyer_id == buyer_id]
    if material_code is not None:
        filtered = [i for i in filtered if i.material_code == material_code]
    if so_id is not None:
        filtered = [i for i in filtered if any(o.so_id == so_id for o in i.affected_orders)]
    return filtered


def list_recommendations(
    session: Session,
    as_of: date = DEFAULT_AS_OF,
    severity: Optional[ChaseSeverity] = None,
    status: Optional[ChaseStatus] = None,
    blocker_type: Optional[str] = None,
    vendor_id: Optional[str] = None,
    buyer_id: Optional[str] = None,
    material_code: Optional[str] = None,
    so_id: Optional[str] = None,
    limit: int = 50,
    offset: int = 0,
) -> PaginatedChaseRecommendations:
    all_items = generate_all_recommendations(session, as_of=as_of)
    filtered = _apply_filters(
        all_items, severity, status, blocker_type, vendor_id, buyer_id, material_code, so_id
    )
    page = filtered[offset : offset + limit]
    return PaginatedChaseRecommendations(
        as_of=as_of,
        total=len(filtered),
        limit=limit,
        offset=offset,
        items=page,
    )


def get_summary(
    session: Session,
    as_of: date = DEFAULT_AS_OF,
    severity: Optional[ChaseSeverity] = None,
    status: Optional[ChaseStatus] = None,
    blocker_type: Optional[str] = None,
    vendor_id: Optional[str] = None,
    buyer_id: Optional[str] = None,
    material_code: Optional[str] = None,
    so_id: Optional[str] = None,
) -> ChaseSummaryResponse:
    all_items = generate_all_recommendations(session, as_of=as_of)
    filtered = _apply_filters(
        all_items, severity, status, blocker_type, vendor_id, buyer_id, material_code, so_id
    )
    return ChaseSummaryResponse(
        as_of=as_of,
        total_recommendations=len(filtered),
        by_severity=dict(Counter(i.severity for i in filtered)),
        by_status=dict(Counter(i.status for i in filtered)),
        by_blocker_type=dict(Counter(i.blocker_type for i in filtered)),
        total_affected_production_qty=sum(i.affected_production_qty for i in filtered),
        total_value_at_risk=sum(
            (i.value_at_risk for i in filtered if i.value_at_risk is not None),
            Decimal("0.00"),
        ),
        recommendations_missing_value=sum(1 for i in filtered if i.value_at_risk is None),
    )


def get_recommendation_by_id(
    session: Session,
    chase_id: str,
    as_of: date = DEFAULT_AS_OF,
) -> Optional[ChaseRecommendation]:
    for item in generate_all_recommendations(session, as_of=as_of):
        if item.chase_id == chase_id:
            return item
    return None


def update_recommendation_status(
    session: Session,
    chase_id: str,
    new_status: ChaseStatus,
    notes: Optional[str] = None,
    updated_by: Optional[str] = None,
) -> ChaseStatusUpdateResponse:
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    state = session.get(ChaseRecommendationState, chase_id)
    if state is None:
        state = ChaseRecommendationState(
            chase_id=chase_id,
            status=new_status,
            notes=notes,
            updated_by=updated_by,
            updated_at=now,
        )
        session.add(state)
    else:
        state.status = new_status
        if notes is not None:
            state.notes = notes
        if updated_by is not None:
            state.updated_by = updated_by
        state.updated_at = now
    session.commit()
    return ChaseStatusUpdateResponse(
        chase_id=state.chase_id,
        status=new_status,
        notes=state.notes,
        updated_by=state.updated_by,
        updated_at=state.updated_at,
    )

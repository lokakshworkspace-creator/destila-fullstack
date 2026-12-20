from datetime import date
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    InboxWorkflowState,
    Person,
    PurchaseOrder,
    PurchaseOrderLine,
    SalesOrder,
    ValueChainInbox,
    Vendor,
)
from app.schemas.inbox import (
    InboxDetailResponse,
    InboxListItem,
    InboxOwnerOption,
    InboxPoContext,
    InboxSummaryResponse,
    PaginatedInboxResponse,
)
from app.services.chase_engine import generate_all_recommendations
from app.services.readiness_engine import DEFAULT_AS_OF
from app.services.value_chain_inbox.inbox_impact import compute_inbox_summary
from app.services.value_chain_inbox.inbox_matching import (
    build_chase_lookup,
    match_inbox_to_chases,
)
from app.services.value_chain_inbox.inbox_workflow import to_workflow_out

SEVERITY_RANK = {"Critical": 3, "Warning": 2, "Watch": 1}


def get_inbox_owners(session: Session) -> list[InboxOwnerOption]:
    people = session.scalars(select(Person).order_by(Person.name.asc())).all()
    return [
        InboxOwnerOption(
            person_id=p.person_id,
            name=p.name,
            department=p.department,
            role=p.role,
        )
        for p in people
    ]


def get_inbox_summary(session: Session) -> InboxSummaryResponse:
    rows = list(session.scalars(select(ValueChainInbox)).all())
    states = {
        s.inbox_id: s
        for s in session.scalars(select(InboxWorkflowState)).all()
    }
    return compute_inbox_summary(rows, states)


def list_inbox_items(
    session: Session,
    as_of: date = DEFAULT_AS_OF,
    search: Optional[str] = None,
    status: Optional[str] = None,
    severity: Optional[str] = None,
    owner: Optional[str] = None,
    vendor: Optional[str] = None,
    stage: Optional[str] = None,
    blocker_type: Optional[str] = None,
    has_value_at_risk: Optional[bool] = None,
    sort_by: str = "severity",
    sort_desc: bool = True,
    limit: int = 25,
    offset: int = 0,
) -> PaginatedInboxResponse:
    rows = list(session.scalars(select(ValueChainInbox)).all())
    states = {
        s.inbox_id: s
        for s in session.scalars(select(InboxWorkflowState)).all()
    }

    recs = generate_all_recommendations(session, as_of=as_of)
    by_po, by_so_rm, by_fg_bom = build_chase_lookup(recs)

    items: list[InboxListItem] = []
    q_lower = search.strip().lower() if search else None

    for r in rows:
        wf = to_workflow_out(r.owner, states.get(r.id))
        related = match_inbox_to_chases(r, by_po, by_so_rm, by_fg_bom)

        if status and wf.status != status:
            continue
        if severity and r.severity != severity:
            continue
        if owner and (wf.assigned_owner or r.owner) != owner:
            continue
        if vendor and r.vendor != vendor:
            continue
        if stage and r.stage != stage:
            continue
        if blocker_type and not any(c.blocker_type == blocker_type for c in related):
            continue
        if has_value_at_risk is True and r.value_at_risk is None:
            continue
        if has_value_at_risk is False and r.value_at_risk is not None:
            continue
        if q_lower:
            hay = " ".join(
                filter(
                    None,
                    [
                        r.so_id,
                        r.customer,
                        r.fg_code,
                        r.fg_name,
                        r.rm_code,
                        r.rm_name,
                        r.stage,
                        r.root_cause,
                        r.vendor,
                        r.po_id,
                        wf.assigned_owner,
                    ],
                )
            ).lower()
            if q_lower not in hay:
                continue

        items.append(
            InboxListItem(
                inbox_id=r.id,
                customer=r.customer,
                so_id=r.so_id,
                so_due_date=r.so_due_date,
                so_value=r.so_value,
                fg_code=r.fg_code,
                fg_name=r.fg_name,
                build_date=r.build_date,
                planned_qty=r.planned_qty,
                value_at_risk=r.value_at_risk,
                rm_code=r.rm_code,
                rm_name=r.rm_name,
                qty_needed=r.qty_needed,
                qty_usable=r.qty_usable,
                stage=r.stage,
                source_owner=r.owner,
                days_in_stage=r.days_in_stage,
                root_cause=r.root_cause,
                severity=r.severity,
                vendor=r.vendor,
                po_id=r.po_id,
                workflow=wf,
                related_chases=related,
            )
        )

    def _sort_key(it: InboxListItem):
        if sort_by == "value_at_risk":
            return (it.value_at_risk is not None, it.value_at_risk or 0)
        if sort_by == "days_in_stage":
            return it.days_in_stage
        if sort_by == "build_date":
            return it.build_date
        return (SEVERITY_RANK.get(it.severity, 0), it.days_in_stage, it.inbox_id)

    items.sort(key=_sort_key, reverse=sort_desc)
    page = items[offset : offset + limit]
    return PaginatedInboxResponse(
        total=len(items),
        limit=limit,
        offset=offset,
        items=page,
    )


def get_inbox_detail(
    session: Session,
    inbox_id: int,
    as_of: date = DEFAULT_AS_OF,
) -> Optional[InboxDetailResponse]:
    row = session.get(ValueChainInbox, inbox_id)
    if row is None:
        return None

    state = session.scalar(
        select(InboxWorkflowState).where(InboxWorkflowState.inbox_id == inbox_id)
    )
    wf = to_workflow_out(row.owner, state)

    recs = generate_all_recommendations(session, as_of=as_of)
    by_po, by_so_rm, by_fg_bom = build_chase_lookup(recs)
    related = match_inbox_to_chases(row, by_po, by_so_rm, by_fg_bom)

    so = session.get(SalesOrder, row.so_id)
    so_status = so.status if so else None

    warnings: list[str] = []
    if so_status == "cancelled":
        warnings.append(f"Sales order {row.so_id} has status='cancelled' in sales_orders.")
    if row.value_at_risk is None:
        warnings.append("value_at_risk is NULL in source inbox data (not coerced to zero).")
    if row.po_id is None or row.vendor is None:
        warnings.append(f"No PO or vendor is assigned in stage '{row.stage}'.")

    po_context: Optional[InboxPoContext] = None
    if row.po_id:
        po = session.get(PurchaseOrder, row.po_id)
        if po is not None:
            vend = session.get(Vendor, po.vendor_id)
            pol = session.scalar(
                select(PurchaseOrderLine).where(
                    PurchaseOrderLine.po_id == po.po_id,
                    PurchaseOrderLine.rm_code == row.rm_code,
                    PurchaseOrderLine.is_duplicate.is_(False),
                )
            )
            po_context = InboxPoContext(
                po_id=po.po_id,
                status=po.status,
                vendor_id=po.vendor_id,
                vendor_name=vend.name if vend else po.vendor_id,
                vendor_country=vend.country if vend else "Unknown",
                vendor_lane=vend.lane if vend else "Unknown",
                created_at=po.created_at,
                approved_at=po.approved_at,
                ordered_rm_qty=pol.qty if pol else None,
                received_rm_qty=pol.qty_received if pol else None,
                promised_date=pol.promised_date if pol else None,
            )

    return InboxDetailResponse(
        inbox_id=row.id,
        customer=row.customer,
        so_id=row.so_id,
        so_due_date=row.so_due_date,
        so_value=row.so_value,
        fg_code=row.fg_code,
        fg_name=row.fg_name,
        build_date=row.build_date,
        planned_qty=row.planned_qty,
        value_at_risk=row.value_at_risk,
        rm_code=row.rm_code,
        rm_name=row.rm_name,
        qty_needed=row.qty_needed,
        qty_usable=row.qty_usable,
        stage=row.stage,
        source_owner=row.owner,
        days_in_stage=row.days_in_stage,
        root_cause=row.root_cause,
        severity=row.severity,
        vendor=row.vendor,
        po_id=row.po_id,
        workflow=wf,
        related_chases=related,
        so_status=so_status,
        po_context=po_context,
        data_quality_warnings=warnings,
    )

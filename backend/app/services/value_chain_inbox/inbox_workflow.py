from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import InboxWorkflowState, Person, ValueChainInbox
from app.schemas.inbox import InboxWorkflowOut, InboxWorkflowStatus, InboxWorkflowUpdateRequest

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "Open": {"Open", "In Progress", "Waiting on Supplier", "Waiting on Internal Team", "Resolved", "Dismissed"},
    "In Progress": {"Open", "In Progress", "Waiting on Supplier", "Waiting on Internal Team", "Resolved", "Dismissed"},
    "Waiting on Supplier": {"Open", "In Progress", "Waiting on Supplier", "Waiting on Internal Team", "Resolved", "Dismissed"},
    "Waiting on Internal Team": {"Open", "In Progress", "Waiting on Supplier", "Waiting on Internal Team", "Resolved", "Dismissed"},
    "Resolved": {"Open", "In Progress", "Resolved"},
    "Dismissed": {"Open", "Dismissed"},
}


def to_workflow_out(
    source_owner: str,
    state: Optional[InboxWorkflowState],
) -> InboxWorkflowOut:
    if state is None:
        return InboxWorkflowOut(status="Open", assigned_owner=source_owner)
    return InboxWorkflowOut(
        status=state.status,  # type: ignore[arg-type]
        assigned_owner=state.assigned_owner or source_owner,
        internal_notes=state.internal_notes,
        updated_by=state.updated_by,
        created_at=state.created_at,
        updated_at=state.updated_at,
        resolved_at=state.resolved_at,
    )


def update_inbox_workflow(
    session: Session,
    inbox_id: int,
    payload: InboxWorkflowUpdateRequest,
) -> InboxWorkflowOut:
    inbox_row = session.get(ValueChainInbox, inbox_id)
    if inbox_row is None:
        raise LookupError(f"Inbox record {inbox_id} not found.")

    if payload.assigned_owner is not None:
        valid_names = {p.name for p in session.scalars(select(Person)).all()}
        if payload.assigned_owner not in valid_names:
            raise ValueError(
                f"Invalid assigned_owner '{payload.assigned_owner}'. Must be an existing person in people table."
            )

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    state = session.scalar(
        select(InboxWorkflowState).where(InboxWorkflowState.inbox_id == inbox_id)
    )
    current_status = state.status if state else "Open"

    if payload.status is not None:
        allowed = ALLOWED_TRANSITIONS.get(current_status, set())
        if payload.status not in allowed:
            raise ValueError(
                f"Invalid workflow transition from '{current_status}' to '{payload.status}'."
            )

    if state is None:
        next_status: InboxWorkflowStatus = payload.status or "Open"
        state = InboxWorkflowState(
            inbox_id=inbox_id,
            status=next_status,
            assigned_owner=payload.assigned_owner or inbox_row.owner,
            internal_notes=payload.internal_notes,
            updated_by=payload.updated_by,
            created_at=now,
            updated_at=now,
            resolved_at=now if next_status == "Resolved" else None,
        )
        session.add(state)
    else:
        if payload.status is not None:
            state.status = payload.status
            if payload.status == "Resolved":
                state.resolved_at = now
            elif payload.status in ("Open", "In Progress"):
                state.resolved_at = None
        if payload.assigned_owner is not None:
            state.assigned_owner = payload.assigned_owner
        if payload.internal_notes is not None:
            state.internal_notes = payload.internal_notes
        if payload.updated_by is not None:
            state.updated_by = payload.updated_by
        state.updated_at = now

    session.commit()
    session.refresh(state)
    return to_workflow_out(inbox_row.owner, state)

from datetime import date
from typing import Generator, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.schemas.inbox import (
    InboxDetailResponse,
    InboxOwnerOption,
    InboxSummaryResponse,
    InboxWorkflowOut,
    InboxWorkflowUpdateRequest,
    PaginatedInboxResponse,
)
from app.services.readiness_engine import DEFAULT_AS_OF
from app.services.value_chain_inbox.inbox_service import (
    get_inbox_detail,
    get_inbox_owners,
    get_inbox_summary,
    list_inbox_items,
)
from app.services.value_chain_inbox.inbox_workflow import update_inbox_workflow

router = APIRouter(prefix="/api/inbox", tags=["inbox"])


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session


@router.get("/summary", response_model=InboxSummaryResponse)
def inbox_summary(db: Session = Depends(get_db)):
    return get_inbox_summary(db)


@router.get("/owners", response_model=list[InboxOwnerOption])
def inbox_owners(db: Session = Depends(get_db)):
    return get_inbox_owners(db)


@router.get("", response_model=PaginatedInboxResponse)
def inbox_list(
    as_of: date = Query(default=DEFAULT_AS_OF),
    search: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    owner: Optional[str] = Query(default=None),
    vendor: Optional[str] = Query(default=None),
    stage: Optional[str] = Query(default=None),
    blocker_type: Optional[str] = Query(default=None),
    has_value_at_risk: Optional[bool] = Query(default=None),
    sort_by: str = Query(default="severity"),
    sort_desc: bool = Query(default=True),
    limit: int = Query(default=25, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    return list_inbox_items(
        db,
        as_of=as_of,
        search=search,
        status=status,
        severity=severity,
        owner=owner,
        vendor=vendor,
        stage=stage,
        blocker_type=blocker_type,
        has_value_at_risk=has_value_at_risk,
        sort_by=sort_by,
        sort_desc=sort_desc,
        limit=limit,
        offset=offset,
    )


@router.get("/{inbox_id}", response_model=InboxDetailResponse)
def inbox_detail(
    inbox_id: int,
    as_of: date = Query(default=DEFAULT_AS_OF),
    db: Session = Depends(get_db),
):
    detail = get_inbox_detail(db, inbox_id=inbox_id, as_of=as_of)
    if detail is None:
        raise HTTPException(status_code=404, detail=f"Inbox record {inbox_id} not found")
    return detail


@router.patch("/{inbox_id}/workflow", response_model=InboxWorkflowOut)
def inbox_update_workflow(
    inbox_id: int,
    payload: InboxWorkflowUpdateRequest,
    db: Session = Depends(get_db),
):
    try:
        return update_inbox_workflow(db, inbox_id=inbox_id, payload=payload)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

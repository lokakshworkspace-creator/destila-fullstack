from datetime import date
from typing import Generator, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.schemas.chase import (
    ChaseRecommendation,
    ChaseSeverity,
    ChaseStatus,
    ChaseStatusUpdateRequest,
    ChaseStatusUpdateResponse,
    ChaseSummaryResponse,
    PaginatedChaseRecommendations,
)
from app.services.chase_engine import (
    get_recommendation_by_id,
    get_summary,
    list_recommendations,
    update_recommendation_status,
)
from app.services.readiness_engine import DEFAULT_AS_OF

router = APIRouter(prefix="/api/chase", tags=["chase"])


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session


@router.get("/recommendations", response_model=PaginatedChaseRecommendations)
def chase_recommendations(
    as_of: date = Query(default=DEFAULT_AS_OF),
    severity: Optional[ChaseSeverity] = Query(default=None),
    status: Optional[ChaseStatus] = Query(default=None),
    blocker_type: Optional[str] = Query(default=None),
    vendor_id: Optional[str] = Query(default=None),
    buyer_id: Optional[str] = Query(default=None),
    material_code: Optional[str] = Query(default=None),
    so_id: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    return list_recommendations(
        db,
        as_of=as_of,
        severity=severity,
        status=status,
        blocker_type=blocker_type,
        vendor_id=vendor_id,
        buyer_id=buyer_id,
        material_code=material_code,
        so_id=so_id,
        limit=limit,
        offset=offset,
    )


@router.get("/summary", response_model=ChaseSummaryResponse)
def chase_summary(
    as_of: date = Query(default=DEFAULT_AS_OF),
    severity: Optional[ChaseSeverity] = Query(default=None),
    status: Optional[ChaseStatus] = Query(default=None),
    blocker_type: Optional[str] = Query(default=None),
    vendor_id: Optional[str] = Query(default=None),
    buyer_id: Optional[str] = Query(default=None),
    material_code: Optional[str] = Query(default=None),
    so_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    return get_summary(
        db,
        as_of=as_of,
        severity=severity,
        status=status,
        blocker_type=blocker_type,
        vendor_id=vendor_id,
        buyer_id=buyer_id,
        material_code=material_code,
        so_id=so_id,
    )


@router.get("/recommendations/{chase_id}", response_model=ChaseRecommendation)
def chase_recommendation_detail(
    chase_id: str,
    as_of: date = Query(default=DEFAULT_AS_OF),
    db: Session = Depends(get_db),
):
    item = get_recommendation_by_id(db, chase_id=chase_id, as_of=as_of)
    if item is None:
        raise HTTPException(status_code=404, detail=f"Chase recommendation '{chase_id}' not found")
    return item


@router.patch("/recommendations/{chase_id}/status", response_model=ChaseStatusUpdateResponse)
def patch_chase_status(
    chase_id: str,
    payload: ChaseStatusUpdateRequest,
    as_of: date = Query(default=DEFAULT_AS_OF),
    db: Session = Depends(get_db),
):
    item = get_recommendation_by_id(db, chase_id=chase_id, as_of=as_of)
    if item is None:
        raise HTTPException(status_code=404, detail=f"Chase recommendation '{chase_id}' not found")
    return update_recommendation_status(
        db,
        chase_id=chase_id,
        new_status=payload.status,
        notes=payload.notes,
        updated_by=payload.updated_by,
    )

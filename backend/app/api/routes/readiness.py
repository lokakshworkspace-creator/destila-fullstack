from datetime import date
from typing import Generator, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.schemas.readiness import (
    BlockerItem,
    DailyReadinessItem,
    MonthlyReadinessItem,
    OrderReadinessItem,
    ProductReadinessItem,
    ReadinessOverviewResponse,
)
from app.services.readiness_engine import (
    DEFAULT_AS_OF,
    get_blockers,
    get_daily,
    get_monthly,
    get_orders,
    get_overview,
    get_products,
)

router = APIRouter(prefix="/api/readiness", tags=["readiness"])


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session


@router.get("/overview", response_model=ReadinessOverviewResponse)
def readiness_overview(
    as_of: date = Query(default=DEFAULT_AS_OF),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    order_id: Optional[str] = Query(default=None),
    product_code: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    return get_overview(db, as_of=as_of, start_date=start_date, end_date=end_date, order_id=order_id, product_code=product_code)


@router.get("/daily", response_model=list[DailyReadinessItem])
def readiness_daily(
    as_of: date = Query(default=DEFAULT_AS_OF),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    order_id: Optional[str] = Query(default=None),
    product_code: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    return get_daily(db, as_of=as_of, start_date=start_date, end_date=end_date, order_id=order_id, product_code=product_code)


@router.get("/monthly", response_model=list[MonthlyReadinessItem])
def readiness_monthly(
    as_of: date = Query(default=DEFAULT_AS_OF),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    order_id: Optional[str] = Query(default=None),
    product_code: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    return get_monthly(db, as_of=as_of, start_date=start_date, end_date=end_date, order_id=order_id, product_code=product_code)


@router.get("/orders", response_model=list[OrderReadinessItem])
def readiness_orders(
    as_of: date = Query(default=DEFAULT_AS_OF),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    order_id: Optional[str] = Query(default=None),
    product_code: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    return get_orders(db, as_of=as_of, start_date=start_date, end_date=end_date, order_id=order_id, product_code=product_code)


@router.get("/products", response_model=list[ProductReadinessItem])
def readiness_products(
    as_of: date = Query(default=DEFAULT_AS_OF),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    order_id: Optional[str] = Query(default=None),
    product_code: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    return get_products(db, as_of=as_of, start_date=start_date, end_date=end_date, order_id=order_id, product_code=product_code)


@router.get("/blockers", response_model=list[BlockerItem])
def readiness_blockers(
    as_of: date = Query(default=DEFAULT_AS_OF),
    start_date: Optional[date] = Query(default=None),
    end_date: Optional[date] = Query(default=None),
    order_id: Optional[str] = Query(default=None),
    product_code: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    return get_blockers(db, as_of=as_of, start_date=start_date, end_date=end_date, order_id=order_id, product_code=product_code)

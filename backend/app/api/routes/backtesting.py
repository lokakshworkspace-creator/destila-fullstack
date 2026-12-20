from datetime import date
from typing import Generator, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.schemas.backtesting import (
    AvailablePeriodsResponse,
    BacktestRunRequest,
    BacktestRunResponse,
    BacktestSummaryMetrics,
    CutoffInterval,
)
from app.services.backtesting.backtest_runner import get_backtest_run, run_backtest
from app.services.backtesting.historical_reconstructor import get_available_historical_periods

router = APIRouter(prefix="/api/backtesting", tags=["backtesting"])


def get_db() -> Generator[Session, None, None]:
    with SessionLocal() as session:
        yield session


@router.get("/available-periods", response_model=AvailablePeriodsResponse)
def backtesting_available_periods(db: Session = Depends(get_db)):
    return get_available_historical_periods(db)


@router.post("/run", response_model=BacktestRunResponse)
def backtesting_run(
    payload: BacktestRunRequest,
    limit: int = Query(default=200, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    try:
        full_res = run_backtest(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    paged_outcomes = full_res.order_outcomes[offset : offset + limit]
    return BacktestRunResponse(
        run_id=full_res.run_id,
        executed_at=full_res.executed_at,
        config=full_res.config,
        summary=full_res.summary,
        cutoffs=full_res.cutoffs,
        order_outcomes=paged_outcomes,
        total_order_outcomes=full_res.total_order_outcomes,
        limitations=full_res.limitations,
    )


@router.get("/summary", response_model=BacktestSummaryMetrics)
def backtesting_summary(
    start_date: date = Query(default=date(2026, 10, 5)),
    end_date: date = Query(default=date(2026, 12, 1)),
    evaluation_window_days: int = Query(default=30, ge=1, le=90),
    cutoff_interval: CutoffInterval = Query(default="monthly"),
    product_code: Optional[str] = Query(default=None),
    order_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    try:
        res = run_backtest(
            db,
            BacktestRunRequest(
                start_date=start_date,
                end_date=end_date,
                evaluation_window_days=evaluation_window_days,
                cutoff_interval=cutoff_interval,
                product_code=product_code,
                order_id=order_id,
            ),
        )
        return res.summary
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


@router.get("/runs/{run_id}", response_model=BacktestRunResponse)
def backtesting_run_detail(run_id: str):
    res = get_backtest_run(run_id)
    if res is None:
        raise HTTPException(status_code=404, detail=f"Backtest run '{run_id}' not found")
    return res

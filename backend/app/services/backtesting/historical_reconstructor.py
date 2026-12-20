from datetime import date, timedelta
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import InventorySnapshot, ProductionActual, ProductionPlan
from app.services.readiness_engine import evaluate_readiness

HISTORICAL_LIMITATIONS: list[str] = [
    "Sales orders lack a cancellation timestamp; orders with status='cancelled' are excluded across all historical cutoffs.",
    "Purchase orders store created_at and approved_at, but lack post-approval status transition history.",
    "Inventory snapshots are recorded weekly on Mondays (2026-10-05..2026-12-14) plus 2026-12-15; cutoffs before 2026-10-05 have no snapshot.",
    "Production actuals end on 2026-12-14; evaluation windows extending past 2026-12-14 have incomplete subsequent actuals.",
    "Low realized production does not prove the original PRS was wrong; priorities, schedules, and post-cutoff receipts also drive outcomes.",
]


def reconstruct_historical_readiness(
    session: Session,
    cutoff_date: date,
    window_start: date,
    window_end: date,
    order_id: Optional[str] = None,
    product_code: Optional[str] = None,
) -> dict:
    """
    Reconstruct historical readiness strictly as of `cutoff_date` for the
    planned production window `[window_start, window_end]` using Phase 2's
    `evaluate_readiness` with zero future leakage.
    """
    ctx = evaluate_readiness(
        session=session,
        as_of=cutoff_date,
        start_date=window_start,
        end_date=window_end,
        order_id=order_id,
        product_code=product_code,
    )

    warnings: list[str] = []
    if ctx["latest_snapshot_date"] is None:
        warnings.append(
            f"No inventory snapshot exists on or before {cutoff_date}; "
            "usable stock could not be reconstructed from snapshots."
        )
    if not ctx["lines"]:
        warnings.append(
            f"No eligible final production plan lines found in [{window_start}, {window_end}]."
        )

    ctx["warnings"] = warnings
    return ctx


def get_available_historical_periods(session: Session) -> dict:
    snap_dates = list(
        session.scalars(
            select(InventorySnapshot.snapshot_date)
            .distinct()
            .order_by(InventorySnapshot.snapshot_date.asc())
        ).all()
    )
    act_min, act_max = session.execute(
        select(func.min(ProductionActual.build_date), func.max(ProductionActual.build_date))
    ).one()

    plan_rows = session.execute(
        select(
            ProductionPlan.plan_version,
            ProductionPlan.plan_status,
            func.min(ProductionPlan.build_date),
            func.max(ProductionPlan.build_date),
            func.count(),
        )
        .where(ProductionPlan.plan_status == "final")
        .group_by(ProductionPlan.plan_version, ProductionPlan.plan_status)
        .order_by(ProductionPlan.plan_version.asc())
    ).all()

    final_versions = [
        {
            "plan_version": r[0],
            "plan_status": r[1],
            "min_build_date": r[2].isoformat(),
            "max_build_date": r[3].isoformat(),
            "line_count": r[4],
        }
        for r in plan_rows
    ]

    monthly_cutoffs = [
        d for d in (date(2026, 10, 5), date(2026, 11, 2), date(2026, 12, 1))
        if snap_dates and d >= snap_dates[0]
    ]
    weekly_cutoffs = [d for d in snap_dates if act_max is None or d <= act_max]

    return {
        "earliest_snapshot_date": snap_dates[0] if snap_dates else None,
        "latest_snapshot_date": snap_dates[-1] if snap_dates else None,
        "snapshot_dates": snap_dates,
        "actuals_min_date": act_min,
        "actuals_max_date": act_max,
        "final_plan_versions": final_versions,
        "recommended_cutoffs_monthly": monthly_cutoffs,
        "recommended_cutoffs_weekly": weekly_cutoffs,
        "limitations": HISTORICAL_LIMITATIONS,
    }


def generate_cutoff_dates(start_date: date, end_date: date, interval: str) -> list[date]:
    cutoffs: list[date] = []
    cur = start_date
    if interval == "weekly":
        while cur <= end_date:
            cutoffs.append(cur)
            cur += timedelta(days=7)
    else:
        while cur <= end_date:
            cutoffs.append(cur)
            # Advance to 1st of next month
            if cur.month == 12:
                cur = date(cur.year + 1, 1, 1)
            else:
                cur = date(cur.year, cur.month + 1, 1)
    return cutoffs

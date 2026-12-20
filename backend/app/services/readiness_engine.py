from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    BomItem,
    Customer,
    Product,
    ProductionActual,
    ProductionPlan,
    SalesOrder,
    SalesOrderLine,
)
from app.schemas.readiness import (
    BlockerItem,
    DailyReadinessItem,
    MonthlyReadinessItem,
    OrderReadinessItem,
    PlanLineReadiness,
    ProductReadinessItem,
    ReadinessOverviewResponse,
)
from app.services.material_availability import load_material_availability
from app.services.production_calculator import calculate_plan_line_readiness


DEFAULT_AS_OF = date(2026, 12, 15)

HISTORICAL_LIMITATION_NOTE = (
    "Historical as-of calculations filter inventory snapshots, receipts, quality checks, "
    "PO creations/approvals, and production actuals on or before `as_of`. "
    "Because the source dataset does not store a sales-order cancellation audit timestamp, "
    "cancelled sales orders (`status='cancelled'`) are treated as excluded across all dates."
)


def _compute_prs(buildable: int, planned: int) -> float:
    if planned <= 0:
        return 0.0
    return round(min(100.0, max(0.0, (buildable / planned) * 100.0)), 2)


def evaluate_readiness(
    session: Session,
    as_of: date = DEFAULT_AS_OF,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    order_id: Optional[str] = None,
    product_code: Optional[str] = None,
) -> dict:
    # 1. Load all production plan rows in date window
    plan_query = (
        select(
            ProductionPlan.plan_line_id,
            ProductionPlan.plan_version,
            ProductionPlan.plan_status,
            ProductionPlan.build_date,
            ProductionPlan.so_id,
            ProductionPlan.fg_code,
            ProductionPlan.planned_qty,
            SalesOrder.due_date,
            SalesOrder.status.label("so_status"),
            Customer.customer_id,
            Customer.name.label("customer_name"),
        )
        .join(SalesOrder, SalesOrder.so_id == ProductionPlan.so_id)
        .join(Customer, Customer.customer_id == SalesOrder.customer_id)
    )
    if start_date is not None:
        plan_query = plan_query.where(ProductionPlan.build_date >= start_date)
    if end_date is not None:
        plan_query = plan_query.where(ProductionPlan.build_date <= end_date)

    all_plan_rows = session.execute(plan_query).all()

    # Load SO line prices in bulk: (so_id, fg_code) -> unit_price
    sol_prices: dict[tuple[str, str], Decimal] = {
        (r.so_id, r.fg_code): r.unit_price
        for r in session.execute(
            select(SalesOrderLine.so_id, SalesOrderLine.fg_code, SalesOrderLine.unit_price)
        ).all()
    }

    eligible_rows: list[dict] = []
    excluded_draft_lines = 0
    excluded_cancelled_so_lines = 0
    cancelled_blockers: list[BlockerItem] = []

    for r in all_plan_rows:
        if r.plan_status != "final":
            excluded_draft_lines += 1
            continue
        if r.so_status == "cancelled":
            excluded_cancelled_so_lines += 1
            cancelled_blockers.append(
                BlockerItem(
                    blocker_type="cancelled_sales_order",
                    severity="Watch",
                    plan_line_id=r.plan_line_id,
                    so_id=r.so_id,
                    fg_code=r.fg_code,
                    relevant_date=r.build_date,
                    explanation=(
                        f"Plan line {r.plan_line_id} ({r.planned_qty} x {r.fg_code}) "
                        f"belongs to cancelled sales order {r.so_id} and is excluded from confirmed PRS."
                    ),
                )
            )
            continue

        eligible_rows.append(
            {
                "plan_line_id": r.plan_line_id,
                "plan_version": r.plan_version,
                "plan_status": r.plan_status,
                "build_date": r.build_date,
                "due_date": r.due_date,
                "so_id": r.so_id,
                "customer_id": r.customer_id,
                "customer_name": r.customer_name,
                "fg_code": r.fg_code,
                "planned_qty": r.planned_qty,
                "unit_price": sol_prices.get((r.so_id, r.fg_code)),
            }
        )

    # Deterministic allocation priority: build_date ASC, due_date ASC, so_id ASC, plan_line_id ASC
    eligible_rows.sort(
        key=lambda x: (x["build_date"], x["due_date"], x["so_id"], x["plan_line_id"])
    )

    # 2. Load products & BOMs in bulk
    product_names: dict[str, str] = {
        p.product_code: p.name
        for p in session.scalars(select(Product)).all()
    }
    bom_by_fg: dict[str, list[dict]] = defaultdict(list)
    for b in session.scalars(select(BomItem)).all():
        bom_by_fg[b.fg_code].append(
            {
                "rm_code": b.rm_code,
                "qty_per_fg": b.qty_per_fg,
                "bom_version": b.bom_version,
                "bom_status": b.bom_status,
            }
        )

    # 3. Aggregate production actuals up to `as_of` within the requested window
    act_query = select(
        ProductionActual.so_id,
        ProductionActual.fg_code,
        func.sum(ProductionActual.built_qty).label("built_sum"),
    ).where(ProductionActual.build_date <= as_of)
    if start_date is not None:
        act_query = act_query.where(ProductionActual.build_date >= start_date)
    if end_date is not None:
        act_query = act_query.where(ProductionActual.build_date <= end_date)
    act_query = act_query.group_by(ProductionActual.so_id, ProductionActual.fg_code)

    actuals_by_so_fg: dict[tuple[str, str], int] = {
        (r.so_id, r.fg_code): int(r.built_sum or 0)
        for r in session.execute(act_query).all()
    }

    # 4. Load material availability as of `as_of`
    availability = load_material_availability(session, as_of)

    # 5. Compute line-level readiness across all eligible lines (preserves consistent allocation)
    all_lines: list[PlanLineReadiness] = calculate_plan_line_readiness(
        as_of=as_of,
        sorted_plan_rows=eligible_rows,
        bom_by_fg=bom_by_fg,
        actuals_by_so_fg=actuals_by_so_fg,
        availability=availability,
        product_names=product_names,
    )

    due_dates = {r["so_id"]: r["due_date"] for r in eligible_rows}

    # 6. Apply optional order_id / product_code filters after allocation
    filtered_lines = all_lines
    if order_id is not None:
        filtered_lines = [l for l in filtered_lines if l.so_id == order_id]
        cancelled_blockers = [b for b in cancelled_blockers if b.so_id == order_id]
    if product_code is not None:
        filtered_lines = [l for l in filtered_lines if l.fg_code == product_code]
        cancelled_blockers = [b for b in cancelled_blockers if b.fg_code == product_code]

    return {
        "as_of": as_of,
        "start_date": start_date,
        "end_date": end_date,
        "latest_snapshot_date": availability.latest_snapshot_date,
        "lines": filtered_lines,
        "due_dates": due_dates,
        "excluded_draft_lines": excluded_draft_lines,
        "excluded_cancelled_so_lines": excluded_cancelled_so_lines,
        "cancelled_blockers": cancelled_blockers,
        "availability": availability,
        "product_names": product_names,
        "eligible_rows": eligible_rows,
        "bom_by_fg": bom_by_fg,
        "actuals_by_so_fg": actuals_by_so_fg,
    }


def get_overview(
    session: Session,
    as_of: date = DEFAULT_AS_OF,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    order_id: Optional[str] = None,
    product_code: Optional[str] = None,
) -> ReadinessOverviewResponse:
    ctx = evaluate_readiness(session, as_of, start_date, end_date, order_id, product_code)
    lines: list[PlanLineReadiness] = ctx["lines"]

    total_planned = sum(l.planned_qty for l in lines)
    total_completed = sum(l.completed_qty for l in lines)
    total_remaining = sum(l.remaining_qty for l in lines)
    total_buildable = sum(l.total_buildable_qty for l in lines)
    unbuildable = sum(l.unbuildable_qty for l in lines)
    blocked_lines = sum(1 for l in lines if l.is_blocked)

    planned_val = sum((l.planned_value for l in lines if l.planned_value is not None), Decimal("0.00"))
    buildable_val = sum((l.buildable_value for l in lines if l.buildable_value is not None), Decimal("0.00"))
    missing_price = sum(1 for l in lines if l.unit_price is None)

    return ReadinessOverviewResponse(
        as_of=as_of,
        start_date=start_date,
        end_date=end_date,
        latest_snapshot_date=ctx["latest_snapshot_date"],
        total_planned_qty=total_planned,
        total_completed_qty=total_completed,
        total_remaining_qty=total_remaining,
        total_buildable_qty=total_buildable,
        unbuildable_qty=unbuildable,
        prs=_compute_prs(total_buildable, total_planned),
        eligible_plan_lines=len(lines),
        blocked_plan_lines=blocked_lines,
        excluded_draft_lines=ctx["excluded_draft_lines"],
        excluded_cancelled_so_lines=ctx["excluded_cancelled_so_lines"],
        planned_value=planned_val,
        buildable_value=buildable_val,
        value_at_risk=planned_val - buildable_val,
        lines_missing_price=missing_price,
        historical_limitation_note=HISTORICAL_LIMITATION_NOTE,
    )


def get_daily(
    session: Session,
    as_of: date = DEFAULT_AS_OF,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    order_id: Optional[str] = None,
    product_code: Optional[str] = None,
) -> list[DailyReadinessItem]:
    ctx = evaluate_readiness(session, as_of, start_date, end_date, order_id, product_code)
    by_day: dict[date, list[PlanLineReadiness]] = defaultdict(list)
    for l in ctx["lines"]:
        by_day[l.build_date].append(l)

    items: list[DailyReadinessItem] = []
    for d in sorted(by_day):
        grp = by_day[d]
        planned = sum(l.planned_qty for l in grp)
        completed = sum(l.completed_qty for l in grp)
        remaining = sum(l.remaining_qty for l in grp)
        buildable = sum(l.total_buildable_qty for l in grp)
        unbuildable = sum(l.unbuildable_qty for l in grp)
        rm_short = sum(m.shortage_qty for l in grp for m in l.materials)
        p_val = sum((l.planned_value for l in grp if l.planned_value is not None), Decimal("0.00"))
        b_val = sum((l.buildable_value for l in grp if l.buildable_value is not None), Decimal("0.00"))
        items.append(
            DailyReadinessItem(
                build_date=d,
                planned_qty=planned,
                completed_qty=completed,
                remaining_qty=remaining,
                buildable_qty=buildable,
                unbuildable_qty=unbuildable,
                prs=_compute_prs(buildable, planned),
                total_rm_shortage_qty=rm_short,
                blocked_lines=sum(1 for l in grp if l.is_blocked),
                planned_value=p_val,
                buildable_value=b_val,
                value_at_risk=p_val - b_val,
            )
        )
    return items


def get_monthly(
    session: Session,
    as_of: date = DEFAULT_AS_OF,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    order_id: Optional[str] = None,
    product_code: Optional[str] = None,
) -> list[MonthlyReadinessItem]:
    ctx = evaluate_readiness(session, as_of, start_date, end_date, order_id, product_code)
    by_month: dict[str, list[PlanLineReadiness]] = defaultdict(list)
    for l in ctx["lines"]:
        by_month[l.build_date.strftime("%Y-%m")].append(l)

    items: list[MonthlyReadinessItem] = []
    for m in sorted(by_month):
        grp = by_month[m]
        planned = sum(l.planned_qty for l in grp)
        completed = sum(l.completed_qty for l in grp)
        remaining = sum(l.remaining_qty for l in grp)
        buildable = sum(l.total_buildable_qty for l in grp)
        unbuildable = sum(l.unbuildable_qty for l in grp)
        p_val = sum((l.planned_value for l in grp if l.planned_value is not None), Decimal("0.00"))
        b_val = sum((l.buildable_value for l in grp if l.buildable_value is not None), Decimal("0.00"))
        blocker_counts = Counter(b.blocker_type for l in grp for b in l.blockers)
        major = [f"{bt} ({cnt})" for bt, cnt in blocker_counts.most_common(5)]

        items.append(
            MonthlyReadinessItem(
                month=m,
                plan_versions=sorted({l.plan_version for l in grp}),
                planned_qty=planned,
                completed_qty=completed,
                remaining_qty=remaining,
                buildable_qty=buildable,
                unbuildable_qty=unbuildable,
                prs=_compute_prs(buildable, planned),
                blocked_lines=sum(1 for l in grp if l.is_blocked),
                planned_value=p_val,
                buildable_value=b_val,
                value_at_risk=p_val - b_val,
                major_blockers=major,
            )
        )
    return items


def get_orders(
    session: Session,
    as_of: date = DEFAULT_AS_OF,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    order_id: Optional[str] = None,
    product_code: Optional[str] = None,
) -> list[OrderReadinessItem]:
    ctx = evaluate_readiness(session, as_of, start_date, end_date, order_id, product_code)
    due_dates = ctx["due_dates"]
    by_order: dict[str, list[PlanLineReadiness]] = defaultdict(list)
    for l in ctx["lines"]:
        by_order[l.so_id].append(l)

    items: list[OrderReadinessItem] = []
    for so_id, grp in sorted(by_order.items(), key=lambda kv: (due_dates[kv[0]], kv[0])):
        planned = sum(l.planned_qty for l in grp)
        completed = sum(l.completed_qty for l in grp)
        remaining = sum(l.remaining_qty for l in grp)
        buildable = sum(l.total_buildable_qty for l in grp)
        unbuildable = sum(l.unbuildable_qty for l in grp)
        p_val = sum((l.planned_value for l in grp if l.planned_value is not None), Decimal("0.00"))
        b_val = sum((l.buildable_value for l in grp if l.buildable_value is not None), Decimal("0.00"))
        short_rms = sorted({m.rm_code for l in grp for m in l.materials if m.shortage_qty > 0})
        blocker_descs = list(dict.fromkeys(b.explanation for l in grp for b in l.blockers))

        items.append(
            OrderReadinessItem(
                so_id=so_id,
                customer_id=grp[0].customer_id,
                customer_name=grp[0].customer_name,
                due_date=due_dates[so_id],
                fg_codes=sorted({l.fg_code for l in grp}),
                planned_qty=planned,
                completed_qty=completed,
                remaining_qty=remaining,
                buildable_qty=buildable,
                unbuildable_qty=unbuildable,
                prs=_compute_prs(buildable, planned),
                planned_value=p_val,
                buildable_value=b_val,
                value_at_risk=p_val - b_val,
                shortage_rms=short_rms,
                blocker_descriptions=blocker_descs,
            )
        )
    return items


def get_products(
    session: Session,
    as_of: date = DEFAULT_AS_OF,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    order_id: Optional[str] = None,
    product_code: Optional[str] = None,
) -> list[ProductReadinessItem]:
    ctx = evaluate_readiness(session, as_of, start_date, end_date, order_id, product_code)
    by_fg: dict[str, list[PlanLineReadiness]] = defaultdict(list)
    for l in ctx["lines"]:
        by_fg[l.fg_code].append(l)

    items: list[ProductReadinessItem] = []
    for fg_code in sorted(by_fg):
        grp = by_fg[fg_code]
        planned = sum(l.planned_qty for l in grp)
        completed = sum(l.completed_qty for l in grp)
        remaining = sum(l.remaining_qty for l in grp)
        buildable = sum(l.total_buildable_qty for l in grp)
        unbuildable = sum(l.unbuildable_qty for l in grp)
        constraining = sorted({m.rm_code for l in grp for m in l.materials if m.shortage_qty > 0})

        items.append(
            ProductReadinessItem(
                fg_code=fg_code,
                fg_name=grp[0].fg_name,
                bom_status=grp[0].bom_status,
                planned_qty=planned,
                completed_qty=completed,
                remaining_qty=remaining,
                buildable_qty=buildable,
                unbuildable_qty=unbuildable,
                prs=_compute_prs(buildable, planned),
                constraining_rms=constraining,
            )
        )
    return items


def get_blockers(
    session: Session,
    as_of: date = DEFAULT_AS_OF,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    order_id: Optional[str] = None,
    product_code: Optional[str] = None,
) -> list[BlockerItem]:
    ctx = evaluate_readiness(session, as_of, start_date, end_date, order_id, product_code)
    blockers = [b for l in ctx["lines"] for b in l.blockers]
    blockers.extend(ctx["cancelled_blockers"])
    return blockers

from datetime import date
from decimal import Decimal
from typing import Optional

from app.schemas.chase import ChaseSeverity


def calculate_priority_score(
    as_of: date,
    earliest_build_date: date,
    blocker_type: str,
    days_overdue: int,
    completely_blocks_line: bool,
    affected_order_count: int,
    shortage_qty: Optional[int],
    required_qty: Optional[int],
    value_at_risk: Optional[Decimal],
) -> tuple[float, ChaseSeverity]:
    """
    Deterministic 0-100 priority score and Critical/Warning/Watch severity.

    Weights:
      - Production date proximity: 0-30 pts
      - Days overdue on PO:        0-25 pts
      - Line-block / order impact: 0-25 pts
      - Financial exposure:        0-20 pts (neutral 12 pts if value_at_risk is None)
    """
    # 1. Production date proximity (0-30)
    days_until_build = (earliest_build_date - as_of).days
    if days_until_build <= 0:
        prox_pts = 30
    elif days_until_build <= 7:
        prox_pts = 24
    elif days_until_build <= 14:
        prox_pts = 18
    elif days_until_build <= 30:
        prox_pts = 10
    else:
        prox_pts = 4

    # 2. Days overdue (0-25)
    if days_overdue >= 15:
        overdue_pts = 25
    elif days_overdue >= 7:
        overdue_pts = 18
    elif days_overdue >= 1:
        overdue_pts = 12
    else:
        overdue_pts = 0

    # 3. Line-block & shortage impact (0-25)
    order_bonus = min(5, max(0, affected_order_count))
    if completely_blocks_line:
        impact_pts = 20 + order_bonus
    else:
        ratio = 0.0
        if shortage_qty and required_qty and required_qty > 0:
            ratio = min(1.0, shortage_qty / required_qty)
        impact_pts = 10 + order_bonus + int(round(5 * ratio))

    # 4. Financial exposure (0-20); missing value never penalizes priority
    if value_at_risk is None:
        fin_pts = 12
    elif value_at_risk >= Decimal("1000000"):
        fin_pts = 20
    elif value_at_risk >= Decimal("250000"):
        fin_pts = 15
    elif value_at_risk >= Decimal("50000"):
        fin_pts = 10
    elif value_at_risk > Decimal("0"):
        fin_pts = 5
    else:
        fin_pts = 0

    score = float(min(100, max(0, prox_pts + overdue_pts + impact_pts + fin_pts)))

    # Severity classification
    if blocker_type == "within_lead_time":
        severity: ChaseSeverity = "Warning" if days_until_build <= 0 else "Watch"
    elif score >= 65.0 or days_overdue >= 7 or (
        blocker_type == "no_approved_bom" and days_until_build <= 14
    ):
        severity = "Critical"
    elif score >= 40.0:
        severity = "Warning"
    else:
        severity = "Watch"

    return round(score, 2), severity

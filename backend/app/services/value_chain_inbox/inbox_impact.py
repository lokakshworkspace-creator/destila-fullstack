from collections import Counter
from decimal import Decimal

from app.models import InboxWorkflowState, ValueChainInbox
from app.schemas.inbox import InboxSummaryResponse


def compute_inbox_summary(
    rows: list[ValueChainInbox],
    states_by_inbox_id: dict[int, InboxWorkflowState],
) -> InboxSummaryResponse:
    """
    Compute summary counts and deduplicated value-at-risk across inbox rows.
    Missing value_at_risk (NULL) is counted explicitly rather than coerced to 0.
    """
    status_counts: Counter[str] = Counter()
    severity_counts: Counter[str] = Counter()
    stage_counts: Counter[str] = Counter()

    high_priority = 0
    missing_vendor_or_po = 0
    missing_var = 0
    # Deduplicate value_at_risk by (so_id, fg_code, build_date) so multiple RM rows
    # for the same planned FG build do not inflate total financial exposure.
    seen_fg_build_risk: dict[tuple[str, str, object], Decimal] = {}

    for r in rows:
        st = states_by_inbox_id.get(r.id)
        wf_status = st.status if st else "Open"
        status_counts[wf_status] += 1
        severity_counts[r.severity] += 1
        stage_counts[r.stage] += 1

        if r.severity == "Critical" and wf_status not in ("Resolved", "Dismissed"):
            high_priority += 1
        if r.vendor is None or r.po_id is None:
            missing_vendor_or_po += 1
        if r.value_at_risk is None:
            missing_var += 1
        else:
            key = (r.so_id, r.fg_code, r.build_date)
            if key not in seen_fg_build_risk:
                seen_fg_build_risk[key] = r.value_at_risk

    return InboxSummaryResponse(
        total_records=len(rows),
        by_workflow_status=dict(status_counts),
        by_severity=dict(severity_counts),
        by_stage=dict(stage_counts),
        high_priority_count=high_priority,
        missing_vendor_or_po_count=missing_vendor_or_po,
        missing_value_at_risk_count=missing_var,
        total_known_value_at_risk=sum(seen_fg_build_risk.values(), Decimal("0.00")),
    )

from collections import defaultdict

from app.models import ValueChainInbox
from app.schemas.chase import ChaseRecommendation
from app.schemas.inbox import RelatedChaseSummary


def build_chase_lookup(
    recommendations: list[ChaseRecommendation],
) -> tuple[
    dict[str, list[ChaseRecommendation]],
    dict[tuple[str, str], list[ChaseRecommendation]],
    dict[str, list[ChaseRecommendation]],
]:
    """Index ChaseRecommendations by deterministic keys: po_id, (so_id, rm_code), and fg_code."""
    by_po: dict[str, list[ChaseRecommendation]] = defaultdict(list)
    by_so_rm: dict[tuple[str, str], list[ChaseRecommendation]] = defaultdict(list)
    by_fg_bom: dict[str, list[ChaseRecommendation]] = defaultdict(list)

    for rec in recommendations:
        if rec.po_id:
            by_po[rec.po_id].append(rec)
        if rec.material_code:
            for aff in rec.affected_orders:
                by_so_rm[(aff.so_id, rec.material_code)].append(rec)
        if rec.blocker_type in ("no_approved_bom", "bom_not_found") and rec.fg_code:
            by_fg_bom[rec.fg_code].append(rec)

    return by_po, by_so_rm, by_fg_bom


def match_inbox_to_chases(
    row: ValueChainInbox,
    by_po: dict[str, list[ChaseRecommendation]],
    by_so_rm: dict[tuple[str, str], list[ChaseRecommendation]],
    by_fg_bom: dict[str, list[ChaseRecommendation]],
) -> list[RelatedChaseSummary]:
    """
    Match an inbox row to Phase 3 ChaseRecommendations using strict identifiers
    (po_id, (so_id, rm_code), or fg_code for BOM blockers) without vague text matching.
    """
    matched: dict[str, ChaseRecommendation] = {}

    if row.po_id and row.po_id in by_po:
        for rec in by_po[row.po_id]:
            if rec.material_code is None or rec.material_code == row.rm_code:
                matched[rec.chase_id] = rec

    for rec in by_so_rm.get((row.so_id, row.rm_code), []):
        matched[rec.chase_id] = rec

    if row.stage == "BOM not approved":
        for rec in by_fg_bom.get(row.fg_code, []):
            matched[rec.chase_id] = rec

    ordered = sorted(matched.values(), key=lambda r: (-r.priority_score, r.chase_id))
    return [
        RelatedChaseSummary(
            chase_id=r.chase_id,
            blocker_type=r.blocker_type,
            severity=r.severity,
            priority_score=r.priority_score,
            status=r.status,
            po_id=r.po_id,
            recommended_action=r.recommended_action,
        )
        for r in ordered
    ]

from datetime import date, datetime
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text

from app.db import SessionLocal, engine
from app.main import app
from app.models import (
    ChaseRecommendationState,
    InboxWorkflowState,
    ValueChainInbox,
)
from app.schemas.inbox import InboxWorkflowUpdateRequest
from app.services.value_chain_inbox.inbox_impact import compute_inbox_summary
from app.services.value_chain_inbox.inbox_workflow import update_inbox_workflow


@pytest.fixture
def isolated_workflow_db():
    conn = engine.connect()
    trans = conn.begin()
    session = SessionLocal(bind=conn)
    try:
        yield session
    finally:
        session.close()
        trans.rollback()
        conn.close()


def test_inbox_summary_deduplicates_risk_and_preserves_nulls(isolated_workflow_db):
    rows = list(isolated_workflow_db.scalars(select(ValueChainInbox)).all())
    assert len(rows) == 518
    summary = compute_inbox_summary(rows, {})
    assert summary.total_records == 518
    assert summary.missing_vendor_or_po_count == 105
    assert summary.missing_value_at_risk_count == 12
    assert summary.high_priority_count == 90
    # Deduplicated value at risk must be less than naive sum across 518 RM rows
    naive_sum = sum((r.value_at_risk for r in rows if r.value_at_risk is not None), Decimal("0.00"))
    assert summary.total_known_value_at_risk < naive_sum


def test_workflow_persistence_invalid_transitions_and_independence(isolated_workflow_db):
    first_row = isolated_workflow_db.scalars(select(ValueChainInbox).limit(1)).first()
    assert first_row is not None
    orig_stage = first_row.stage
    orig_owner = first_row.owner

    # 1. Create workflow state
    wf1 = update_inbox_workflow(
        isolated_workflow_db,
        first_row.id,
        InboxWorkflowUpdateRequest(
            status="In Progress",
            assigned_owner="Rohan Mehta",
            internal_notes="Called supplier",
            updated_by="P08",
        ),
    )
    assert wf1.status == "In Progress"
    assert wf1.assigned_owner == "Rohan Mehta"

    # 2. Repeated update does not create duplicate workflow_state rows
    wf2 = update_inbox_workflow(
        isolated_workflow_db,
        first_row.id,
        InboxWorkflowUpdateRequest(status="Resolved"),
    )
    assert wf2.status == "Resolved"
    assert wf2.resolved_at is not None
    wf_cnt = isolated_workflow_db.scalar(
        select(func.count())
        .select_from(InboxWorkflowState)
        .where(InboxWorkflowState.inbox_id == first_row.id)
    )
    assert wf_cnt == 1

    # 3. Invalid transition: Resolved -> Waiting on Supplier is rejected
    with pytest.raises(ValueError, match="Invalid workflow transition"):
        update_inbox_workflow(
            isolated_workflow_db,
            first_row.id,
            InboxWorkflowUpdateRequest(status="Waiting on Supplier"),
        )

    # 4. Invalid owner rejected
    with pytest.raises(ValueError, match="Invalid assigned_owner"):
        update_inbox_workflow(
            isolated_workflow_db,
            first_row.id,
            InboxWorkflowUpdateRequest(assigned_owner="Fake Person"),
        )

    # 5. Original imported inbox record remains unchanged
    isolated_workflow_db.refresh(first_row)
    assert first_row.stage == orig_stage
    assert first_row.owner == orig_owner

    # 6. ChaseRecommendationState is untouched
    chase_cnt = isolated_workflow_db.scalar(
        select(func.count()).select_from(ChaseRecommendationState)
    )
    assert chase_cnt == 0


def test_inbox_api_endpoints_on_real_db():
    client = TestClient(app)

    sum_res = client.get("/api/inbox/summary")
    assert sum_res.status_code == 200
    assert sum_res.json()["total_records"] == 518

    owners_res = client.get("/api/inbox/owners")
    assert owners_res.status_code == 200
    assert len(owners_res.json()) == 18

    # Pagination & filtering
    list_res = client.get("/api/inbox?severity=Critical&limit=10&offset=0")
    assert list_res.status_code == 200
    body = list_res.json()
    assert body["total"] == 90
    assert len(body["items"]) == 10
    first_id = body["items"][0]["inbox_id"]

    # Search
    search_res = client.get("/api/inbox?search=SO-128&has_value_at_risk=false")
    assert search_res.status_code == 200
    assert search_res.json()["total"] == 12

    # Detail view & related chase matching
    detail_res = client.get(f"/api/inbox/{first_id}")
    assert detail_res.status_code == 200
    assert detail_res.json()["inbox_id"] == first_id

    # Missing ID -> 404
    assert client.get("/api/inbox/999999").status_code == 404

# Value Chain Inbox Guide (`VALUE_CHAIN_INBOX_GUIDE.md`)

## 1. Source Inbox Structure (`value_chain_inbox`)
- **518 imported rows** (`value_chain_inbox.csv`), preserved as an immutable source of truth.
- **7 Stages:** `Received, short` (181), `PO raised (with supplier)` (132), `PO not raised` (77), `PO awaiting approval` (46), `Partly received` (41), `BOM not approved` (28), `In quality check` (13).
- **Missing References:** 105 rows have `vendor = NULL` and `po_id = NULL` (`PO not raised` + `BOM not approved`); 12 rows (`SO-128` / `CH-60-BB`) have `value_at_risk = NULL`. Both are preserved and displayed as `Unavailable` (never coerced to `0`).

## 2. Separate Workflow State (`inbox_workflow_states`)
- Managed via Alembic migration `513fd9234758_add_inbox_workflow_states.py`.
- Linked 1:1 to `value_chain_inbox.id` (`ON DELETE CASCADE`, unique `inbox_id`).
- **Statuses:** `Open`, `In Progress`, `Waiting on Supplier`, `Waiting on Internal Team`, `Resolved`, `Dismissed`.
- **Transition Rules:** Active statuses can transition freely; `Resolved` may reopen to `Open` or `In Progress`; `Dismissed` may reopen to `Open`. Invalid transitions return HTTP `422`.
- **Owner Assignment:** Validated against existing `people.name` records (`GET /api/inbox/owners`).

## 3. Chase Recommendation Matching & Impact
- Deterministic identifier matching (`inbox_matching.py`): matches by `po_id` (and `rm_code`), `(so_id, rm_code)` across `affected_orders`, or `fg_code` for `BOM not approved`.
- Workflow states between Inbox and Chase List remain **independent** (resolving an inbox issue does not resolve its chase recommendation).
- Summary `total_known_value_at_risk` deduplicates `value_at_risk` by `(so_id, fg_code, build_date)` so multiple RM rows for the same planned FG build do not inflate total exposure.

## 4. API Endpoints
- `GET /api/inbox/summary`
- `GET /api/inbox/owners`
- `GET /api/inbox` (search, filters, sorting, pagination)
- `GET /api/inbox/{inbox_id}`
- `PATCH /api/inbox/{inbox_id}/workflow`

## 5. Known Limitations
- 12 rows in `value_chain_inbox` reference cancelled sales orders (`SO-113`, etc.); these are surfaced via `data_quality_warnings` in the detail view.
- `value_chain_inbox.csv` is a point-in-time export (`2026-12-15`) and does not carry historical snapshots.

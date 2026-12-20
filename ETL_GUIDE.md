# ETL & Migration Guide — Destila Phase 1

## 1. Architecture
The ETL pipeline lives in `backend/app/data/`:
- `cleaning.py` — Explicit type parsers (`parse_int`, `parse_decimal`, `parse_date`, `parse_datetime`, `clean_str`) that preserve `NULL` for empty values and raise `ValueError` on malformed data.
- `validator.py` — Strict CSV header validation (`EXPECTED_HEADERS`), FK membership checks, and `ValidationIssue` / `FileImportStats` structures.
- `importer.py` — Transactional, idempotent PostgreSQL importer (`INSERT ... ON CONFLICT DO UPDATE`) importing all 15 CSV files in dependency order, logging issues to `etl_data_quality_issues`.
- `report.py` — Generates `reports/import_report.json` and `reports/import_report.md`.

## 2. Data Validation Rules
1. **Header validation:** Every CSV must match its exact expected header list before any rows are inserted.
2. **No silent deletion:** All 2,164 `purchase_order_lines` rows (including 5 exact duplicates, flagged `is_duplicate=True`) and all 325 `production_actuals` rows (including 39 repeated `(build_date, so_id, fg_code)` groups) are preserved.
3. **Null preservation:** Empty strings in nullable columns (`approved_at`, `gate_date`, `inventory_snapshots.so_id`, `value_at_risk`, `vendor`, `po_id`) are stored as SQL `NULL`, never replaced with `0` or synthetic defaults.
4. **Warning vs. Rejection:** Documented anomalies (e.g., `gate_date > grn_date`, `qty_received > qty`, cancelled SOs in plan/inbox, pending BOMs, uninspected recent receipts) are imported with warnings rather than rejected. Only unparseable/corrupt rows are rejected, and structural/DB errors roll back the entire transaction.

## 3. Database Migration Commands
Run inside the `backend` container (or with `DATABASE_URL` set):

```bash
# Apply all migrations
docker compose exec backend alembic upgrade head

# Check current migration revision
docker compose exec backend alembic current

# Generate a new migration after model changes
docker compose exec backend alembic revision --autogenerate -m "describe_change"
```

## 4. CSV Import Commands
Run the idempotent import pipeline (reads `/data` mounted read-only from `./Destila_FullStack_Takehome/data`):

```bash
docker compose exec backend python -m app.data.importer
```

Generated reports are written to `./reports/import_report.json` and `./reports/import_report.md`.

## 5. Automated Tests
Run the `pytest` suite inside `backend`:

```bash
docker compose exec backend pytest -v
```

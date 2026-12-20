# Database Schema — Destila Phase 1

PostgreSQL 16 schema managed via Alembic migrations and SQLAlchemy 2.0 ORM models (`backend/app/models.py`).

## 1. Tables & Relationships

### Core Master Tables
- **`customers`** — PK: `customer_id` (`VARCHAR(32)`). Columns: `name`, `segment`, `source_row_number`.
- **`vendors`** — PK: `vendor_id` (`VARCHAR(32)`). Columns: `name`, `country`, `lane`, `source_row_number`.
- **`people`** — PK: `person_id` (`VARCHAR(32)`). Columns: `name`, `department`, `role`, `source_row_number`.
- **`products`** — PK: `product_code` (`VARCHAR(64)`). Columns: `name`, `type` (`FG` / `RM`), `category`, `uom`, `source_row_number`.
- **`bom`** — Composite PK: `(fg_code, rm_code, bom_version)`. FKs: `fg_code -> products.product_code`, `rm_code -> products.product_code`. Columns: `qty_per_fg`, `bom_status` (`approved` / `pending`), `source_row_number`.

### Sales & Production Tables
- **`sales_orders`** — PK: `so_id` (`VARCHAR(32)`). FKs: `customer_id -> customers.customer_id`, `salesperson_id -> people.person_id`. Columns: `created_at`, `due_date`, `status` (`confirmed` / `cancelled`), `source_row_number`.
- **`sales_order_lines`** — PK: `so_line_id` (`VARCHAR(64)`). FKs: `so_id -> sales_orders.so_id`, `fg_code -> products.product_code`. Columns: `qty`, `unit_price` (`NUMERIC(12,2)`), `source_row_number`.
- **`production_plan`** — PK: `plan_line_id` (`VARCHAR(32)`). FKs: `so_id -> sales_orders.so_id`, `fg_code -> products.product_code`. Columns: `plan_version`, `plan_status` (`final` / `draft`), `build_date`, `planned_qty`, `source_row_number`.
- **`production_actuals`** — Surrogate PK: `id` (`SERIAL`). FKs: `so_id -> sales_orders.so_id`, `fg_code -> products.product_code`. Unique key: `source_row_number`. Columns: `build_date`, `built_qty`, `source_row_number`.
  - *Why surrogate PK:* `(build_date, so_id, fg_code)` repeats 39 times for legitimate multi-batch/shift builds on the same day. All 325 rows are preserved.

### Procurement, Receiving, Quality & Inventory Tables
- **`purchase_orders`** — PK: `po_id` (`VARCHAR(32)`). FKs: `vendor_id -> vendors.vendor_id`, `buyer_id -> people.person_id`, `so_id -> sales_orders.so_id`. Columns: `created_at`, `approved_at` (nullable), `currency`, `status` (`approved` / `draft`), `source_row_number`.
- **`purchase_order_lines`** — Surrogate PK: `id` (`SERIAL`). FKs: `po_id -> purchase_orders.po_id`, `rm_code -> products.product_code`. Unique key: `source_row_number`. Indexed non-unique: `po_line_id`. Columns: `qty`, `unit_price`, `promised_date`, `qty_received`, `is_duplicate` (`BOOLEAN`), `source_row_number`.
  - *Duplicate identifier handling:* `purchase_order_lines.csv` has 2,164 rows but 2,159 unique `po_line_id`s (5 exact duplicate rows appended at rows 2161–2165). All 2,164 rows are preserved; the 5 redundant copies are flagged with `is_duplicate = true`.
- **`receipts`** — PK: `receipt_id` (`VARCHAR(32)`). Indexed `po_line_id` (validated against `purchase_order_lines.po_line_id` by ETL; no DB-level FK because `po_line_id` is non-unique in `purchase_order_lines`). Columns: `gate_date` (nullable), `grn_date`, `qty`, `source_row_number`.
- **`quality_checks`** — PK/FK: `receipt_id -> receipts.receipt_id`. FK: `checked_by -> people.person_id`. Columns: `checked_at`, `qty_passed`, `qty_rejected`, `source_row_number`.
- **`inventory_snapshots`** — Surrogate PK: `id` (`SERIAL`). FKs: `rm_code -> products.product_code`, `so_id -> sales_orders.so_id` (nullable). Unique functional index: `(snapshot_date, rm_code, COALESCE(so_id, ''))`. Columns: `snapshot_date`, `qty_usable`, `source_row_number`.

### Bonus & ETL Audit Tables
- **`value_chain_inbox`** — Surrogate PK: `id` (`SERIAL`). Unique constraint: `(so_id, fg_code, build_date, rm_code)`. FKs: `so_id -> sales_orders.so_id`, `fg_code -> products.product_code`, `rm_code -> products.product_code`. Preserves nullable `value_at_risk`, `vendor`, `po_id`.
- **`etl_import_runs`** — Tracks each ETL execution (`started_at`, `finished_at`, `status`, `total_files`, `summary_json`).
- **`etl_data_quality_issues`** — Stores row-level data-quality warnings linked to `etl_import_runs.id`.

## 2. Known Limitations & Unresolved Data-Quality Issues
- `receipts.po_line_id` is enforced at the ETL/test layer rather than as a PostgreSQL FK constraint because `purchase_order_lines.po_line_id` has 5 exact duplicate rows in source data.
- Cancelled sales orders (`SO-113` in `production_plan`, 12 rows in `value_chain_inbox`) and pending BOMs (`CH-90-BC`, `HB-4B-BR`) are preserved as-is for downstream Phase 2 scoring visibility.
- 5 raw materials (`RM-BKP-60`, `RM-MTB-75`, `RM-ICH-0001`, `RM-GLS-90CV`, `RM-BUR-BR`) have no rows in `inventory_snapshots.csv`.
- `receipts.csv` (2,196 rows) and `quality_checks.csv` (2,172 rows) differ from the HTML specification counts (2,205 and 2,181); actual CSV counts are treated as ground truth.

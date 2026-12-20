# Data Notes — Destila Phase 0 Audit

All observations below are derived directly from inspecting `Destila_FullStack_Takehome/data/tables/*.csv` and `Destila_FullStack_Takehome/data/bonus/value_chain_inbox.csv`. Source CSV files are **not modified**; all anomalies are preserved and handled visibly during ingestion/scoring.

---

## 1. Duplicate Purchase Order Line Identifiers (`purchase_order_lines.csv`)
- **Finding:** `purchase_order_lines.csv` contains **2,164 rows** but only **2,159 unique `po_line_id` values**. Five `po_line_id`s appear twice:
  - `PO-4266-1` (rows 355 & 2161)
  - `PO-4250-1` (rows 330 & 2162)
  - `PO-4184-1` (rows 243 & 2163)
  - `PO-4258-1` (rows 343 & 2164)
  - `PO-4206-1` (rows 273 & 2165)
- **Evidence:** All 5 pairs are **100% identical** across every column (`po_id`, `rm_code`, `qty`, `unit_price`, `promised_date`, `qty_received`), appended at the end of the file (rows 2161–2165). Furthermore, `qty_received == sum(receipts.qty)` holds for all lines, proving these are genuine duplicate records rather than split lines.
- **Proposed Handling:** Deduplicate exact-duplicate `po_line_id` rows at ingestion while logging a `data_quality_issues` audit record (count = 5) so the UI/diagnostics can surface it.

## 2. Repeated `(build_date, so_id, fg_code)` in `production_actuals.csv`
- **Finding:** Out of 325 rows in `production_actuals.csv`, **39 `(build_date, so_id, fg_code)` combinations** appear multiple times:
  - **35 combinations** have different `built_qty` values (e.g., `2026-10-15 | SO-101 | CH-60-BB` has 8 rows: `50, 50, 150, 100, 150, 150, 200, 80`, summing to `930` against `1200` planned/ordered).
  - **4 combinations** happen to have equal `built_qty` values (`2026-10-22 | SO-107 | CH-60-BB`: `50, 50`; `2026-11-23 | SO-119 | CH-90-AS`: `30, 30`; `2026-11-24 | SO-136 | CH-75-AB`: `10, 10`; `2026-12-14 | SO-155 | CH-90-AS`: `100, 100`).
- **Evidence:** Summing `built_qty` per `(so_id, fg_code)` stays within `sales_order_lines.qty` and `production_plan.planned_qty` (e.g. `SO-107 | CH-60-BB` sums to 400 vs 500 planned/ordered). These represent **legitimate multiple production batches/shifts on the same day**, not duplicate records.
- **Proposed Handling:** Assign a surrogate primary key (`id SERIAL PRIMARY KEY`) in PostgreSQL and **aggregate (`SUM(built_qty)`)** by `(build_date, so_id, fg_code)` when comparing actuals against plan. Do **not** drop repeated rows.

## 3. Missing & Inverted Receipt Dates (`receipts.csv`)
- **Finding:**
  - **346 of 2,196 receipts** have an empty `gate_date`.
  - **6 receipts** have `gate_date > grn_date` (e.g., `GRN-00708`: `gate_date=2026-10-16`, `grn_date=2026-10-15`; `GRN-01236`: `2026-10-07` vs `2026-10-06`; `GRN-01350`: `2026-10-10` vs `2026-10-09`).
- **Proposed Handling:** Allow `gate_date` to be `NULL`. For lead-time calculations, fall back to `grn_date` when `gate_date` is null, and flag the 6 `gate_date > grn_date` rows in data-quality diagnostics without silently overwriting them.

## 4. Uninspected Recent Receipts (`quality_checks.csv`)
- **Finding:** **24 receipts** (all with `grn_date` between `2026-12-12` and `2026-12-14`) have no corresponding row in `quality_checks.csv`.
- **Evidence:** Reference date is `2026-12-15`; these are recently received deliveries awaiting IQC. For all 2,172 inspected receipts, `qty_passed + qty_rejected == receipt.qty` and `checked_at >= grn_date` hold with 0 exceptions.
- **Proposed Handling:** Treat receipts without a `quality_checks` row as **in-IQC (not yet usable)** as of `2026-12-15` (and for any `as_of_date`, filter `checked_at <= as_of_date`).

## 5. Minor Over-Receipts on PO Lines (`purchase_order_lines.csv`)
- **Finding:** **7 PO lines** have `qty_received == qty + 1` (each over-received by exactly 1 unit: `PO-4421-1`, `PO-4529-2`, `PO-4650-1`, `PO-4678-1`, `PO-4853-3`, `PO-5042-1`, `PO-5115-1`).
- **Proposed Handling:** Preserve exact quantities; cap fulfillment credit at `qty` where needed while surfacing over-receipts in diagnostics.

## 6. Cancelled Sales Orders in Plan & Inbox (`sales_orders.csv`, `production_plan.csv`, `value_chain_inbox.csv`)
- **Finding:** 5 sales orders have `status = 'cancelled'` (`SO-113`, `SO-164`, `SO-175`, `SO-199`, `SO-208`).
  - `SO-113` still has **3 plan lines** (`PL-00823`, `PL-00824`, `PL-00825`) in `2026-12 final` (2026-12-28..30, 100 qty each).
  - Cancelled SOs account for **12 rows** in `value_chain_inbox.csv`.
- **Proposed Handling:** Keep rows in the database, but clearly flag/filter cancelled SOs in readiness scoring and inbox views so teams do not chase materials for cancelled orders.

## 7. Pending BOMs Used in Production Plan (`bom.csv`, `production_plan.csv`)
- **Finding:** 2 finished goods (`CH-90-BC`, `HB-4B-BR`, 32 BOM rows) have `bom_status = 'pending'`, yet **7 plan lines** in `production_plan.csv` schedule them.
- **Proposed Handling:** Surface `bom_status = 'pending'` explicitly as a readiness blocker (aligned with the `BOM not approved` stage in `value_chain_inbox.csv`).

## 8. Inventory Snapshot Gaps (`inventory_snapshots.csv`)
- **Finding:**
  - `so_id` is `NULL` on **120 rows** (representing free/unallocated stock across the 12 snapshot dates).
  - **5 raw materials** in `products.csv` (`RM-BKP-60`, `RM-MTB-75`, `RM-ICH-0001`, `RM-GLS-90CV`, `RM-BUR-BR`) have **0 rows** in `inventory_snapshots.csv`.
- **Proposed Handling:** Treat `so_id IS NULL` as unallocated/free stock; treat missing RM snapshots as `0` known usable stock while flagging "no stock record" visibly.

## 9. Value Chain Inbox Nulls (`data/bonus/value_chain_inbox.csv`)
- **Finding:**
  - `vendor` and `po_id` are `NULL` on **105 rows** — exactly the `PO not raised` (77) and `BOM not approved` (28) stages, where no PO exists yet.
  - `value_at_risk` is `NULL` on **12 rows** — all for `SO-128`, `CH-60-BB`, stage `PO not raised`.
- **Proposed Handling:** Preserve `NULL` values; display `Unassigned / No PO` for missing vendor/PO and `Unknown` (excluded from numeric sum, counted in missing-data badge) for null `value_at_risk`.

## 10. Minor Row-Count Variance vs. Requirements HTML
- **Finding:** `receipts.csv` has **2,196** rows (requirements HTML mentions 2,205) and `quality_checks.csv` has **2,172** rows (HTML mentions 2,181).
- **Proposed Handling:** Use actual CSV row counts as ground truth.

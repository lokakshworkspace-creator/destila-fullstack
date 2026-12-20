# Plan Readiness Score (PRS) Engine — Technical Design (`PRS_ENGINE.md`)

## 1. Core PRS Formula

$$\text{PRS} = \min\left(100.0,\; \max\left(0.0,\; \frac{\text{Total Buildable FG Quantity}}{\text{Total Planned FG Quantity}} \times 100\right)\right)$$

- Returns `0.0` when `Total Planned FG Quantity == 0`.
- **Supplier reliability is never used as an arbitrary multiplier** on the final PRS. Historical vendor on-time/delay metrics are computed separately in `supplier_analytics.py` using only receipts and POs dated `<= as_of`.

## 2. Production Plan Eligibility

- **Eligible:** `plan_status == 'final'` (`2026-10 final`, `2026-11 final`, `2026-12 final`) AND `sales_orders.status != 'cancelled'`.
- **Excluded from confirmed PRS:**
  - `plan_status == 'draft'` (`2027-01 draft v1`, 225 lines) — counted in `excluded_draft_lines`.
  - `sales_orders.status == 'cancelled'` (e.g. `SO-113` has 3 lines in `2026-12 final`) — counted in `excluded_cancelled_so_lines` and surfaced as `cancelled_sales_order` blockers.
- Each final plan version covers a distinct calendar month, preventing double-counting across versions.

## 3. Production Actuals Handling

- `production_actuals` preserves all 325 rows (including 39 repeated `(build_date, so_id, fg_code)` multi-batch/shift groups).
- For a requested window `[start_date, end_date]` and cutoff `as_of`, completed production per `(so_id, fg_code)` is `SUM(built_qty)` where `build_date <= as_of`.
- `completed_qty` is attributed chronologically across the `(so_id, fg_code)`'s eligible plan lines (capped at `planned_qty` per line).
- `remaining_qty = max(0, planned_qty - completed_qty)` represents units still requiring raw materials.
- `total_buildable_qty = min(planned_qty, completed_qty + remaining_buildable_qty)` ensures already-built units are never counted twice.

## 4. BOM & Material Requirement Calculation

- Only `bom_status == 'approved'` lines are treated as confirmed material requirements:
  $$\text{Required RM Qty} = \text{Remaining FG Qty} \times \text{qty\_per\_fg}$$
- If a finished good has `bom_status == 'pending'` (e.g., `CH-90-BC`, `HB-4B-BR`) or no BOM rows, `remaining_buildable_qty = 0` and a `no_approved_bom` or `bom_not_found` blocker is emitted.

## 5. Material Availability (`as_of`)

1. **Inventory Snapshots:** Selects `latest_snapshot_date = MAX(snapshot_date) <= as_of`.
   - `so_id IS NOT NULL`: Order-reserved usable stock (usable only by that `so_id`).
   - `so_id IS NULL`: Free/unallocated usable stock.
   - RMs with no snapshot record on `latest_snapshot_date` are flagged `inventory_known = False` (`inventory_snapshot_missing` blocker).
2. **Receipts & Quality Checks (No Double Counting):**
   - Quality checks with `checked_at.date() <= latest_snapshot_date` are already reflected in the snapshot and are **not** added again.
   - Only `approved` PO receipts with `checked_at.date() > latest_snapshot_date` and `checked_at.date() <= as_of` add `qty_passed` to order-reserved usable stock.
   - Receipts with `grn_date <= as_of` and no QC record `<= as_of` are treated as **pending IQC** (not usable; `quality_inspection_pending` blocker).
   - Rejected quantities (`qty_rejected`) are never usable (`quality_inspection_failed` blocker when a shortage remains).
3. **Purchase Orders:**
   - Duplicate `purchase_order_lines` (`is_duplicate = True`) are excluded.
   - Only POs with `created_at.date() <= as_of` and `status == 'approved'` (with `approved_at is None or approved_at.date() <= as_of`) are treated as confirmed incoming POs; `draft` POs are excluded from confirmed supply and surfaced as `po_awaiting_approval`.

## 6. Deterministic Material Allocation & Buildable Qty

- Eligible plan lines are sorted deterministically by:
  `(build_date ASC, sales_orders.due_date ASC, so_id ASC, plan_line_id ASC)`.
- For each line, `remaining_buildable_qty = MIN(remaining_qty, floor(avail_rm / qty_per_fg) for all approved BOM RMs)`.
- Only `remaining_buildable_qty * qty_per_fg` is consumed from the reserved-then-free stock pools, preventing bottlenecked lines from starving downstream orders of non-bottleneck parts and preventing double-counting.

## 7. Financial Exposure

- Calculated separately from quantity PRS using `sales_order_lines.unit_price` matched by `(so_id, fg_code)`:
  - `planned_value = SUM(planned_qty * unit_price)`
  - `buildable_value = SUM(total_buildable_qty * unit_price)`
  - `value_at_risk = planned_value - buildable_value`
- Plan lines without a matching `sales_order_lines` price (4 lines in source data) are counted in `lines_missing_price` without fabricating prices.

## 8. Known Historical `as_of` Limitations

- `sales_orders` does not include a cancellation timestamp; therefore `status = 'cancelled'` orders are excluded across all `as_of` dates.
- `purchase_orders` has `created_at` and `approved_at`, but does not track historical status transitions beyond approval.

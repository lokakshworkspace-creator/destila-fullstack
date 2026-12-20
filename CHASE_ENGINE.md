# Chase Recommendation Engine — Technical Design (`CHASE_ENGINE.md`)

## 1. Overview
The Chase Recommendation Engine (`backend/app/services/chase_*.py`) converts Plan Readiness Score (PRS) blockers from `readiness_engine.evaluate_readiness()` into consolidated, prioritized, and actionable procurement/NPD/quality follow-up recommendations. It reuses the PRS engine directly without duplicating readiness math.

## 2. Supported Blocker Types & Recommendation Rules

| Blocker Type | Trigger Condition | Recommended Action |
|---|---|---|
| `no_po_raised` | RM shortage with no PO covering `(so_id, rm_code)` | Raise a purchase order for the missing RM |
| `po_awaiting_approval` | PO exists in `draft` status (`approved_at` null or `> as_of`) | Obtain approval for draft PO (with vendor & buyer) |
| `supplier_delivery_overdue` | Approved PO with `open_qty > 0` and `promised_date < as_of` | Escalate overdue PO with supplier & buyer |
| `partial_receipt` | Approved PO with `0 < received_as_of < ordered_qty` and `open_qty > 0` | Follow up on balance quantity dispatch |
| `quality_inspection_pending` | Receipt `grn_date <= as_of` with no `quality_checks` `<= as_of` | Expedite pending IQC inspection with Quality team |
| `quality_inspection_failed` | `quality_checks.qty_rejected > 0` leaving a shortage | Initiate quality investigation & replacement |
| `no_approved_bom` / `bom_not_found` | FG BOM is `pending` or missing | Follow up with NPD/Design team for BOM approval |
| `within_lead_time` | Approved PO with `open_qty > 0` and `promised_date >= as_of` | Monitor PO ahead of promised delivery date (`Watch`) |
| `inventory_snapshot_missing` | RM has no snapshot record on `latest_snapshot_date` | Verify physical stock count with Stores |
| `raw_material_shortage` | Residual shortage not covered by the specific cases above | Review material shortage and procurement coverage |

Cancelled sales orders (`cancelled_sales_order`) are excluded from confirmed PRS and do not generate procurement chases.

## 3. Priority Score Formula (0–100) & Severity Thresholds

$$\text{Priority Score} = \text{Proximity (0–30)} + \text{Overdue (0–25)} + \text{Impact (0–25)} + \text{Financial (0–20)}$$

1. **Production Date Proximity (0–30 pts):** `<= 0d` → 30, `1–7d` → 24, `8–14d` → 18, `15–30d` → 10, `> 30d` → 4.
2. **Days Overdue on PO (0–25 pts):** `>= 15d` → 25, `7–14d` → 18, `1–6d` → 12, `0d` → 0.
3. **Line-Block & Order Impact (0–25 pts):** Full line block (`total_buildable_qty == 0`) → `20 + min(5, affected_order_count)`; partial block → `10 + min(5, affected_order_count) + round(5 * shortage_ratio)`.
4. **Financial Exposure (0–20 pts):** `>= ₹1M` → 20, `>= ₹250K` → 15, `>= ₹50K` → 10, `> ₹0` → 5. **Missing financial values (`value_at_risk is None`) receive a neutral 12 pts** so missing prices never penalize critical shortages.

**Severity Thresholds:**
- `within_lead_time`: `Watch` (`Warning` if `build_date <= as_of`).
- `Critical`: `priority_score >= 65`, or `days_overdue >= 7`, or `no_approved_bom` within 14 days.
- `Warning`: `40 <= priority_score < 65`.
- `Watch`: `priority_score < 40`.

## 4. Grouping Strategy & Stable `chase_id`

Line-level blockers are consolidated using deterministic canonical keys:
- **PO-backed blockers:** `("PO", blocker_type, po_id, po_line_id, vendor_id)`
- **BOM blockers:** `("BOM", blocker_type, fg_code)`
- **Unraised / RM-level blockers:** `("RM", blocker_type, rm_code)`

`chase_id = "CHS-" + sha256(key)[:16]`, ensuring identical IDs across regenerations. Each consolidated recommendation preserves `affected_orders` for full drill-down to `so_id` and `plan_line_id` without double-counting plan lines.

## 5. Status Lifecycle & Persistence

User-managed statuses (`Open`, `In Progress`, `Resolved`, `Dismissed`) are stored in `chase_recommendation_states` (Alembic revision `cd16f3a0fbd8`) keyed by `chase_id`. Dynamic recommendation generation merges saved states without overwriting user updates.

## 6. Historical `as_of` Cutoff & Limitations

All recommendations inherit the `as_of` cutoff from `readiness_engine.evaluate_readiness()` (filtering snapshots, receipts, quality checks, PO creations/approvals, and actuals `<= as_of`). As documented in `PRS_ENGINE.md`, `sales_orders` lacks a cancellation timestamp and `purchase_orders` lacks post-approval status transition history.

## 7. Example Output from Actual Imported Data (`as_of = 2026-12-15`)

- **Total Recommendations:** `264` (`Critical`: 157, `Warning`: 103, `Watch`: 4)
- **Top Example (`CHS-00d48be4367a0f8b`):**
  - **Blocker:** `supplier_delivery_overdue` (`Critical`, score `96.0`)
  - **Material:** `RM-BKP-60` (Back panel 60cm) | **PO:** `PO-4849` (`PO-4849-2`) | **Vendor:** `Ujjwal Steel Strips` (`V24`) | **Buyer:** `Arjun Bhatia` (`P10`)
  - **Overdue:** `55` days (promised `2026-10-21`), `120` open units (`180/300` received), `300` FG units at risk (`₹2,482,602.00`) across `PL-00565`, `PL-00566` (`SO-172`).
  - **Action:** *"Escalate overdue PO PO-4849 with Ujjwal Steel Strips (Buyer: Arjun Bhatia) for immediate dispatch."*

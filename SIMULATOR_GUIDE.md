# What-if Simulator Guide — Destila (`SIMULATOR_GUIDE.md`)

## 1. Architecture
The What-if Simulator (`backend/app/services/scenario_*.py`) is a stateless, isolated scenario engine that reuses the Phase 2 PRS engine (`evaluate_readiness` + `calculate_plan_line_readiness`) without duplicating formulas or mutating any database tables.

- `scenario_inputs.py` — Validates all scenario inputs against real database entities (`products`, `purchase_order_lines`, `sales_orders`, `vendors`) and serves selector options.
- `scenario_calculator.py` — Deep-copies `MaterialAvailabilityState` and applies hypothetical changes in memory while preventing double-counting and enforcing `as_of` cutoffs and explicit QC assumptions.
- `scenario_comparison.py` — Computes baseline vs. scenario PRS, buildable/blocked quantities, financial exposure, improved/worsened/unchanged orders, and material pool deltas.
- `scenario_engine.py` — Orchestrates validation, baseline evaluation, scenario calculation, and comparison.

## 2. Supported Scenario Actions

| Action Type | Description | Key Rules & Assumptions |
|---|---|---|
| `expedite_po` | Move a PO line's `promised_date` earlier (`new_date <= original promised_date`) | Adds `open_qty` to `reserved_stock[(so_id, rm_code)]` only if `new_date <= as_of` and `assume_qc_passed=True`. Duplicate expedites on the same PO line are ignored. |
| `delay_po` | Push a PO line's `promised_date` later (`new_date >= original promised_date`) | If `new_date > as_of`, removes incremental post-snapshot QC-passed receipts on that PO line from `reserved_stock`. |
| `increase_po_qty` | Increase `ordered_qty` / `open_qty` on an existing PO line (`quantity > 0`) | Added to usable stock only if PO is `approved`, `promised_date <= as_of`, and `assume_qc_passed=True`. |
| `add_hypothetical_supply` | Add a scenario-only RM lot (`quantity > 0`, `new_date`, optional `so_id`) | Never persisted as a PO or receipt. Counted only if `new_date <= as_of` and `assume_qc_passed=True`. |
| `adjust_inventory` | Adjust free usable stock for an RM (`quantity != 0`) | Floored at `0` (inventory never goes negative). Labeled as a scenario assumption. |

## 3. API Endpoints
- `GET /api/simulator/scenario-types` — Lists supported actions and required/optional fields.
- `GET /api/simulator/materials` — Lists all 73 RM products from PostgreSQL.
- `GET /api/simulator/purchase-orders` — Lists all 2,159 non-duplicate PO lines (optional `material_code` filter).
- `POST /api/simulator/run` — Executes a stateless simulation and returns `ScenarioRunResponse` (HTTP `422` on validation errors).

## 4. Realistic Examples (`as_of = 2026-12-15`)
1. **Unblocking `SO-114` (`RM-PNS-0001`):** `PL-00094` (`SO-114`, `HB-4B-GB`) has 20 unbuildable units bottlenecked solely on `RM-PNS-0001` (shortage 80 units, 4 per FG). Simulating `add_hypothetical_supply` (`RM-PNS-0001`, `qty=80`, `new_date=2026-12-15`, `so_id=SO-114`, `assume_qc_passed=True`) unlocks `+20` FG units (`buildable_qty`: `30,518 -> 30,538`), raising PRS from `47.83%` to `47.87%` (`+0.04 pts`) and reducing value at risk by `₹231,059.00`.
2. **Multi-RM Bottleneck (`SO-172` / `RM-BKP-60`):** Adding `+300` `RM-BKP-60` alone yields `buildable_qty_delta = 0` when `SO-172` (`CH-60-BB`) is simultaneously constrained by other BOM components — demonstrating that all bottleneck materials on a BOM must be resolved together to unlock finished-good units.

## 5. Known Limitations
- Because `delay_po` only removes incremental post-snapshot QC-passed receipts (`checked_at > latest_snapshot_date`), delaying a PO whose deliveries were already baked into an earlier inventory snapshot does not subtract pre-snapshot stock; use `adjust_inventory` with a negative delta to model pre-snapshot stock loss.
- Simulations are stateless and not saved to the database.

# Destila Data Dictionary & ER Diagram

All source files reside in `Destila_FullStack_Takehome/data/` (read-only; excluded from Git).
Reference date ("today" in the dataset): **2026-12-15** (Tuesday, 15 December 2026).
All `unit_price` values are in INR before tax; `currency` on `purchase_orders` reflects supplier billing currency.

---

## 1. Entity-Relationship Diagram

```mermaid
erDiagram
    customers ||--o{ sales_orders : places
    people ||--o{ sales_orders : "sells (salesperson_id)"
    sales_orders ||--|{ sales_order_lines : contains
    products ||--o{ sales_order_lines : "ordered as (fg_code)"

    products ||--o{ bom : "parent FG (fg_code)"
    products ||--o{ bom : "component RM (rm_code)"

    sales_orders ||--o{ production_plan : "scheduled for"
    products ||--o{ production_plan : "builds (fg_code)"
    sales_orders ||--o{ production_actuals : "built for"
    products ||--o{ production_actuals : "built (fg_code)"

    vendors ||--o{ purchase_orders : supplies
    people ||--o{ purchase_orders : "buys (buyer_id)"
    sales_orders ||--o{ purchase_orders : "procures for"
    purchase_orders ||--|{ purchase_order_lines : contains
    products ||--o{ purchase_order_lines : "orders (rm_code)"

    purchase_order_lines ||--o{ receipts : "received via"
    receipts ||--o| quality_checks : "inspected by"
    people ||--o{ quality_checks : "checked_by"

    products ||--o{ inventory_snapshots : "tracks (rm_code)"
    sales_orders |o--o{ inventory_snapshots : "allocated to (nullable so_id)"
```

---

## 2. Table Definitions (`data/tables/`)

### `customers.csv` (7 rows)
- **Candidate PK:** `customer_id`
- | Column | Type | Nulls | Unique | Notes |
  |---|---|---|---|---|
  | `customer_id` | string | 0 | 7 | e.g. `CUST-01` |
  | `name` | string | 0 | 7 | Customer name |
  | `segment` | string | 0 | 5 | `Retail chain` (2), `Projects` (2), `Distributor` (1), `Export` (1), `Modular kitchens` (1) |

### `vendors.csv` (32 rows)
- **Candidate PK:** `vendor_id`
- | Column | Type | Nulls | Unique | Notes |
  |---|---|---|---|---|
  | `vendor_id` | string | 0 | 32 | Supplier ID |
  | `name` | string | 0 | 32 | Supplier name |
  | `country` | string | 0 | 5 | Supplier country |
  | `lane` | string | 0 | 2 | `Domestic` (24), `Import` (8) |

### `people.csv` (18 rows)
- **Candidate PK:** `person_id`
- | Column | Type | Nulls | Unique | Notes |
  |---|---|---|---|---|
  | `person_id` | string | 0 | 18 | Staff ID |
  | `name` | string | 0 | 18 | Full name |
  | `department` | string | 0 | 8 | `Management` (1), `Sales` (3), `Planning` (2), `Procurement` (4), `NPD` (2), `Quality` (2), `Stores` (2), `Production` (2) |
  | `role` | string | 0 | 15 | `CEO`, `Sales manager`, `Salesperson`, `Planning head`, `Planner`, `Purchase head`, `Buyer`, `NPD head`, `Design engineer`, `Quality head`, `IQC inspector`, `Stores head`, `Storekeeper`, `Production head`, `Line supervisor` |

### `products.csv` (90 rows)
- **Candidate PK:** `product_code`
- | Column | Type | Nulls | Unique | Notes |
  |---|---|---|---|---|
  | `product_code` | string | 0 | 90 | SKU code |
  | `name` | string | 0 | 90 | Product description |
  | `type` | string | 0 | 2 | `FG` (17 finished goods), `RM` (73 raw materials) |
  | `category` | string | 0 | 19 | `Chimney`, `Hob`, `Induction`, `Packaging`, `Sheet metal`, `Electronics`, `Glass`, etc. |
  | `uom` | string | 0 | 2 | `pcs` (89), `rolls` (1) |

### `bom.csv` (285 rows)
- **Candidate PK:** `(fg_code, rm_code, bom_version)` (285/285 unique)
- **FKs:** `fg_code -> products.product_code`, `rm_code -> products.product_code`
- | Column | Type | Nulls | Unique | Notes |
  |---|---|---|---|---|
  | `fg_code` | string | 0 | 17 | Finished good code |
  | `rm_code` | string | 0 | 73 | Raw material code |
  | `qty_per_fg` | int | 0 | 7 | Range: 1..12 |
  | `bom_version` | int | 0 | 1 | Always `1` |
  | `bom_status` | string | 0 | 2 | `approved` (253), `pending` (32; for 2 FGs: `CH-90-BC`, `HB-4B-BR`) |

### `sales_orders.csv` (132 rows)
- **Candidate PK:** `so_id`
- **FKs:** `customer_id -> customers.customer_id`, `salesperson_id -> people.person_id`
- | Column | Type | Nulls | Unique | Notes |
  |---|---|---|---|---|
  | `so_id` | string | 0 | 132 | e.g. `SO-101` |
  | `customer_id` | string | 0 | 7 | Customer FK |
  | `created_at` | datetime | 0 | 130 | `2026-07-20 11:45` .. `2026-12-14 17:30` |
  | `due_date` | date | 0 | 88 | `2026-08-29` .. `2027-03-24` |
  | `salesperson_id` | string | 0 | 3 | People FK |
  | `status` | string | 0 | 2 | `confirmed` (127), `cancelled` (5: `SO-113`, `SO-164`, `SO-175`, `SO-199`, `SO-208`) |

### `sales_order_lines.csv` (281 rows)
- **Candidate PK:** `so_line_id`
- **FKs:** `so_id -> sales_orders.so_id`, `fg_code -> products.product_code`
- | Column | Type | Nulls | Unique | Notes |
  |---|---|---|---|---|
  | `so_line_id` | string | 0 | 281 | Line ID |
  | `so_id` | string | 0 | 132 | Sales order FK |
  | `fg_code` | string | 0 | 17 | FG product FK |
  | `qty` | int | 0 | 12 | Range: 50..1200 |
  | `unit_price` | float | 0 | 281 | INR before tax; range: 2705.85..16160.48 |

### `production_plan.csv` (825 rows)
- **Candidate PK:** `plan_line_id`
- **FKs:** `so_id -> sales_orders.so_id`, `fg_code -> products.product_code`
- | Column | Type | Nulls | Unique | Notes |
  |---|---|---|---|---|
  | `plan_line_id` | string | 0 | 825 | `PL-00001` .. `PL-00825` |
  | `plan_version` | string | 0 | 4 | `2026-10 final` (154), `2026-11 final` (208), `2026-12 final` (238), `2027-01 draft v1` (225) |
  | `plan_status` | string | 0 | 2 | `final` (600), `draft` (225) |
  | `build_date` | date | 0 | 103 | `2026-10-03` .. `2027-01-30` |
  | `so_id` | string | 0 | 98 | Sales order FK |
  | `fg_code` | string | 0 | 17 | FG product FK |
  | `planned_qty` | int | 0 | 4 | Range: 50..200 |

### `production_actuals.csv` (325 rows)
- **Natural key:** No unique natural key in source; `(build_date, so_id, fg_code)` repeats for multi-batch/shift builds on the same day (surrogate ID recommended in DB).
- **FKs:** `so_id -> sales_orders.so_id`, `fg_code -> products.product_code`
- | Column | Type | Nulls | Unique | Notes |
  |---|---|---|---|---|
  | `build_date` | date | 0 | 60 | `2026-10-05` .. `2026-12-14` |
  | `so_id` | string | 0 | 53 | Sales order FK |
  | `fg_code` | string | 0 | 15 | FG product FK |
  | `built_qty` | int | 0 | 18 | Range: 10..200 |

### `purchase_orders.csv` (1,558 rows)
- **Candidate PK:** `po_id`
- **FKs:** `vendor_id -> vendors.vendor_id`, `buyer_id -> people.person_id`, `so_id -> sales_orders.so_id`
- | Column | Type | Nulls | Unique | Notes |
  |---|---|---|---|---|
  | `po_id` | string | 0 | 1558 | PO ID |
  | `vendor_id` | string | 0 | 24 | Vendor FK (24 of 32 vendors active) |
  | `buyer_id` | string | 0 | 3 | People FK |
  | `so_id` | string | 0 | 123 | Sales order FK |
  | `created_at` | datetime | 0 | 1298 | `2026-07-20 14:00` .. `2026-12-14 18:30` |
  | `approved_at` | datetime | 65 | 1486 | `2026-07-20 18:35` .. `2026-12-14 23:15`; NULL iff `status='draft'` |
  | `currency` | string | 0 | 3 | `INR` (1160), `USD` (202), `CNY` (196) |
  | `status` | string | 0 | 2 | `approved` (1493), `draft` (65) |

### `purchase_order_lines.csv` (2,164 rows)
- **Candidate PK:** `po_line_id` (2,159 unique; 5 exact duplicate rows at rows 2161–2165 — see `DATA_NOTES.md`)
- **FKs:** `po_id -> purchase_orders.po_id`, `rm_code -> products.product_code`
- | Column | Type | Nulls | Unique | Notes |
  |---|---|---|---|---|
  | `po_line_id` | string | 0 | 2159 | Line ID |
  | `po_id` | string | 0 | 1558 | PO FK |
  | `rm_code` | string | 0 | 61 | RM product FK |
  | `qty` | int | 0 | 123 | Range: 40..4800 |
  | `unit_price` | float | 0 | 2148 | INR before tax; range: 10.81..2593.85 |
  | `promised_date` | date | 0 | 156 | `2026-07-21` .. `2026-12-24` |
  | `qty_received` | int | 0 | 150 | Range: 0..4800 |

### `receipts.csv` (2,196 rows)
- **Candidate PK:** `receipt_id`
- **FKs:** `po_line_id -> purchase_order_lines.po_line_id`
- | Column | Type | Nulls | Unique | Notes |
  |---|---|---|---|---|
  | `receipt_id` | string | 0 | 2196 | `GRN-00001` .. |
  | `po_line_id` | string | 0 | 1807 | PO line FK (389 lines have split deliveries) |
  | `gate_date` | date | 346 | 138 | `2026-07-27` .. `2026-12-14` (346 missing) |
  | `grn_date` | date | 0 | 142 | `2026-07-24` .. `2026-12-14` |
  | `qty` | int | 0 | 234 | Range: 8..4800 |

### `quality_checks.csv` (2,172 rows)
- **Candidate PK:** `receipt_id` (1:1 with inspected receipts; 24 recent receipts have no QC yet)
- **FKs:** `receipt_id -> receipts.receipt_id`, `checked_by -> people.person_id`
- | Column | Type | Nulls | Unique | Notes |
  |---|---|---|---|---|
  | `receipt_id` | string | 0 | 2172 | Receipt FK |
  | `checked_at` | datetime | 0 | 2156 | `2026-07-27 21:32` .. `2026-12-14 23:50` |
  | `qty_passed` | int | 0 | 419 | Range: 7..4800 |
  | `qty_rejected` | int | 0 | 118 | Range: 0..407 |
  | `checked_by` | string | 0 | 2 | People FK |

### `inventory_snapshots.csv` (14,512 rows)
- **Candidate PK:** `(snapshot_date, rm_code, COALESCE(so_id, ''))` (14,512/14,512 unique)
- **FKs:** `rm_code -> products.product_code`, `so_id -> sales_orders.so_id` (nullable)
- | Column | Type | Nulls | Unique | Notes |
  |---|---|---|---|---|
  | `snapshot_date` | date | 0 | 12 | Weekly Mondays `2026-10-05`..`2026-12-14` + `2026-12-15` |
  | `rm_code` | string | 0 | 68 | RM product FK (5 RMs have no snapshots) |
  | `so_id` | string | 120 | 120 | NULL = free/unallocated stock |
  | `qty_usable` | int | 0 | 665 | Range: 1..59472 |

---

## 3. Bonus Table (`data/bonus/value_chain_inbox.csv`, 518 rows)

- **Candidate PK:** `(so_id, fg_code, build_date, rm_code)` (518/518 unique)
- **Stages (7):** `Received, short` (181), `PO raised (with supplier)` (132), `PO not raised` (77), `PO awaiting approval` (46), `Partly received` (41), `BOM not approved` (28), `In quality check` (13).
- **Owners (6):** `Rohan Mehta` (137), `Manish Gupta` (123), `Arjun Bhatia` (119), `Kavya Nair` (98), `Tarun Joshi` (28), `Anjali Verma` (13).
- **Severities (3):** `Watch` (305), `Warning` (123), `Critical` (90).
- **Root causes (8):** `Rejected or short quantity` (181), `Supplier late` (128), `No PO for this order` (77), `Approval pending` (46), `Balance quantity pending` (41), `New product, BOM with NPD` (28), `IQC pending` (13), `Within supplier lead time` (4).
- **Nulls:** `value_at_risk` has 12 nulls (all `SO-128`, `CH-60-BB`, `PO not raised`); `vendor` and `po_id` have 105 nulls (`PO not raised`: 77 + `BOM not approved`: 28).

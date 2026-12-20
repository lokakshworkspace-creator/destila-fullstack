# Destila Phase 1 — CSV Import Report

- **Import Timestamp:** `2026-12-20T11:01:21.251193+00:00`
- **Status:** `success`
- **Total Files:** 15
- **Total Source Rows:** 25115
- **Total Imported Rows:** 25115
  - Valid (no warnings): 24884
  - Imported with warnings: 231
- **Total Rejected Rows:** 0
- **Total Duplicate Rows Preserved/Flagged:** 5
- **Total Data-Quality Warnings:** 130

## Per-File Summary

| Source File | Table | Source Rows | Imported | Valid | With Warnings | Rejected | Duplicates |
|---|---|---:|---:|---:|---:|---:|---:|
| `customers.csv` | `customers` | 7 | 7 | 7 | 0 | 0 | 0 |
| `vendors.csv` | `vendors` | 32 | 32 | 32 | 0 | 0 | 0 |
| `people.csv` | `people` | 18 | 18 | 18 | 0 | 0 | 0 |
| `products.csv` | `products` | 90 | 90 | 90 | 0 | 0 | 0 |
| `bom.csv` | `bom` | 285 | 285 | 253 | 32 | 0 | 0 |
| `sales_orders.csv` | `sales_orders` | 132 | 132 | 127 | 5 | 0 | 0 |
| `sales_order_lines.csv` | `sales_order_lines` | 281 | 281 | 281 | 0 | 0 | 0 |
| `production_plan.csv` | `production_plan` | 825 | 825 | 815 | 10 | 0 | 0 |
| `production_actuals.csv` | `production_actuals` | 325 | 325 | 183 | 142 | 0 | 0 |
| `purchase_orders.csv` | `purchase_orders` | 1558 | 1558 | 1558 | 0 | 0 | 0 |
| `purchase_order_lines.csv` | `purchase_order_lines` | 2164 | 2164 | 2152 | 12 | 0 | 5 |
| `receipts.csv` | `receipts` | 2196 | 2196 | 2190 | 6 | 0 | 0 |
| `quality_checks.csv` | `quality_checks` | 2172 | 2172 | 2172 | 0 | 0 | 0 |
| `inventory_snapshots.csv` | `inventory_snapshots` | 14512 | 14512 | 14512 | 0 | 0 | 0 |
| `value_chain_inbox.csv` | `value_chain_inbox` | 518 | 518 | 494 | 24 | 0 | 0 |

## Null-Value Statistics & Foreign-Key Validation

### `bom.csv` (`bom`)
- **FK checks:** `fg_code`: 0 orphans / 285 checked, `rm_code`: 0 orphans / 285 checked

### `sales_orders.csv` (`sales_orders`)
- **FK checks:** `customer_id`: 0 orphans / 132 checked, `salesperson_id`: 0 orphans / 132 checked

### `sales_order_lines.csv` (`sales_order_lines`)
- **FK checks:** `so_id`: 0 orphans / 281 checked, `fg_code`: 0 orphans / 281 checked

### `production_plan.csv` (`production_plan`)
- **FK checks:** `so_id`: 0 orphans / 825 checked, `fg_code`: 0 orphans / 825 checked

### `production_actuals.csv` (`production_actuals`)
- **FK checks:** `so_id`: 0 orphans / 325 checked, `fg_code`: 0 orphans / 325 checked

### `purchase_orders.csv` (`purchase_orders`)
- **Nulls:** `approved_at`=65
- **FK checks:** `vendor_id`: 0 orphans / 1558 checked, `buyer_id`: 0 orphans / 1558 checked, `so_id`: 0 orphans / 1558 checked

### `purchase_order_lines.csv` (`purchase_order_lines`)
- **FK checks:** `po_id`: 0 orphans / 2164 checked, `rm_code`: 0 orphans / 2164 checked

### `receipts.csv` (`receipts`)
- **Nulls:** `gate_date`=346
- **FK checks:** `po_line_id`: 0 orphans / 2196 checked

### `quality_checks.csv` (`quality_checks`)
- **FK checks:** `receipt_id`: 0 orphans / 2172 checked, `checked_by`: 0 orphans / 2172 checked

### `inventory_snapshots.csv` (`inventory_snapshots`)
- **Nulls:** `so_id`=120
- **FK checks:** `rm_code`: 0 orphans / 14512 checked, `so_id`: 0 orphans / 14512 checked

### `value_chain_inbox.csv` (`value_chain_inbox`)
- **Nulls:** `value_at_risk`=12, `vendor`=105, `po_id`=105
- **FK checks:** `so_id`: 0 orphans / 518 checked, `fg_code`: 0 orphans / 518 checked, `rm_code`: 0 orphans / 518 checked

## Data-Quality Warnings

### `bom.csv` (32 warnings)
- Row `255` (`CH-90-BC|RM-GLS-90CV`) **[pending_bom]**: BOM line for FG CH-90-BC / RM RM-GLS-90CV has bom_status='pending'.
- Row `256` (`CH-90-BC|RM-BDY-90B`) **[pending_bom]**: BOM line for FG CH-90-BC / RM RM-BDY-90B has bom_status='pending'.
- Row `257` (`CH-90-BC|RM-BAF-90`) **[pending_bom]**: BOM line for FG CH-90-BC / RM RM-BAF-90 has bom_status='pending'.
- Row `258` (`CH-90-BC|RM-MTR-BLDC`) **[pending_bom]**: BOM line for FG CH-90-BC / RM RM-MTR-BLDC has bom_status='pending'.
- Row `259` (`CH-90-BC|RM-PCB-BLDC`) **[pending_bom]**: BOM line for FG CH-90-BC / RM RM-PCB-BLDC has bom_status='pending'.
- Row `260` (`CH-90-BC|RM-LED-0002`) **[pending_bom]**: BOM line for FG CH-90-BC / RM RM-LED-0002 has bom_status='pending'.
- Row `261` (`CH-90-BC|RM-HRN-BLDC`) **[pending_bom]**: BOM line for FG CH-90-BC / RM RM-HRN-BLDC has bom_status='pending'.
- Row `262` (`CH-90-BC|RM-DCT-0150`) **[pending_bom]**: BOM line for FG CH-90-BC / RM RM-DCT-0150 has bom_status='pending'.
- Row `263` (`CH-90-BC|RM-CTN-CH90`) **[pending_bom]**: BOM line for FG CH-90-BC / RM RM-CTN-CH90 has bom_status='pending'.
- Row `264` (`CH-90-BC|RM-EPS-CH90`) **[pending_bom]**: BOM line for FG CH-90-BC / RM RM-EPS-CH90 has bom_status='pending'.
- Row `265` (`CH-90-BC|RM-OIL-0001`) **[pending_bom]**: BOM line for FG CH-90-BC / RM RM-OIL-0001 has bom_status='pending'.
- Row `266` (`CH-90-BC|RM-BKP-90`) **[pending_bom]**: BOM line for FG CH-90-BC / RM RM-BKP-90 has bom_status='pending'.
- Row `267` (`CH-90-BC|RM-MTB-90`) **[pending_bom]**: BOM line for FG CH-90-BC / RM RM-MTB-90 has bom_status='pending'.
- Row `268` (`CH-90-BC|RM-RMT-0001`) **[pending_bom]**: BOM line for FG CH-90-BC / RM RM-RMT-0001 has bom_status='pending'.
- Row `269` (`CH-90-BC|RM-TCH-0001`) **[pending_bom]**: BOM line for FG CH-90-BC / RM RM-TCH-0001 has bom_status='pending'.
- Row `270` (`CH-90-BC|RM-SCR-0408`) **[pending_bom]**: BOM line for FG CH-90-BC / RM RM-SCR-0408 has bom_status='pending'.
- Row `271` (`CH-90-BC|RM-LBL-0001`) **[pending_bom]**: BOM line for FG CH-90-BC / RM RM-LBL-0001 has bom_status='pending'.
- Row `272` (`CH-90-BC|RM-MAN-0001`) **[pending_bom]**: BOM line for FG CH-90-BC / RM RM-MAN-0001 has bom_status='pending'.
- Row `273` (`CH-90-BC|RM-PBG-0001`) **[pending_bom]**: BOM line for FG CH-90-BC / RM RM-PBG-0001 has bom_status='pending'.
- Row `274` (`HB-4B-BR|RM-BUR-BR`) **[pending_bom]**: BOM line for FG HB-4B-BR / RM RM-BUR-BR has bom_status='pending'.
- Row `275` (`HB-4B-BR|RM-BUR-L`) **[pending_bom]**: BOM line for FG HB-4B-BR / RM RM-BUR-L has bom_status='pending'.
- Row `276` (`HB-4B-BR|RM-VLV-0001`) **[pending_bom]**: BOM line for FG HB-4B-BR / RM RM-VLV-0001 has bom_status='pending'.
- Row `277` (`HB-4B-BR|RM-KNB-0001`) **[pending_bom]**: BOM line for FG HB-4B-BR / RM RM-KNB-0001 has bom_status='pending'.
- Row `278` (`HB-4B-BR|RM-HBF-4`) **[pending_bom]**: BOM line for FG HB-4B-BR / RM RM-HBF-4 has bom_status='pending'.
- Row `279` (`HB-4B-BR|RM-PNS-0001`) **[pending_bom]**: BOM line for FG HB-4B-BR / RM RM-PNS-0001 has bom_status='pending'.
- *... and 7 more warnings (see `import_report.json`).*

### `sales_orders.csv` (5 warnings)
- Row `14` (`SO-113`) **[cancelled_sales_order]**: Sales order SO-113 has status='cancelled'.
- Row `65` (`SO-164`) **[cancelled_sales_order]**: Sales order SO-164 has status='cancelled'.
- Row `76` (`SO-175`) **[cancelled_sales_order]**: Sales order SO-175 has status='cancelled'.
- Row `100` (`SO-199`) **[cancelled_sales_order]**: Sales order SO-199 has status='cancelled'.
- Row `109` (`SO-208`) **[cancelled_sales_order]**: Sales order SO-208 has status='cancelled'.

### `production_plan.csv` (10 warnings)
- Row `573` (`PL-00823`) **[cancelled_so_in_plan]**: Plan line PL-00823 schedules cancelled SO SO-113.
- Row `583` (`PL-00824`) **[cancelled_so_in_plan]**: Plan line PL-00824 schedules cancelled SO SO-113.
- Row `593` (`PL-00825`) **[cancelled_so_in_plan]**: Plan line PL-00825 schedules cancelled SO SO-113.
- Row `800` (`PL-00775`) **[pending_bom_in_plan]**: Plan line PL-00775 schedules FG HB-4B-BR whose BOM is pending.
- Row `805` (`PL-00776`) **[pending_bom_in_plan]**: Plan line PL-00776 schedules FG HB-4B-BR whose BOM is pending.
- Row `809` (`PL-00817`) **[pending_bom_in_plan]**: Plan line PL-00817 schedules FG HB-4B-BR whose BOM is pending.
- Row `811` (`PL-00777`) **[pending_bom_in_plan]**: Plan line PL-00777 schedules FG HB-4B-BR whose BOM is pending.
- Row `816` (`PL-00812`) **[pending_bom_in_plan]**: Plan line PL-00812 schedules FG CH-90-BC whose BOM is pending.
- Row `819` (`PL-00778`) **[pending_bom_in_plan]**: Plan line PL-00778 schedules FG HB-4B-BR whose BOM is pending.
- Row `823` (`PL-00813`) **[pending_bom_in_plan]**: Plan line PL-00813 schedules FG CH-90-BC whose BOM is pending.

### `production_actuals.csv` (39 warnings)
- Row `None` (`2026-10-09|SO-106|IC-2000-B`) **[repeated_actual_batch]**: Multi-batch/shift actuals (2 rows) for 2026-10-09 | SO-106 | IC-2000-B; all rows preserved.
- Row `None` (`2026-10-12|SO-119|CH-90-AB`) **[repeated_actual_batch]**: Multi-batch/shift actuals (2 rows) for 2026-10-12 | SO-119 | CH-90-AB; all rows preserved.
- Row `None` (`2026-10-15|SO-101|CH-60-BB`) **[repeated_actual_batch]**: Multi-batch/shift actuals (8 rows) for 2026-10-15 | SO-101 | CH-60-BB; all rows preserved.
- Row `None` (`2026-10-15|SO-103|HB-2B-GB`) **[repeated_actual_batch]**: Multi-batch/shift actuals (2 rows) for 2026-10-15 | SO-103 | HB-2B-GB; all rows preserved.
- Row `None` (`2026-10-15|SO-110|CH-75-AB`) **[repeated_actual_batch]**: Multi-batch/shift actuals (2 rows) for 2026-10-15 | SO-110 | CH-75-AB; all rows preserved.
- Row `None` (`2026-10-15|SO-111|CH-90-AB`) **[repeated_actual_batch]**: Multi-batch/shift actuals (2 rows) for 2026-10-15 | SO-111 | CH-90-AB; all rows preserved.
- Row `None` (`2026-10-20|SO-119|CH-75-AS`) **[repeated_actual_batch]**: Multi-batch/shift actuals (3 rows) for 2026-10-20 | SO-119 | CH-75-AS; all rows preserved.
- Row `None` (`2026-10-20|SO-129|HB-2B-GB`) **[repeated_actual_batch]**: Multi-batch/shift actuals (3 rows) for 2026-10-20 | SO-129 | HB-2B-GB; all rows preserved.
- Row `None` (`2026-10-22|SO-107|CH-60-BB`) **[repeated_actual_batch]**: Multi-batch/shift actuals (2 rows) for 2026-10-22 | SO-107 | CH-60-BB; all rows preserved.
- Row `None` (`2026-10-27|SO-104|CH-75-AS`) **[repeated_actual_batch]**: Multi-batch/shift actuals (2 rows) for 2026-10-27 | SO-104 | CH-75-AS; all rows preserved.
- Row `None` (`2026-11-03|SO-104|CH-75-BS`) **[repeated_actual_batch]**: Multi-batch/shift actuals (2 rows) for 2026-11-03 | SO-104 | CH-75-BS; all rows preserved.
- Row `None` (`2026-11-03|SO-104|CH-90-BS`) **[repeated_actual_batch]**: Multi-batch/shift actuals (3 rows) for 2026-11-03 | SO-104 | CH-90-BS; all rows preserved.
- Row `None` (`2026-11-03|SO-132|HB-2B-GB`) **[repeated_actual_batch]**: Multi-batch/shift actuals (2 rows) for 2026-11-03 | SO-132 | HB-2B-GB; all rows preserved.
- Row `None` (`2026-11-03|SO-139|IC-2100-B`) **[repeated_actual_batch]**: Multi-batch/shift actuals (2 rows) for 2026-11-03 | SO-139 | IC-2100-B; all rows preserved.
- Row `None` (`2026-11-05|SO-115|CH-90-BB`) **[repeated_actual_batch]**: Multi-batch/shift actuals (2 rows) for 2026-11-05 | SO-115 | CH-90-BB; all rows preserved.
- Row `None` (`2026-11-09|SO-116|CH-90-BB`) **[repeated_actual_batch]**: Multi-batch/shift actuals (7 rows) for 2026-11-09 | SO-116 | CH-90-BB; all rows preserved.
- Row `None` (`2026-11-12|SO-133|CH-75-BS`) **[repeated_actual_batch]**: Multi-batch/shift actuals (4 rows) for 2026-11-12 | SO-133 | CH-75-BS; all rows preserved.
- Row `None` (`2026-11-16|SO-114|CH-75-AS`) **[repeated_actual_batch]**: Multi-batch/shift actuals (2 rows) for 2026-11-16 | SO-114 | CH-75-AS; all rows preserved.
- Row `None` (`2026-11-21|SO-144|CH-75-AB`) **[repeated_actual_batch]**: Multi-batch/shift actuals (6 rows) for 2026-11-21 | SO-144 | CH-75-AB; all rows preserved.
- Row `None` (`2026-11-23|SO-119|CH-90-AS`) **[repeated_actual_batch]**: Multi-batch/shift actuals (2 rows) for 2026-11-23 | SO-119 | CH-90-AS; all rows preserved.
- Row `None` (`2026-11-23|SO-128|CH-75-AB`) **[repeated_actual_batch]**: Multi-batch/shift actuals (10 rows) for 2026-11-23 | SO-128 | CH-75-AB; all rows preserved.
- Row `None` (`2026-11-23|SO-139|IC-2000-B`) **[repeated_actual_batch]**: Multi-batch/shift actuals (4 rows) for 2026-11-23 | SO-139 | IC-2000-B; all rows preserved.
- Row `None` (`2026-11-24|SO-128|CH-75-AB`) **[repeated_actual_batch]**: Multi-batch/shift actuals (4 rows) for 2026-11-24 | SO-128 | CH-75-AB; all rows preserved.
- Row `None` (`2026-11-24|SO-136|CH-75-AB`) **[repeated_actual_batch]**: Multi-batch/shift actuals (2 rows) for 2026-11-24 | SO-136 | CH-75-AB; all rows preserved.
- Row `None` (`2026-11-24|SO-144|CH-75-AB`) **[repeated_actual_batch]**: Multi-batch/shift actuals (2 rows) for 2026-11-24 | SO-144 | CH-75-AB; all rows preserved.
- *... and 14 more warnings (see `import_report.json`).*

### `purchase_order_lines.csv` (12 warnings)
- Row `564` (`PO-4421-1`) **[over_received_po_line]**: PO line PO-4421-1 has qty_received (256) > qty (255).
- Row `706` (`PO-4529-2`) **[over_received_po_line]**: PO line PO-4529-2 has qty_received (1276) > qty (1275).
- Row `863` (`PO-4650-1`) **[over_received_po_line]**: PO line PO-4650-1 has qty_received (316) > qty (315).
- Row `900` (`PO-4678-1`) **[over_received_po_line]**: PO line PO-4678-1 has qty_received (256) > qty (255).
- Row `1147` (`PO-4853-3`) **[over_received_po_line]**: PO line PO-4853-3 has qty_received (316) > qty (315).
- Row `1425` (`PO-5042-1`) **[over_received_po_line]**: PO line PO-5042-1 has qty_received (264) > qty (263).
- Row `1542` (`PO-5115-1`) **[over_received_po_line]**: PO line PO-5115-1 has qty_received (1156) > qty (1155).
- Row `2161` (`PO-4266-1`) **[duplicate_po_line_id]**: Exact duplicate po_line_id 'PO-4266-1' preserved with is_duplicate=True.
- Row `2162` (`PO-4250-1`) **[duplicate_po_line_id]**: Exact duplicate po_line_id 'PO-4250-1' preserved with is_duplicate=True.
- Row `2163` (`PO-4184-1`) **[duplicate_po_line_id]**: Exact duplicate po_line_id 'PO-4184-1' preserved with is_duplicate=True.
- Row `2164` (`PO-4258-1`) **[duplicate_po_line_id]**: Exact duplicate po_line_id 'PO-4258-1' preserved with is_duplicate=True.
- Row `2165` (`PO-4206-1`) **[duplicate_po_line_id]**: Exact duplicate po_line_id 'PO-4206-1' preserved with is_duplicate=True.

### `receipts.csv` (7 warnings)
- Row `707` (`GRN-00708`) **[gate_date_after_grn_date]**: Receipt GRN-00708 has gate_date (2026-10-16) > grn_date (2026-10-15).
- Row `1234` (`GRN-01236`) **[gate_date_after_grn_date]**: Receipt GRN-01236 has gate_date (2026-10-07) > grn_date (2026-10-06).
- Row `1348` (`GRN-01350`) **[gate_date_after_grn_date]**: Receipt GRN-01350 has gate_date (2026-10-10) > grn_date (2026-10-09).
- Row `1378` (`GRN-01380`) **[gate_date_after_grn_date]**: Receipt GRN-01380 has gate_date (2026-10-28) > grn_date (2026-10-27).
- Row `1902` (`GRN-01908`) **[gate_date_after_grn_date]**: Receipt GRN-01908 has gate_date (2026-11-11) > grn_date (2026-11-10).
- Row `2139` (`GRN-02146`) **[gate_date_after_grn_date]**: Receipt GRN-02146 has gate_date (2026-12-04) > grn_date (2026-12-02).
- Row `None` (`24_receipts`) **[uninspected_receipts]**: 24 receipts have no quality_checks record (pending IQC).

### `inventory_snapshots.csv` (1 warnings)
- Row `None` (`RM-BKP-60,RM-BUR-BR,RM-GLS-90CV,RM-ICH-0001,RM-MTB-75`) **[missing_rm_snapshots]**: 5 RM products have no inventory snapshots: ['RM-BKP-60', 'RM-BUR-BR', 'RM-GLS-90CV', 'RM-ICH-0001', 'RM-MTB-75'].

### `value_chain_inbox.csv` (24 warnings)
- Row `72` (`SO-128|CH-60-BB|RM-GLS-60B`) **[null_value_at_risk]**: Inbox row for SO-128 / CH-60-BB / RM-GLS-60B has NULL value_at_risk.
- Row `73` (`SO-128|CH-60-BB|RM-BDY-60B`) **[null_value_at_risk]**: Inbox row for SO-128 / CH-60-BB / RM-BDY-60B has NULL value_at_risk.
- Row `74` (`SO-128|CH-60-BB|RM-BAF-60`) **[null_value_at_risk]**: Inbox row for SO-128 / CH-60-BB / RM-BAF-60 has NULL value_at_risk.
- Row `75` (`SO-128|CH-60-BB|RM-MTR-BLDC`) **[null_value_at_risk]**: Inbox row for SO-128 / CH-60-BB / RM-MTR-BLDC has NULL value_at_risk.
- Row `76` (`SO-128|CH-60-BB|RM-PCB-BLDC`) **[null_value_at_risk]**: Inbox row for SO-128 / CH-60-BB / RM-PCB-BLDC has NULL value_at_risk.
- Row `77` (`SO-128|CH-60-BB|RM-HRN-BLDC`) **[null_value_at_risk]**: Inbox row for SO-128 / CH-60-BB / RM-HRN-BLDC has NULL value_at_risk.
- Row `78` (`SO-128|CH-60-BB|RM-CTN-CH60`) **[null_value_at_risk]**: Inbox row for SO-128 / CH-60-BB / RM-CTN-CH60 has NULL value_at_risk.
- Row `79` (`SO-128|CH-60-BB|RM-EPS-CH60`) **[null_value_at_risk]**: Inbox row for SO-128 / CH-60-BB / RM-EPS-CH60 has NULL value_at_risk.
- Row `80` (`SO-128|CH-60-BB|RM-BKP-60`) **[null_value_at_risk]**: Inbox row for SO-128 / CH-60-BB / RM-BKP-60 has NULL value_at_risk.
- Row `81` (`SO-128|CH-60-BB|RM-MTB-60`) **[null_value_at_risk]**: Inbox row for SO-128 / CH-60-BB / RM-MTB-60 has NULL value_at_risk.
- Row `82` (`SO-128|CH-60-BB|RM-RMT-0001`) **[null_value_at_risk]**: Inbox row for SO-128 / CH-60-BB / RM-RMT-0001 has NULL value_at_risk.
- Row `83` (`SO-128|CH-60-BB|RM-TCH-0001`) **[null_value_at_risk]**: Inbox row for SO-128 / CH-60-BB / RM-TCH-0001 has NULL value_at_risk.
- Row `118` (`SO-113|RM-GLS-60B`) **[cancelled_so_in_inbox]**: Inbox row references cancelled SO SO-113.
- Row `119` (`SO-113|RM-BDY-60B`) **[cancelled_so_in_inbox]**: Inbox row references cancelled SO SO-113.
- Row `120` (`SO-113|RM-BAF-60`) **[cancelled_so_in_inbox]**: Inbox row references cancelled SO SO-113.
- Row `121` (`SO-113|RM-MTR-AC`) **[cancelled_so_in_inbox]**: Inbox row references cancelled SO SO-113.
- Row `122` (`SO-113|RM-PCB-AC`) **[cancelled_so_in_inbox]**: Inbox row references cancelled SO SO-113.
- Row `123` (`SO-113|RM-HRN-AC`) **[cancelled_so_in_inbox]**: Inbox row references cancelled SO SO-113.
- Row `124` (`SO-113|RM-CTN-CH60`) **[cancelled_so_in_inbox]**: Inbox row references cancelled SO SO-113.
- Row `125` (`SO-113|RM-EPS-CH60`) **[cancelled_so_in_inbox]**: Inbox row references cancelled SO SO-113.
- Row `126` (`SO-113|RM-BKP-60`) **[cancelled_so_in_inbox]**: Inbox row references cancelled SO SO-113.
- Row `127` (`SO-113|RM-MTB-60`) **[cancelled_so_in_inbox]**: Inbox row references cancelled SO SO-113.
- Row `128` (`SO-113|RM-CAP-0004`) **[cancelled_so_in_inbox]**: Inbox row references cancelled SO SO-113.
- Row `129` (`SO-113|RM-SWT-0003`) **[cancelled_so_in_inbox]**: Inbox row references cancelled SO SO-113.

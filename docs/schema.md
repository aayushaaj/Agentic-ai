# Warehouse schema

The Gold layer of the retail warehouse: Snowflake database `RETAIL_DW`, schema `RETAIL_SCHEMA`.
One fact table and four dimensions in a star. Read [rules.md](rules.md) before writing SQL.
Refer to tables as `RETAIL_DW.RETAIL_SCHEMA.<table>`.

## fact_sales

One row per transaction line: one item, at one location, on one day.

| Column               | Meaning                                                                        |
| -------------------- | ------------------------------------------------------------------------------ |
| `date_key`           | Joins `dim_date.date_key` (YYYYMMDD)                                           |
| `item_key`           | Joins `dim_item.item_key`: the item version on the day of the sale             |
| `location_key`       | Joins `dim_location.location_key`: the location version on the day of the sale |
| `transaction_date`   | Date of the sale (same day as `date_key`)                                      |
| `txn_id`             | The basket. One transaction can have several lines                             |
| `txn_line_no`        | Line number within the transaction                                             |
| `units`              | Units sold; negative on a return                                               |
| `gross_sales_amount` | Price × units, before discount; negative on a return                           |
| `discount_amount`    | Discount on the line; 0 on a return                                            |
| `net_sales_amount`   | Gross minus discount, as loaded; see rules.md                                  |
| `payment_method`     | `CARD`, `CASH` or `ONLINE_PAY`                                                 |
| `item_id`            | Business item id (e.g. `SKU001`); joins `dim_item.item_id`                     |
| `location_id`        | Business location id (e.g. `STORE01`); joins `dim_location.location_id`        |
| `customer_sk`        | Joins `dim_customer.customer_sk`: the customer on the sale                     |
| `customer_id`        | Business customer id (e.g. `CUST1057`); `UNKNOWN` for an anonymous sale        |

Join to the item, location and date dimensions on the `_key` columns, and to `dim_customer` on
`customer_sk`. Ignore the duplicate columns `transaction_id`,
`line_id`, `sales_qty`, `extended_amount`, the other `*_sk` columns and the `_batch_date` columns.
The last loaded day is `MAX(transaction_date)` on `fact_sales`.

## dim_date

One row per calendar day.
`date_key`, `calendar_date`, `day_of_week` (`Mon`, `Tue`, …), `iso_week`, `iso_year`, `month`,
`quarter`, `year`, `weekend_flag`.

## dim_item

One row per item **version**. Hierarchy: `department` → `class` → `subclass` → item.
`item_key` (surrogate), `item_id` (the business item), `item_description`, `department`, `class`,
`subclass`, `size`, `colour`, `unit_price`, `unit_cost`, `effective_from`, `effective_to`, `is_current`.
Current departments: `Apparel`, `Home & Living`, `Hardware`, and for electronics items `Headphones`,
`Speakers`, `Monitors`, `Peripherals` and `Accessories` (older versions used `Electronics`).
Classes include `Clothing`, `Footwear`, `Kitchen`, `Furniture`, `Power Tools` and `Hand Tools`; the
electronics items have placeholder classes `SUB01` to `SUB05`.

## dim_location

One row per location **version**. Hierarchy: `region` → `district` → location.
`location_key` (surrogate), `location_id`, `location_name`, `location_type`, `district`, `region`,
`effective_from`, `effective_to`, `is_current`.
`location_type` is `PHYSICAL_STORE` or `WEB_STORE`. Locations: `STORE01` to `STORE06` and
`STORE_WEB` (the web store has region `Online`). Regions: `North`, `South`, `East`, `West`, `Online`.

## dim_customer

One row per loyalty customer. `customer_sk` (surrogate; joins `fact_sales.customer_sk`),
`customer_id` (e.g. `CUST1057`), `customer_type`, `tier` (`Silver` or `Gold`; empty for the
`UNKNOWN` and walk-in rows), `effective_from`, `effective_to`, `is_current`.
Count customers with `COUNT(DISTINCT customer_id)` and `is_current`.
The columns `full_name`, `email` and `phone` are personal data: never select them (rule 9).

The exact values of department, class, subclass, region, district, location_name and location_type come from the list_labels tool, not from this document.
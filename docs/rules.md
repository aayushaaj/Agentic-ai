# Rules for querying the warehouse

Each rule comes with the reason, so you can tell when it applies.

1. **Use the transaction date.** Join `fact_sales.date_key` to `dim_date`. The warehouse has no load
   date on sales rows, and trading is always reported by the day the sale happened.
2. **Weeks are ISO weeks.** A week starts on Monday and belongs to the year that holds its Thursday,
   so use `iso_week` with `iso_year`, never `year`. Quarters and months use the calendar `year`.
3. **Pick the right version of an item or location.**
   - Joining on `item_key` / `location_key` gives the version that was true on the day of the sale.
     Use this for "what was sold as Electronics at the time".
   - To group by today's hierarchy (the usual case for a report), join to the current row through the
     business id: `dim_item` on `item_id` with `is_current`, `dim_location` on `location_id` with
     `is_current`.
   - Never join `fact_sales` to every version of an item or location: totals then count some sales twice.
4. **Returns are negative lines.** Units and amounts are negative on a return. Sum them in; don't
   filter them out unless the question asks for gross sales before returns.
5. **Compute Net Sales as gross minus discount.** Use `SUM(gross_sales_amount - discount_amount)`,
   the same formula as in metrics.md, and never mix in other amount columns.
6. **Data runs up to the last load.** The last loaded day is `MAX(f.transaction_date)` on `fact_sales`.
   "Today" in a question means the day after that, and periods that have not finished (the current
   quarter, for example) only contain days up to it. "Last month" means the last complete calendar
   month before today (with data to 22 Oct 2026, that is September 2026); "this month" is the month
   in progress.
7. **The last five days are thin.** Sales from 18 to 22 Oct 2026 come from a smaller feed (5 items,
   3 stores), so they are far below earlier days. When a question covers those days (this week,
   quarter to date, 2026 Q4), say so in the answer instead of reading it as a sales drop.
8. **Write Snowflake SQL.** Use `DATE_TRUNC`, `DATEADD`, `IFF` and `NULLIF`; no Postgres-only syntax.
9. **Personal data stays out of answers.** Don't list customers' names, emails or phones; answer with
   totals, or with customer ids if a list is truly needed.


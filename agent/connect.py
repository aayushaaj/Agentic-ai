import datetime as dt
import os, re, time
from functools import lru_cache

import snowflake.connector

from agent.privacy import PII_IN_SQL, redact_row

SCHEMA = "RETAIL_DW.RETAIL_SCHEMA"
WRITE_WORDS = re.compile(
    r"\b(insert|update|delete|merge|drop|truncate|alter|create|grant|revoke|call|copy|put|remove|undrop|use)\b",
    re.I,
)


def connect():
    return snowflake.connector.connect(
        enable_server_session_keep_alive_auto_detection=True,
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        password=os.environ["SNOWFLAKE_PASSWORD"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        schema=os.environ["SNOWFLAKE_SCHEMA"],
        role=os.environ["SNOWFLAKE_ROLE"],
    )


def check_sql(sql: str) -> str | None:
    """Return why this SQL may not run, or None if it is one read-only SELECT without personal data."""
    sql = sql.strip().rstrip(";")
    if not re.match(r"(?is)^\s*(select|with)\b", sql) or ";" in sql:
        return "Only one read-only SELECT is allowed."
    # Strip string literals so a label like 'Drop Shipping' doesn't count as a keyword.
    code = re.sub(r"'(?:[^']|'')*'", "''", sql)
    if WRITE_WORDS.search(code):
        return "Only read-only SELECT statements are allowed; nothing may change data."
    if PII_IN_SQL.search(code):
        return "Customers' names, emails and phone numbers can't be queried. Use customer_id or totals."
    if re.search(r"\bdim_customer\b", code, re.I) and re.search(r"(\bselect\s+(distinct\s+)?\*|\w\.\*)", code, re.I):
        return "Don't SELECT * from dim_customer; name the non-personal columns you need."
    return None


def run_select(sql: str, limit: int = 200) -> list[dict]:
    problem = check_sql(sql)
    if problem:
        raise ValueError(problem)
    with connect() as conn:
        cursor = conn.cursor(snowflake.connector.DictCursor)
        cursor.execute(sql.strip().rstrip(";"))
        return [redact_row(r) for r in cursor.fetchmany(limit)]


_last_day: dict = {}


def last_loaded_day() -> dt.date | None:
    """The last day with sales, cached for 10 minutes; None if it can't be looked up."""
    if _last_day and time.monotonic() - _last_day["at"] < 600:
        return _last_day["day"]
    try:
        value = run_select(f"SELECT MAX(transaction_date) AS last_day FROM {SCHEMA}.fact_sales")[0]["LAST_DAY"]
        day = value if isinstance(value, dt.date) else dt.date.fromisoformat(str(value)[:10])
    except Exception:
        day = None
    _last_day.update(day=day, at=time.monotonic())
    return day


# label column -> the dimension table it lives in
LABELS = {
    "department": "dim_item", "class": "dim_item", "subclass": "dim_item",
    "region": "dim_location", "district": "dim_location",
    "location_name": "dim_location", "location_type": "dim_location",
}


@lru_cache(maxsize=1)
def list_labels() -> dict[str, list[str]]:
    """Every distinct current value of the columns a manager might name, e.g. {'department': ['Apparel', ...]}."""
    sql = " UNION ALL ".join(
        f"SELECT '{col}' AS col, {col} AS label FROM {SCHEMA}.{table} WHERE is_current GROUP BY {col}"
        for col, table in LABELS.items()
    )
    found: dict[str, list[str]] = {}
    for row in run_select(sql, limit=500):
        if row["LABEL"]:
            found.setdefault(row["COL"], []).append(row["LABEL"])
    return found

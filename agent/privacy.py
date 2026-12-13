"""Keep customers' personal data out of everything the agent returns."""
import re
from functools import lru_cache

PII_COLUMNS = {"full_name", "email", "phone"}
PII_IN_SQL = re.compile(r"\b(full_name|email|phone)\b", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE = re.compile(r"(?<![\d.,])\+?\d{10}(?![\d.,])")


@lru_cache(maxsize=1)
def _customer_names() -> tuple[str, ...]:
    """Every customer's name, longest first, so the scrubber can mask one if it ever slips through."""
    from agent.connect import connect  # imported here: connect imports this module
    try:
        with connect() as conn:
            cur = conn.cursor()
            cur.execute("SELECT DISTINCT full_name FROM RETAIL_DW.RETAIL_SCHEMA.dim_customer WHERE full_name IS NOT NULL")
            return tuple(sorted((r[0] for r in cur.fetchall()), key=len, reverse=True))
    except Exception:
        return ()


def scrub(text: str) -> str:
    """Mask emails, phone numbers and customer names in free text."""
    if not text:
        return text
    text = PHONE.sub("[phone]", EMAIL.sub("[email]", text))
    for name in _customer_names():
        if name in text:
            text = text.replace(name, "[customer]")
    return text


def redact_row(row: dict) -> dict:
    """Drop personal columns from one result row and mask anything that looks personal."""
    return {
        k: scrub(v) if isinstance(v, str) else v
        for k, v in row.items()
        if k.lower() not in PII_COLUMNS
    }

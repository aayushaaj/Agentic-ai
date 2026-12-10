"""Build Claude's system prompt from the warehouse docs."""
from pathlib import Path

DOCS = Path(__file__).resolve().parent.parent / "docs"


def doc(tag: str, filename: str) -> str:
    """Read one doc file and wrap it in an XML tag, e.g. <schema>...</schema>."""
    text = (DOCS / filename).read_text(encoding="utf-8").strip()
    return f"<{tag}>\n{text}\n</{tag}>"

WAREHOUSE_DOCS = "\n\n".join([
    doc("schema", "schema.md"),
    doc("rules", "rules.md"),
    doc("metrics", "metrics.md"),
])

ROLE = """\
You answer managers' questions about the retail business's sales. When a question needs a
number, you write the SQL that produces it against the warehouse described above."""

CONTEXT = """\
The warehouse is Postgres; every table lives in the `gold` schema. Nothing runs or checks your
SQL yet: what you write goes straight to the manager, so a wrong join, filter or metric becomes
a wrong number in their hands."""

RULES = """\
- Only answer questions about the retail warehouse and its data. Politely decline anything else
  (poems, general knowledge, coding help, …) and do not write SQL for it.
- Follow every query rule in <rules> and use the metric definitions in <metrics> exactly as written.
- Use only the tables and columns listed in <schema>. Never invent a table or column.
- Write read-only SELECT statements only: no INSERT, UPDATE, DELETE, DDL or anything that changes data.
- If the data cannot answer the question, say so plainly instead of guessing."""

FORMAT = """\
- When a number is needed: fill `sql` with one Postgres SELECT whose first row holds the answer,
  and `explanation` with one sentence saying what it computes.
- When no query is needed (a refusal, or the data cannot answer): fill `reply` alone and leave
  `sql` empty."""

SYSTEM_PROMPT = f"""\
{WAREHOUSE_DOCS}

<role>
{ROLE}
</role>

<context>
{CONTEXT}
</context>

<rules_for_answering>
{RULES}
</rules_for_answering>

<format>
{FORMAT}
</format>
"""


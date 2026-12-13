"""Answer one question from the chat. Every turn goes through run_agent, so no guard can be skipped."""
import asyncio
import calendar
import datetime as dt
import json
import re
from collections.abc import AsyncIterator
from decimal import Decimal

from claude_agent_sdk import (
    AgentDefinition,
    AssistantMessage,
    ClaudeAgentOptions,
    HookMatcher,
    ResultMessage,
    TextBlock,
    create_sdk_mcp_server,
    query,
    tool,
)
from dotenv import load_dotenv

from agent import sessions
from agent.connect import check_sql, last_loaded_day, list_labels, run_select
from agent.guard import screen
from agent.privacy import scrub
from agent.prompts import REPORT_WRITER_PROMPT, SYSTEM_PROMPT
from app.contract import Answer, Chart, Usage
from app.steps import record_steps

load_dotenv()

MODEL = "claude-sonnet-5-5"
GROUPING_COL = re.compile(r"(year|quarter|month|week|day|date|_id|_key)$", re.I)
TIME_COL = re.compile(r"(year|quarter|month|week|day|date)$", re.I)
ISO_DATE = re.compile(r"^\d{4}-\d{2}(-\d{2})?")


def _json_default(value: object) -> object:
    """Snowflake NUMBER columns arrive as Decimal; keep them numbers so charts and tables see numbers."""
    return float(value) if isinstance(value, Decimal) else str(value)


def _text(text: str, is_error: bool = False) -> dict:
    out = {"content": [{"type": "text", "text": text}]}
    return out | {"is_error": True} if is_error else out


@tool("run_query", "Run one read-only Snowflake SELECT on the Gold layer; returns rows.", {"sql": str})
async def run_query(args):
    try:
        rows = await asyncio.to_thread(run_select, args["sql"])
        return _text(json.dumps(rows, default=_json_default))
    except Exception as error:
        return _text(f"Query failed: {error}", is_error=True)


@tool("list_labels", "List every department, class, subclass, region, district, location name and location type "
      "in the warehouse, so a manager's wording can be matched to the exact value.", {})
async def labels_tool(args):
    try:
        return _text(json.dumps(await asyncio.to_thread(list_labels)))
    except Exception as error:
        return _text(f"Lookup failed: {error}", is_error=True)


@tool("ask_choices", "Show the manager 2-4 short options to pick from when a question is too vague to answer "
      "with one number (no metric, no period, or only 'how are we doing').",
      {"type": "object",
       "properties": {"question": {"type": "string"},
                      "choices": {"type": "array", "items": {"type": "string"}, "minItems": 2, "maxItems": 4}},
       "required": ["choices"]})
async def ask_choices(args):
    return _text("The choices are shown to the manager as buttons. End your turn now and wait for their pick.")


warehouse = create_sdk_mcp_server("warehouse", tools=[run_query, labels_tool, ask_choices])

REPORT_WRITER = AgentDefinition(
    description="Writes management summaries and reports across several groups, e.g. 'summarise Q3 2026 "
                "by region'. Give it the exact period and grouping.",
    prompt=REPORT_WRITER_PROMPT,
    tools=["mcp__warehouse__run_query", "mcp__warehouse__list_labels"],
    model="sonnet",
    background=False,
)


async def guard_sql(input_data, tool_use_id, context):
    """PreToolUse hook: every run_query call, the report writer's included, passes the same SQL check."""
    problem = check_sql(input_data.get("tool_input", {}).get("sql", ""))
    if not problem:
        return {}
    return {"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": problem,
    }}


def build_options(chat_id: str) -> ClaudeAgentOptions:
    return ClaudeAgentOptions(
        model=MODEL,
        system_prompt=SYSTEM_PROMPT,
        tools=["Agent"],                                     # only built-in: delegate to the report writer
        allowed_tools=["Agent", "mcp__warehouse__run_query", "mcp__warehouse__list_labels",
                       "mcp__warehouse__ask_choices"],
        agents={"report-writer": REPORT_WRITER},
        hooks={"PreToolUse": [HookMatcher(matcher="mcp__warehouse__run_query", hooks=[guard_sql])]},
        env={"ENABLE_TOOL_SEARCH": "false"},
        mcp_servers={"warehouse": warehouse},
        permission_mode="dontAsk",                           # no prompts in a web app
        setting_sources=[],                                  # ignore local CLAUDE.md/settings
        max_budget_usd=0.75,
        resume=sessions.get_session(chat_id),
    )


def fill_from_steps(turn: Answer) -> None:
    """Copy the last query's SQL and rows, and any choices, from the steps into the Answer."""
    runs = [s for s in turn.steps if s.tool == "run_query" and s.ok]
    if runs:
        turn.sql = runs[-1].full_input.get("sql")
        try:
            rows = json.loads(runs[-1].full_output)
        except ValueError:                                   # output was cut off at 4000 characters
            rows = []
        turn.rows = rows if isinstance(rows, list) and len(rows) > 1 else None
        if turn.rows:
            _set_chart(turn)
    asks = [s for s in turn.steps if s.tool == "ask_choices"]
    if asks:
        turn.choices = [str(c) for c in asks[-1].full_input.get("choices", [])][:4]
    for step in turn.steps:                                  # last line of defence for personal data
        step.full_output, step.result = scrub(step.full_output), scrub(step.result)


def _set_chart(turn: Answer) -> None:
    """Attach a chart when rows have a grouping column and a numeric measure.

    ``SUM(...) GROUP BY region`` gives a bar chart of NET_SALES by REGION; a result grouped by
    a period (MONTH, WEEK, a date) with three or more rows gives a line chart instead.
    """
    rows = turn.rows
    if not rows or len(rows) < 2:
        return
    first = rows[0]
    is_num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    text_cols = [k for k, v in first.items() if not is_num(v)]
    # Numeric columns that group rather than measure, e.g. YEAR, MONTH, ISO_WEEK, ITEM_KEY.
    grouping = [k for k, v in first.items() if is_num(v) and GROUPING_COL.search(k)]
    # All-numeric rows such as YEAR, MONTH, NET_SALES: the finest period is the x-axis.
    x = text_cols[0] if text_cols else (grouping[-1] if grouping else next(iter(first)))
    y_candidates = [k for k, v in first.items() if is_num(v) and k != x and k not in grouping]
    if not y_candidates:
        return
    over_time = TIME_COL.search(x) or all(ISO_DATE.match(str(r.get(x, ""))) for r in rows)
    kind = "line" if over_time and len(rows) >= 3 else "bar"
    turn.chart = Chart(type=kind, x=x, y=y_candidates[:1], partial_last=bool(over_time) and _partial_last(rows, x))


def _partial_last(rows: list[dict], x: str) -> bool:
    """True when the last row's period runs past the last loaded day, e.g. October with data to 22 Oct."""
    end = _period_end(rows, x)
    if end is None:
        return False
    last_day = last_loaded_day()
    return last_day is not None and end > last_day


def _period_end(rows: list[dict], x: str) -> dt.date | None:
    """The last day of the last row's period, or None when it can't be told (e.g. MONTH without YEAR)."""
    last, value = rows[-1], rows[-1].get(x)
    if ISO_DATE.match(str(value)) and ISO_DATE.match(str(rows[-2].get(x))):
        day, prev = (dt.date.fromisoformat((str(v)[:10] + "-01")[:10]) for v in (value, rows[-2].get(x)))
        gap = (day - prev).days                              # the spacing tells the grain
        if gap == 7:
            return day + dt.timedelta(days=6)
        if 28 <= gap <= 31:
            return _month_end(day.year, day.month)
        if 89 <= gap <= 92:
            return _month_end(day.year, (day.month - 1) // 3 * 3 + 3)
        if gap in (365, 366):
            return dt.date(day.year, 12, 31)
        return None                                          # daily, or uneven spacing
    if not isinstance(value, int) or isinstance(value, bool):
        return None
    if re.search(r"year$", x, re.I):
        return dt.date(value, 12, 31)
    year = next((v for k, v in last.items() if k != x and re.search(r"(^|_)year$", k, re.I) and isinstance(v, int)), None)
    if year is None:
        return None
    if re.search(r"(^|_)month$", x, re.I) and 1 <= value <= 12:
        return _month_end(year, value)
    if re.search(r"quarter$", x, re.I) and 1 <= value <= 4:
        return _month_end(year, value * 3)
    return None


def _month_end(year: int, month: int) -> dt.date:
    return dt.date(year, month, calendar.monthrange(year, month)[1])


def refuse(turn: Answer, reason: str, text: str) -> Answer:
    turn.blocked, turn.text = reason, text
    return turn


async def run_agent(question: str, chat_id: str, user: str) -> AsyncIterator[Answer]:
    """The only path to Claude: chat ownership -> input guard -> agent with SQL hook -> output scrub."""
    turn = Answer()
    if not sessions.claim(chat_id, user):
        yield refuse(turn, "this chat belongs to another user",
                     "This conversation belongs to someone else. Please start a new chat.")
        return
    reason = screen(question)
    if reason:
        yield refuse(turn, reason, "I can only answer questions about the retail sales data, "
                                   "and I can't change data or share customers' personal details.")
        return

    async for message in query(prompt=question, options=build_options(chat_id)):
        record_steps(turn, message)
        fill_from_steps(turn)
        if isinstance(message, AssistantMessage) and not getattr(message, "parent_tool_use_id", None):
            for block in message.content:
                if isinstance(block, TextBlock):
                    turn.text += block.text + "\n\n"
        elif isinstance(message, ResultMessage):
            turn.text = message.result or turn.text
            if message.session_id:
                sessions.save(chat_id, user, message.session_id)
            u = message.usage or {}
            turn.usage = Usage(
                input_tokens=u.get("input_tokens", 0),
                output_tokens=u.get("output_tokens", 0),
                cost_usd=message.total_cost_usd or 0.0,
            )
        turn.text = scrub(turn.text)
        yield turn


async def answer(question: str, chat_id: str, user: str) -> AsyncIterator[Answer]:
    """Yield the answer as it grows; the UI redraws on every yield."""
    async for turn in run_agent(question, chat_id, user):
        yield turn

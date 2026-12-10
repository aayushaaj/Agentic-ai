"""Answer one question from the chat; day 2 writes SQL from the warehouse docs."""
from collections.abc import AsyncIterator
from pathlib import Path

from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query, TextBlock, AssistantMessage, tool, create_sdk_mcp_server
from dotenv import load_dotenv

from app.contract import Answer, Usage
from app.steps import record_steps
from agent.prompts import SYSTEM_PROMPT
from agent.reply import SqlReply
from agent.connect import run_select
import asyncio, json
load_dotenv()  

PLAYGROUND = Path(__file__).resolve().parent.parent / "playground"

@tool("run_query", "Run one read-only Snowflake SELECT on the Gold layer; returns rows.", {"sql": str})
async def run_query(args):
    try:
        # Get SQL provided by Claude
        sql = args["sql"]
        # Execute the query without blocking the event loop
        query_results = await asyncio.to_thread(run_select, sql)
        # Convert results to JSON text
        results_json = json.dumps(query_results, default=str)
        # Return results to Claude
        return {
            "content": [
                { "type": "text",
                "text": results_json }] }
    except Exception as error:
        # Return the error to Claude
        return {
            "content": [
                {
                    "type": "text",
                    "text": f"Query failed: {error}"
                }
            ],
            "is_error": True
        }
# Create MCP server and register the query tool
warehouse = create_sdk_mcp_server(
    "warehouse",
    tools=[run_query]
)

async def answer(question: str, chat_id: str, user: str) -> AsyncIterator[Answer]:
    """Yield the answer as it grows; the UI redraws on every yield."""
    turn = Answer()
    options = ClaudeAgentOptions(
        model="claude-sonnet-5-5",
        system_prompt=SYSTEM_PROMPT,
        # output_format={"type": "json_schema", "schema": SqlReply.model_json_schema()},
        allowed_tools=["mcp__warehouse__run_query"], 
        mcp_servers={"warehouse":warehouse},                                  # day 2 only writes SQL; nothing runs it
        permission_mode="dontAsk",                      # no prompts in a web app
        setting_sources=[],                                 # ignore local CLAUDE.md/settings
        max_budget_usd=0.50,
    )
    async for message in query(prompt=question, options=options):
        record_steps(turn, message)                         # tool calls → steps in the UI
        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, TextBlock):
                    turn.text += block.text + "\n\n"
        elif isinstance(message, ResultMessage):
            out = message.structured_output or {}
            # reply = SqlReply(**out)
            # turn.messages.append({"structured_output": out})   # the day-2 checker reads sql here
            # if reply.sql:
            #     turn.text = f"```sql\n{reply.sql}\n```\n\n{reply.explanation or ''}"
            # elif reply.reply:
            #     turn.text = reply.reply
            turn.text = message.result or turn.text
            u = message.usage or {}
            turn.usage = Usage(
                input_tokens=u.get("input_tokens", 0),
                output_tokens=u.get("output_tokens", 0),
                cost_usd=message.total_cost_usd or 0.0,
            )
        yield turn
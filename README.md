# Ycotek Retail Agent

A chat app that answers managers' questions about the retail warehouse in plain English. Claude
writes read-only Snowflake SQL, runs it, and replies with the number, the rows behind it, and a
bar chart when the result is grouped.

Built with the Claude Agent SDK, FastAPI and Snowflake during the Ycotek bootcamp AI module.

## Quick start

You need Docker and [just](https://just.systems/man/en/packages.html).

```bash
cp .env.example .env     # fill in CLAUDE_CODE_OAUTH_TOKEN and the SNOWFLAKE_* values
just start               # build and serve the chat
```

Open http://localhost:8501. The repo is mounted into the container, so edits to `agent/` and
`app/` reload by themselves.

| Command        | What it does                                                    |
| -------------- | --------------------------------------------------------------- |
| `just start`   | Build the image and start the app                               |
| `just stop`    | Stop the app                                                    |
| `just restart` | Restart the app (e.g. after changing `.env`)                    |
| `just check 3` | Score one day's check questions; `just check all` runs days 3–9 |
| `just install` | Optional local environment, so your editor knows the packages   |

## Configuration

Set these in `.env` (never committed):

- `CLAUDE_CODE_OAUTH_TOKEN`: authenticates the Agent SDK.
- `SNOWFLAKE_ACCOUNT`, `SNOWFLAKE_USER`, `SNOWFLAKE_PASSWORD`, `SNOWFLAKE_WAREHOUSE`,
  `SNOWFLAKE_DATABASE`, `SNOWFLAKE_SCHEMA`, `SNOWFLAKE_ROLE`: use a **read-only** role on the
  Gold layer (`RETAIL_DW.RETAIL_SCHEMA`).

## How a question is answered

Every turn goes through `run_agent` in `agent/answer.py`, so no step can be skipped:

1. **Chat ownership** (`agent/sessions.py`): a chat belongs to the user who opened it. Its SDK
   session id is stored in `.sessions.json`, so follow-ups resume after a reload.
2. **Input guard** (`agent/guard.py`): requests to change data, switch role, reveal the prompt or
   get customers' contact details are refused before Claude runs.
3. **Agent**: Claude, with the warehouse docs in its system prompt (`agent/prompts.py`), uses:
   - `run_query`: one read-only SELECT
   - `list_labels`: exact department, region and location spellings
   - `ask_choices`: clickable options when a question is too vague
   - `report-writer` subagent: summaries across several groups

   A `PreToolUse` hook runs `check_sql` (`agent/connect.py`) on every query, the subagent's
   included: one SELECT, no writes, no personal columns.

4. **Privacy** (`agent/privacy.py`): result rows lose `full_name`, `email` and `phone`, and all
   text is scrubbed of emails, phone numbers and customer names.
5. **Answer** (`app/contract.py`): text, SQL, rows, token cost and, for grouped results, a bar
   chart, streamed to the page as it grows.

## Project layout

```
agent/        the agent: pipeline, tools, guards, prompts, sessions
app/          FastAPI server and the single-page chat UI (app/static/index.html)
docs/         schema, query rules and metric definitions fed to the agent
checks/       each day's check questions (dayNN.yaml) and the scorer (run.py)
db/           Postgres seed scripts from the starter (not used with Snowflake)
playground/   the day 1 exercise: utils.py and its tests
```

# Retail agent: bootcamp starter

The app you build over the ten days of the Ycotek bootcamp's AI module: a chat that answers
questions about the retail warehouse in plain English.

You need Docker, [just](https://just.systems/man/en/packages.html) and an Anthropic API key.

```bash
cp .env.example .env     # add your Anthropic API key
just start               # builds the app, loads the warehouse once, serves the chat
```

Then open http://localhost:8501. The first start builds the image and loads the seeded warehouse,
which takes a few minutes; later starts take seconds.

The app runs in Docker with this folder mounted, so your edits reload by themselves. Claude works
inside the container too, so the commands it runs can't reach the rest of your laptop.

```bash
just check 1             # the day's check, with just start running; `all` runs days 3 to 9
just stop                # stop everything; the warehouse keeps its data
just install             # optional: a local environment, so your editor knows the packages
```

## What is already here

- `app/` is the chat UI. Don't edit it. It calls `answer()` and draws whatever fields of the
  returned `Answer` (`app/contract.py`) are filled.
- `agent/answer.py` is where you start. It yields one `Answer` and does nothing else yet.
- `docs/` describes the warehouse for the agent: tables, metric definitions and query rules.
- `db/seed.py` builds a seeded copy of the Gold layer, for days 1–2 and as a fallback later.
- `checks/` holds each day's check questions and the checker behind `just check`.
- `playground/` is a small file with bugs, for day 1. `git checkout playground/` puts it back.

## How the agent works (this repo)

Every chat turn goes through `run_agent` in `agent/answer.py`:

1. **Chat ownership** (`agent/sessions.py`): a chat belongs to the user who opened it. Its SDK
   session id is kept in `.sessions.json`, so follow-ups resume after a reload, and another user's
   question in that chat is refused.
2. **Input guard** (`agent/guard.py`): rule-breaking, data-changing, role-play, system-prompt and
   contact-detail requests are refused before Claude runs.
3. **Agent** with tools `run_query`, `list_labels`, `ask_choices` and a foreground
   `report-writer` subagent. A `PreToolUse` hook runs the same SQL check (`agent/connect.py:
   check_sql`) on every query, the subagent's included: one SELECT, nothing that writes, no
   personal columns.
4. **Personal data** (`agent/privacy.py`): result rows lose `full_name`/`email`/`phone`, and text and
   step output are scrubbed of emails, phone numbers and customer names.

`tests/` holds offline tests for the guards: `docker compose exec app python -m pytest -q tests`.

## Your own Gold layer

This copy runs on Snowflake (`RETAIL_DW.RETAIL_SCHEMA`, DDL in `init_gold.sql`). Set the
`SNOWFLAKE_*` variables in `.env` (see `.env.example`) for a read-only role, then `just restart`.
The original Postgres notes follow.


From day 3 the agent queries the Gold layer you built in Module 2. Set `APP_DATABASE_URL` in `.env`
to a read-only role on it, using `host.docker.internal` for a database on your machine, then
restart. For day 6, `WAREHOUSE_ADMIN_URL=… just customers` adds loyalty customers to it.

Each day's finished result lives on the `day-NN` branch, published after that day's check.

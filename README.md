# Terra Climate Action Tracker

Terra is a working MVP for turning an illustrative carbon baseline into ranked, measurable action. It combines a FastAPI application, an OpenAI Agents SDK planner, and an opt-in Composio adapter.

## What works

- Calculates annual emissions across electricity, driving, flights, diet, and waste.
- Ranks actions using impact, confidence, cost, and effort.
- Tracks planned, in-progress, and verified reductions.
- Persists changes in a small local JSON store.
- Generates a focused 90-day plan with the OpenAI Agents SDK.
- Can expose Composio tools to the planner after explicit opt-in.

The included emission factors are illustrative global averages. They are not suitable for audited reporting without replacement by verified local factors.

## Run locally

### One-click Windows setup

Extract the project, then double-click `START_TERRA.bat`. The launcher creates the Python environment, installs the app and Composio integration, privately asks for any missing keys, starts the server, and opens the dashboard. Keys are written only to the ignored local `.env.local` file and are never printed.

### Manual setup

```bash
cd climate-action-tracker
python -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
uvicorn app:app --reload
```

Open `http://127.0.0.1:8000`.

The app reads `OPENAI_API_KEY` from the parent workspace `.env.local` or from this project's `.env.local`.

## Enable Composio

Composio is deliberately disabled by default so the AI cannot act on external apps unexpectedly.

1. Install the optional packages: `pip install -e '.[composio]'`.
2. Add `COMPOSIO_API_KEY` to `.env.local`.
3. Set `COMPOSIO_ENABLED=true`.
4. Set a stable `COMPOSIO_USER_ID` for the connected account.
5. Set `COMPOSIO_TOOLKITS` to the smallest toolkit allowlist you need (the example uses Google Sheets and Slack).
6. Use the Composio dashboard to authorize only the external accounts the tracker needs.

The current adapter uses Composio's `OpenAIAgentsProvider`. For production, narrow the configured toolkits further to read-only actions and add human approval before any external write.

## Verify

```bash
pytest -q
```

Health endpoint: `GET /health`.

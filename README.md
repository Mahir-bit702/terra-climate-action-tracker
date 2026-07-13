# Terra Climate Action Tracker

[![Tests](https://github.com/Mahir-bit702/terra-climate-action-tracker/actions/workflows/tests.yml/badge.svg)](https://github.com/Mahir-bit702/terra-climate-action-tracker/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/Python-3.11%2B-1f6f54)
![FastAPI](https://img.shields.io/badge/FastAPI-0.116%2B-1f6f54)
![License](https://img.shields.io/badge/status-portfolio%20MVP-b5d34d)

**Terra turns an emissions baseline into a ranked, measurable 90-day climate plan.** It combines transparent calculations, evidence tracking, OpenAI Agents SDK planning, and opt-in Composio actions for Google Sheets and Slack.

![Terra dashboard](docs/dashboard.png)

## Why this project exists

Climate targets often fail between ambition and execution. Terra keeps the operational layer in one place:

- a transparent annual emissions baseline;
- a ranked register of reduction actions;
- owners, deadlines, confidence, and evidence;
- estimated versus verified reductions;
- AI-generated 90-day priorities;
- deliberate, confirmed actions in connected apps.

Terra is a planning tool, **not an audited greenhouse-gas inventory**.

## Highlights

- **Sourced factors:** selectable 2024 Malaysian electricity-grid factors plus official 2025 transport and waste factors.
- **Per-user workspaces:** SQLite persistence, PBKDF2 password hashing, and server-side sessions.
- **Measurable action:** impact, confidence, cost, effort, owner, deadline, status, and evidence.
- **Agentic planning:** a focused OpenAI Agents SDK agent with deterministic calculation tools.
- **Connected execution:** user-scoped Google Sheets and Slack OAuth connections followed by confirmed external writes through Composio.
- **Safe defaults:** secrets, databases, local evidence, caches, and virtual environments are ignored.
- **Portfolio-ready:** responsive UI, one-click Windows setup, Docker, Render blueprint, and GitHub Actions CI.

## Architecture

```mermaid
flowchart TD
    UI[Responsive dashboard] --> API[FastAPI API]
    API --> DB[(SQLite users and tracker data)]
    API --> Calc[Deterministic factor engine]
    API --> Agent[OpenAI Agents SDK]
    Agent --> Calc
    Agent --> Comp[Composio tools]
    Comp --> Sheets[Google Sheets]
    Comp --> Slack[Slack]
```

## Emissions methodology

The active factor set and each factor's source are returned by the API and displayed in the interface.

- **Malaysia electricity:** Energy Commission Malaysia, *Grid Emission Factor in Malaysia, 2022–2024 (Provisional)*. The 2024 factors are 0.740 kg CO2e/kWh for Peninsular Malaysia, 0.539 for Sabah, and 0.199 for Sarawak.
- **Driving:** UK Government 2025 average car, unknown fuel factor: 0.17304 kg CO2e/km.
- **Flights:** UK Government 2025 international average passenger factor including indirect non-CO2 effects: 0.14253 kg CO2e/passenger-km.
- **Waste:** UK Government 2025 household residual waste sent to landfill: 0.49724244 kg CO2e/kg.
- **Diet:** deliberately labelled as a planning proxy pending supplier-specific life-cycle data.

See [the full methodology](docs/methodology.md), including source links and limitations.

## One-click Windows setup

1. Download and extract the repository.
2. Double-click `START_TERRA.bat`.
3. Enter any missing API keys into the hidden prompts.
4. Terra installs its dependencies, starts, and opens automatically.

The keys are written only to the ignored local `.env.local` file and are never printed.

## Manual setup

```bash
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
cp .env.example .env.local
uvicorn app:app --reload
```

Open http://127.0.0.1:8000.

## Environment variables

| Variable | Purpose |
| --- | --- |
| `OPENAI_API_KEY` | Enables the AI 90-day planner. |
| `OPENAI_MODEL` | Defaults to `gpt-5.4-mini`. |
| `COMPOSIO_API_KEY` | Enables connected-app tools. |
| `COMPOSIO_ENABLED` | Must be `true` before Composio tools are exposed. |
| `COMPOSIO_TOOLKITS` | Toolkit allowlist; defaults to Google Sheets and Slack. |
| `PUBLIC_BASE_URL` | Optional public origin used for OAuth callbacks; otherwise inferred from the request. |
| `TRACKER_DB_FILE` | SQLite path; defaults to `data/terra.db`. |
| `SESSION_COOKIE_SECURE` | Set to `true` behind production HTTPS. |

## Enable Google Sheets and Slack

```bash
python -m pip install -e ".[composio]"
```

Then configure `COMPOSIO_API_KEY` and set `COMPOSIO_ENABLED=true`. Signed-in users can click **Connect Google Sheets** or **Connect Slack** to complete a hosted, user-scoped OAuth flow. The interface asks for confirmation immediately before every external write.

## Test

```bash
python -m pip install -e ".[test]"
pytest -q
```

The suite covers calculations, regional factors, authentication, session handling, protected routes, action updates, and external-write confirmation gates.

## Docker

```bash
docker build -t terra .
docker run --rm -p 8000:8000 --env-file .env.local terra
```

`render.yaml` provides a free-tier demo blueprint. Its SQLite file is ephemeral on the free tier; use a persistent disk or managed database before treating it as production storage.

## Security notes

- Passwords are hashed with PBKDF2-HMAC-SHA256 and a unique random salt.
- Session tokens are random, stored server-side as SHA-256 hashes, and delivered in `HttpOnly` cookies.
- Cookies use `SameSite=Lax`; production deployments should enable the secure-cookie flag over HTTPS.
- `.env.local`, databases, local tracker data, and caches are excluded from Git and Docker contexts.
- External Composio writes require an explicit confirmation from the signed-in user.

## Current limitations

- The calculator is suitable for planning, not regulatory disclosure or assurance.
- UK-derived travel and waste factors are proxies when used in Malaysia.
- SQLite is intended for a small demo; a production multi-instance deployment should use PostgreSQL.
- The diet factor should be replaced with supplier or recipe-specific life-cycle data.

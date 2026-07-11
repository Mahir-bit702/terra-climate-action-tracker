from __future__ import annotations

import os
import uuid
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT.parent / ".env.local")
load_dotenv(ROOT / ".env.local")

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from agent import create_plan
from climate import action_score, annual_emissions, summarize_actions
from composio_service import get_tools, status as composio_status
from store import JsonStore


app = FastAPI(title="Terra Climate Action Tracker", version="0.1.0")
store = JsonStore()
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


class Inputs(BaseModel):
    electricity: float = Field(ge=0)
    driving: float = Field(ge=0)
    flights: float = Field(ge=0)
    diet: float = Field(ge=0)
    waste: float = Field(ge=0)


class ActionCreate(BaseModel):
    title: str = Field(min_length=3, max_length=140)
    category: str
    reduction: float = Field(ge=0, le=100000)
    cost: str = "low"
    effort: str = "medium"
    confidence: int = Field(default=70, ge=0, le=100)
    status: str = "planned"
    owner: str = "Unassigned"
    deadline: str = ""
    evidence: str = ""


class ActionUpdate(BaseModel):
    status: str | None = None
    evidence: str | None = None


def dashboard_payload() -> dict:
    state = store.read()
    actions = state["actions"]
    for action in actions:
        action["score"] = action_score(
            float(action["reduction"]), action["cost"], action["effort"], int(action["confidence"])
        )
    actions.sort(key=lambda item: item["score"], reverse=True)
    return {
        **state,
        "emissions": annual_emissions(state["inputs"]),
        "progress": summarize_actions(actions),
        "integrations": composio_status(),
    }


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "ai_configured": bool(os.getenv("OPENAI_API_KEY"))}


@app.get("/api/dashboard")
async def dashboard() -> dict:
    return dashboard_payload()


@app.put("/api/inputs")
async def update_inputs(inputs: Inputs) -> dict:
    state = store.read()
    state["inputs"] = inputs.model_dump()
    store.write(state)
    return dashboard_payload()


@app.post("/api/actions", status_code=201)
async def add_action(action: ActionCreate) -> dict:
    state = store.read()
    item = {"id": f"act-{uuid.uuid4().hex[:8]}", **action.model_dump()}
    state["actions"].append(item)
    store.write(state)
    return item


@app.patch("/api/actions/{action_id}")
async def update_action(action_id: str, update: ActionUpdate) -> dict:
    state = store.read()
    item = next((a for a in state["actions"] if a["id"] == action_id), None)
    if item is None:
        raise HTTPException(status_code=404, detail="Action not found")
    patch = update.model_dump(exclude_none=True)
    if patch.get("status") not in {None, "planned", "in_progress", "done"}:
        raise HTTPException(status_code=422, detail="Invalid status")
    item.update(patch)
    store.write(state)
    return item


@app.post("/api/ai/plan")
async def ai_plan() -> dict:
    if not os.getenv("OPENAI_API_KEY"):
        raise HTTPException(status_code=503, detail="OPENAI_API_KEY is not configured")
    payload = dashboard_payload()
    user_id = os.getenv("COMPOSIO_USER_ID", "climate-demo-user")
    try:
        tools = get_tools(user_id)
        plan = await create_plan(payload, tools)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Planner failed: {type(exc).__name__}") from exc
    return {"plan": plan}


@app.get("/api/integrations")
async def integrations() -> dict:
    return composio_status()

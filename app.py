from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT.parent / ".env.local")
load_dotenv(ROOT / ".env.local")

from fastapi import Cookie, Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, EmailStr, Field
from starlette.concurrency import run_in_threadpool

from agent import create_plan, run_connected_action
from climate import FACTOR_SETS, action_score, annual_emissions, factor_catalog, summarize_actions
from composio_service import connection_status, create_connection_link, get_tools, status as composio_status
from database import Database


SESSION_COOKIE = "terra_session"
app = FastAPI(title="Terra Climate Action Tracker", version="1.0.0")
database = Database()
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class Inputs(BaseModel):
    electricity: float = Field(ge=0)
    driving: float = Field(ge=0)
    flights: float = Field(ge=0)
    diet: float = Field(ge=0)
    waste: float = Field(ge=0)


class ProfileUpdate(BaseModel):
    factor_set: str


class ActionCreate(BaseModel):
    title: str = Field(min_length=3, max_length=140)
    category: Literal["electricity", "driving", "flights", "diet", "waste"]
    reduction: float = Field(ge=0, le=100000)
    cost: Literal["low", "medium", "high"] = "low"
    effort: Literal["low", "medium", "high"] = "medium"
    confidence: int = Field(default=70, ge=0, le=100)
    status: Literal["planned", "in_progress", "done"] = "planned"
    owner: str = Field(default="Unassigned", max_length=80)
    deadline: str = Field(default="", max_length=10)
    evidence: str = Field(default="", max_length=1000)


class ActionUpdate(BaseModel):
    status: Literal["planned", "in_progress", "done"] | None = None
    evidence: str | None = Field(default=None, max_length=1000)


class SlackShareRequest(BaseModel):
    channel: str = Field(pattern=r"^#?[A-Za-z0-9_-]{1,79}$")
    confirmed: bool


class ExportRequest(BaseModel):
    confirmed: bool


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=14 * 24 * 60 * 60,
        httponly=True,
        samesite="lax",
        secure=os.getenv("SESSION_COOKIE_SECURE", "false").lower() == "true",
    )


def current_user(session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user = database.user_for_session(session)
    if user is None:
        raise HTTPException(status_code=401, detail="Authentication required")
    return user


def dashboard_payload(user_id: str) -> dict:
    state = database.read_state(user_id)
    factor_set = state["profile"].get("factor_set", "malaysia_peninsular_2024")
    actions = state["actions"]
    for action in actions:
        action["score"] = action_score(
            float(action["reduction"]), action["cost"], action["effort"], int(action["confidence"])
        )
    actions.sort(key=lambda item: item["score"], reverse=True)
    return {
        **state,
        "emissions": annual_emissions(state["inputs"], factor_set),
        "factor_catalog": factor_catalog(factor_set),
        "progress": summarize_actions(actions),
        "integrations": composio_status(),
    }


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "ai_configured": bool(os.getenv("OPENAI_API_KEY"))}


@app.get("/api/auth/status")
async def auth_status(session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> dict:
    user = database.user_for_session(session)
    return {"authenticated": user is not None, "user": user}


@app.post("/api/auth/register", status_code=201)
async def register(payload: RegisterRequest, response: Response) -> dict:
    if not payload.name.strip():
        raise HTTPException(status_code=422, detail="Name cannot be blank")
    try:
        user = database.create_user(str(payload.email), payload.name, payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    set_session_cookie(response, database.create_session(user["id"]))
    return {"user": user}


@app.post("/api/auth/login")
async def login(payload: LoginRequest, response: Response) -> dict:
    user = database.authenticate(str(payload.email), payload.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    set_session_cookie(response, database.create_session(user["id"]))
    return {"user": user}


@app.post("/api/auth/logout", status_code=204)
async def logout(response: Response, session: str | None = Cookie(default=None, alias=SESSION_COOKIE)) -> None:
    database.delete_session(session)
    response.delete_cookie(SESSION_COOKIE)


@app.get("/api/dashboard")
async def dashboard(user: dict = Depends(current_user)) -> dict:
    return dashboard_payload(user["id"])


@app.put("/api/inputs")
async def update_inputs(inputs: Inputs, user: dict = Depends(current_user)) -> dict:
    state = database.read_state(user["id"])
    state["inputs"] = inputs.model_dump()
    database.write_state(user["id"], state)
    return dashboard_payload(user["id"])


@app.patch("/api/profile")
async def update_profile(update: ProfileUpdate, user: dict = Depends(current_user)) -> dict:
    if update.factor_set not in FACTOR_SETS:
        raise HTTPException(status_code=422, detail="Unknown factor set")
    state = database.read_state(user["id"])
    state["profile"]["factor_set"] = update.factor_set
    database.write_state(user["id"], state)
    return dashboard_payload(user["id"])


@app.post("/api/actions", status_code=201)
async def add_action(action: ActionCreate, user: dict = Depends(current_user)) -> dict:
    state = database.read_state(user["id"])
    item = {"id": f"act-{uuid.uuid4().hex[:8]}", **action.model_dump()}
    state["actions"].append(item)
    database.write_state(user["id"], state)
    return item


@app.patch("/api/actions/{action_id}")
async def update_action(action_id: str, update: ActionUpdate, user: dict = Depends(current_user)) -> dict:
    state = database.read_state(user["id"])
    item = next((a for a in state["actions"] if a["id"] == action_id), None)
    if item is None:
        raise HTTPException(status_code=404, detail="Action not found")
    patch = update.model_dump(exclude_none=True)
    item.update(patch)
    database.write_state(user["id"], state)
    return item


@app.post("/api/ai/plan")
async def ai_plan(user: dict = Depends(current_user)) -> dict:
    if not os.getenv("OPENAI_API_KEY"):
        raise HTTPException(status_code=503, detail="OPENAI_API_KEY is not configured")
    payload = dashboard_payload(user["id"])
    try:
        plan = await create_plan(payload)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Planner failed: {type(exc).__name__}") from exc
    return {"plan": plan}


@app.get("/api/integrations")
async def integrations(user: dict = Depends(current_user)) -> dict:
    return await run_in_threadpool(composio_status, user["id"])


@app.post("/api/integrations/connect/{integration}")
async def connect_integration(
    integration: Literal["google-sheets", "slack"],
    request: Request,
    user: dict = Depends(current_user),
) -> dict:
    if not composio_status()["enabled"]:
        raise HTTPException(status_code=503, detail="Composio is not enabled")
    connections = await run_in_threadpool(connection_status, user["id"])
    connection_key = "google_sheets" if integration == "google-sheets" else "slack"
    if connections[connection_key]:
        return {"connected": True}
    base_url = os.getenv("PUBLIC_BASE_URL", str(request.base_url)).rstrip("/")
    callback_url = f"{base_url}/?integration={integration}"
    try:
        redirect_url = await run_in_threadpool(create_connection_link, user["id"], integration, callback_url)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Connection setup failed: {type(exc).__name__}") from exc
    return {"connected": False, "redirect_url": redirect_url}


@app.post("/api/integrations/google-sheets")
async def export_google_sheet(request: ExportRequest, user: dict = Depends(current_user)) -> dict:
    if not request.confirmed:
        raise HTTPException(status_code=400, detail="Explicit confirmation is required")
    if not composio_status()["enabled"]:
        raise HTTPException(status_code=503, detail="Composio is not enabled")
    connections = await run_in_threadpool(connection_status, user["id"])
    if not connections["google_sheets"]:
        raise HTTPException(status_code=409, detail="Connect Google Sheets first")
    try:
        tools = await run_in_threadpool(get_tools, user["id"], ["GOOGLESHEETS"])
        result = await run_connected_action(
            "Create a Google Sheet named 'Terra Climate Action Tracker' containing a baseline summary and action register.",
            dashboard_payload(user["id"]),
            tools,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Google Sheets export failed: {type(exc).__name__}") from exc
    return {"result": result}


@app.post("/api/integrations/slack")
async def share_slack(request: SlackShareRequest, user: dict = Depends(current_user)) -> dict:
    if not request.confirmed:
        raise HTTPException(status_code=400, detail="Explicit confirmation is required")
    if not composio_status()["enabled"]:
        raise HTTPException(status_code=503, detail="Composio is not enabled")
    connections = await run_in_threadpool(connection_status, user["id"])
    if not connections["slack"]:
        raise HTTPException(status_code=409, detail="Connect Slack first")
    try:
        tools = await run_in_threadpool(get_tools, user["id"], ["SLACK"])
        result = await run_connected_action(
            f"Post a concise climate progress summary to the Slack channel {request.channel}. Send only one message.",
            dashboard_payload(user["id"]),
            tools,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Slack share failed: {type(exc).__name__}") from exc
    return {"result": result}

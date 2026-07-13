"""Opt-in Composio adapter. Disabled unless COMPOSIO_ENABLED=true."""

from __future__ import annotations

import os


SUPPORTED_TOOLKITS = {
    "google-sheets": "GOOGLESHEETS",
    "slack": "SLACK",
}


def _enabled() -> bool:
    return os.getenv("COMPOSIO_ENABLED", "false").lower() == "true" and bool(os.getenv("COMPOSIO_API_KEY"))


def _client():
    os.environ.setdefault("COMPOSIO_CACHE_DIR", "data/.composio")
    try:
        from composio import Composio
    except ImportError as exc:
        raise RuntimeError("Install the composio optional dependencies first") from exc
    return Composio()


def connection_status(user_id: str) -> dict[str, bool]:
    """Return active toolkit connections scoped to one Terra user."""
    connected = {"google_sheets": False, "slack": False}
    if not _enabled():
        return connected
    accounts = _client().connected_accounts.list(user_ids=[user_id], statuses=["ACTIVE"], limit=100)
    active = {item.toolkit.slug.upper() for item in accounts.items}
    connected["google_sheets"] = "GOOGLESHEETS" in active
    connected["slack"] = "SLACK" in active
    return connected


def _auth_config_id(client, toolkit: str) -> str:
    env_name = f"COMPOSIO_{toolkit}_AUTH_CONFIG_ID"
    configured = os.getenv(env_name)
    if configured:
        return configured
    configs = client.auth_configs.list(toolkit_slug=toolkit)
    if configs.items:
        return sorted(configs.items, key=lambda item: item.created_at, reverse=True)[0].id
    created = client.auth_configs.create(
        toolkit,
        {
            "type": "use_composio_managed_auth",
            "tool_access_config": {"tools_for_connected_account_creation": []},
        },
    )
    return created.id


def create_connection_link(user_id: str, integration: str, callback_url: str) -> str:
    """Create a hosted, user-scoped Composio OAuth link."""
    if not _enabled():
        raise RuntimeError("Composio is not enabled")
    toolkit = SUPPORTED_TOOLKITS.get(integration)
    if toolkit is None:
        raise ValueError("Unsupported integration")
    client = _client()
    request = client.connected_accounts.link(
        user_id=user_id,
        auth_config_id=_auth_config_id(client, toolkit),
        callback_url=callback_url,
    )
    if not request.redirect_url:
        raise RuntimeError("Composio did not return an authorization URL")
    return request.redirect_url


def status(user_id: str | None = None) -> dict[str, object]:
    enabled = os.getenv("COMPOSIO_ENABLED", "false").lower() == "true"
    key_present = bool(os.getenv("COMPOSIO_API_KEY"))
    connections = {"google_sheets": False, "slack": False}
    connection_check = "not_requested"
    if enabled and key_present and user_id:
        try:
            connections = connection_status(user_id)
            connection_check = "ok"
        except Exception:
            connection_check = "unavailable"
    return {
        "enabled": enabled and key_present,
        "configured": key_present,
        "mode": "opt-in",
        "connections": connections,
        "connection_check": connection_check,
        "message": (
            "Composio is ready; connect each app before using it."
            if enabled and key_present
            else "Add COMPOSIO_API_KEY and set COMPOSIO_ENABLED=true to connect external apps."
        ),
    }


def get_tools(user_id: str, toolkits: list[str] | None = None) -> list:
    """Return provider-wrapped tools only after explicit environment opt-in."""
    current = status()
    if not current["enabled"]:
        raise RuntimeError("Composio is not enabled")
    os.environ.setdefault("COMPOSIO_CACHE_DIR", "data/.composio")
    try:
        from composio import Composio
        from composio_openai_agents import OpenAIAgentsProvider
    except ImportError as exc:
        raise RuntimeError("Install the composio optional dependencies first") from exc

    composio = Composio(provider=OpenAIAgentsProvider())
    selected = toolkits or [
        name.strip()
        for name in os.getenv("COMPOSIO_TOOLKITS", "GOOGLESHEETS,SLACK").split(",")
        if name.strip()
    ]
    return list(composio.tools.get(user_id=user_id, toolkits=selected))

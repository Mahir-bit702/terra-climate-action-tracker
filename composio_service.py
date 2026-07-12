"""Opt-in Composio adapter. Disabled unless COMPOSIO_ENABLED=true."""

from __future__ import annotations

import os


def status() -> dict[str, object]:
    enabled = os.getenv("COMPOSIO_ENABLED", "false").lower() == "true"
    key_present = bool(os.getenv("COMPOSIO_API_KEY"))
    return {
        "enabled": enabled and key_present,
        "configured": key_present,
        "mode": "opt-in",
        "message": (
            "Composio tools are available to the planner."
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

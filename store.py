"""Small JSON repository. Replace with a database for multi-user deployment."""

from __future__ import annotations

import json
import os
from copy import deepcopy
from pathlib import Path
from threading import Lock


DEFAULT_STATE = {
    "profile": {"name": "Green Horizon", "target_year": 2030, "reduction_target": 45},
    "inputs": {"electricity": 420, "driving": 900, "flights": 7200, "diet": 1.2, "waste": 12},
    "actions": [
        {
            "id": "act-solar",
            "title": "Switch 60% of electricity to renewable supply",
            "category": "electricity",
            "reduction": 1.44,
            "cost": "medium",
            "effort": "medium",
            "confidence": 88,
            "status": "in_progress",
            "owner": "Facilities",
            "deadline": "2026-10-30",
            "evidence": "Utility tariff quotation requested",
        },
        {
            "id": "act-flights",
            "title": "Replace two regional flights with rail or remote meetings",
            "category": "flights",
            "reduction": 0.76,
            "cost": "low",
            "effort": "low",
            "confidence": 81,
            "status": "planned",
            "owner": "Operations",
            "deadline": "2026-09-15",
            "evidence": "Travel policy draft",
        },
        {
            "id": "act-drive",
            "title": "Introduce two car-free commute days each week",
            "category": "driving",
            "reduction": 0.69,
            "cost": "low",
            "effort": "medium",
            "confidence": 74,
            "status": "planned",
            "owner": "People team",
            "deadline": "2026-08-31",
            "evidence": "Baseline commute survey scheduled",
        },
        {
            "id": "act-food",
            "title": "Make half of catered meals plant-forward",
            "category": "diet",
            "reduction": 0.31,
            "cost": "low",
            "effort": "low",
            "confidence": 79,
            "status": "done",
            "owner": "Events",
            "deadline": "2026-06-30",
            "evidence": "Three months of catering invoices verified",
        },
    ],
}


class JsonStore:
    def __init__(self, path: str | None = None):
        raw_path = path or os.getenv("TRACKER_DATA_FILE", "data/tracker.json")
        self.path = Path(raw_path)
        self._lock = Lock()
        self._state = self._load()

    def _load(self) -> dict:
        if self.path.exists():
            return json.loads(self.path.read_text(encoding="utf-8"))
        return deepcopy(DEFAULT_STATE)

    def read(self) -> dict:
        with self._lock:
            return deepcopy(self._state)

    def write(self, state: dict) -> dict:
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(state, indent=2), encoding="utf-8")
            self._state = deepcopy(state)
            return deepcopy(self._state)

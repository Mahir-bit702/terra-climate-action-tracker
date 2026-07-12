"""SQLite persistence, password hashing, and server-side sessions."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import uuid
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from pathlib import Path

from climate import DEFAULT_FACTOR_SET


DEFAULT_STATE = {
    "profile": {
        "name": "Green Horizon",
        "target_year": 2030,
        "reduction_target": 45,
        "factor_set": DEFAULT_FACTOR_SET,
    },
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


class Database:
    def __init__(self, path: str | None = None):
        self.path = Path(path or os.getenv("TRACKER_DB_FILE", "data/terra.db"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._migrate()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _migrate(self) -> None:
        with self.connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    email TEXT NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS sessions (
                    token_hash TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                    expires_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS tracker_state (
                    user_id TEXT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
                    state_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )

    @staticmethod
    def hash_password(password: str) -> str:
        salt = secrets.token_bytes(16)
        iterations = 310_000
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, iterations)
        return "pbkdf2_sha256${}${}${}".format(
            iterations,
            base64.urlsafe_b64encode(salt).decode(),
            base64.urlsafe_b64encode(digest).decode(),
        )

    @staticmethod
    def verify_password(password: str, encoded: str) -> bool:
        try:
            algorithm, iterations, salt, expected = encoded.split("$", 3)
            if algorithm != "pbkdf2_sha256":
                return False
            digest = hashlib.pbkdf2_hmac(
                "sha256",
                password.encode(),
                base64.urlsafe_b64decode(salt),
                int(iterations),
            )
            return hmac.compare_digest(base64.urlsafe_b64encode(digest).decode(), expected)
        except (ValueError, TypeError):
            return False

    def create_user(self, email: str, name: str, password: str) -> dict:
        user_id = uuid.uuid4().hex
        state = deepcopy(DEFAULT_STATE)
        state["profile"]["name"] = name.strip()
        now = datetime.now(UTC).isoformat()
        try:
            with self.connect() as connection:
                connection.execute(
                    "INSERT INTO users(id, email, name, password_hash, created_at) VALUES(?,?,?,?,?)",
                    (user_id, email.lower().strip(), name.strip(), self.hash_password(password), now),
                )
                connection.execute(
                    "INSERT INTO tracker_state(user_id, state_json, updated_at) VALUES(?,?,?)",
                    (user_id, json.dumps(state), now),
                )
        except sqlite3.IntegrityError as exc:
            raise ValueError("An account with that email already exists") from exc
        return {"id": user_id, "email": email.lower().strip(), "name": name.strip()}

    def authenticate(self, email: str, password: str) -> dict | None:
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM users WHERE email = ?", (email.lower().strip(),)).fetchone()
        if row is None or not self.verify_password(password, row["password_hash"]):
            return None
        return {"id": row["id"], "email": row["email"], "name": row["name"]}

    def create_session(self, user_id: str, days: int = 14) -> str:
        token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        expires_at = (datetime.now(UTC) + timedelta(days=days)).isoformat()
        with self.connect() as connection:
            connection.execute("DELETE FROM sessions WHERE expires_at < ?", (datetime.now(UTC).isoformat(),))
            connection.execute(
                "INSERT INTO sessions(token_hash, user_id, expires_at) VALUES(?,?,?)",
                (token_hash, user_id, expires_at),
            )
        return token

    def user_for_session(self, token: str | None) -> dict | None:
        if not token:
            return None
        token_hash = hashlib.sha256(token.encode()).hexdigest()
        with self.connect() as connection:
            row = connection.execute(
                """SELECT users.id, users.email, users.name, sessions.expires_at
                   FROM sessions JOIN users ON users.id = sessions.user_id
                   WHERE sessions.token_hash = ?""",
                (token_hash,),
            ).fetchone()
        if row is None or datetime.fromisoformat(row["expires_at"]) <= datetime.now(UTC):
            return None
        return {"id": row["id"], "email": row["email"], "name": row["name"]}

    def delete_session(self, token: str | None) -> None:
        if not token:
            return
        with self.connect() as connection:
            connection.execute("DELETE FROM sessions WHERE token_hash = ?", (hashlib.sha256(token.encode()).hexdigest(),))

    def read_state(self, user_id: str) -> dict:
        with self.connect() as connection:
            row = connection.execute("SELECT state_json FROM tracker_state WHERE user_id = ?", (user_id,)).fetchone()
        if row is None:
            raise KeyError("Tracker state not found")
        return json.loads(row["state_json"])

    def write_state(self, user_id: str, state: dict) -> dict:
        with self.connect() as connection:
            connection.execute(
                "UPDATE tracker_state SET state_json = ?, updated_at = ? WHERE user_id = ?",
                (json.dumps(state), datetime.now(UTC).isoformat(), user_id),
            )
        return deepcopy(state)

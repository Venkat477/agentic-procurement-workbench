from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from procurement_poc.storage.sqlite_utils import sqlite_connection


class AgentProfileStore:
    """Persist editable planner-facing agent profile text beside workflow state."""

    def __init__(self, database_path: str | Path) -> None:
        self.path = Path(database_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite_connection(self.path, timeout=30) as connection:
            connection.execute("PRAGMA busy_timeout = 30000")
            connection.execute(
                """CREATE TABLE IF NOT EXISTS agent_profiles (
                    agent_id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )"""
            )

    def get(self, agent_id: str) -> dict[str, Any] | None:
        with sqlite_connection(self.path, timeout=30) as connection:
            connection.execute("PRAGMA busy_timeout = 30000")
            row = connection.execute("SELECT payload FROM agent_profiles WHERE agent_id = ?", (agent_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def save(self, agent_id: str, description: str, planner_guidance: str) -> dict[str, Any]:
        description = str(description).strip()
        planner_guidance = str(planner_guidance).strip()
        if not agent_id or len(agent_id) > 160:
            raise ValueError("A valid agent ID is required")
        if not description or len(description) > 2000:
            raise ValueError("Agent role and responsibilities must be between 1 and 2000 characters")
        if len(planner_guidance) > 8000:
            raise ValueError("Planner guidance must be 8000 characters or fewer")
        profile = {"description": description, "planner_guidance": planner_guidance}
        with sqlite_connection(self.path, timeout=30) as connection:
            connection.execute("PRAGMA busy_timeout = 30000")
            connection.execute(
                """INSERT INTO agent_profiles(agent_id, payload, updated_at) VALUES (?, ?, CURRENT_TIMESTAMP)
                   ON CONFLICT(agent_id) DO UPDATE SET payload=excluded.payload, updated_at=CURRENT_TIMESTAMP""",
                (agent_id, json.dumps(profile, ensure_ascii=False, sort_keys=True)),
            )
        return profile

    def reset(self, agent_id: str) -> None:
        with sqlite_connection(self.path, timeout=30) as connection:
            connection.execute("PRAGMA busy_timeout = 30000")
            connection.execute("DELETE FROM agent_profiles WHERE agent_id = ?", (agent_id,))

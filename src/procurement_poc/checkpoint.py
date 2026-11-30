from __future__ import annotations

from pathlib import Path


class SQLiteCheckpointer:
    """Path configuration for LangGraph's local SQLite checkpointer."""

    def __init__(self, path: str = ".data/checkpoints.sqlite3") -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)


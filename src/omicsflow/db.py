from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .models import RunRecord


DEFAULT_DB_PATH = Path(".omicsflow/omicsflow.sqlite")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class RunStore:
    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _init_schema(self) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    run_id TEXT PRIMARY KEY,
                    project_name TEXT NOT NULL,
                    analysis TEXT NOT NULL,
                    status TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    ended_at TEXT NOT NULL DEFAULT '',
                    log_path TEXT NOT NULL DEFAULT '',
                    artifact_path TEXT NOT NULL DEFAULT '',
                    report_path TEXT NOT NULL DEFAULT '',
                    commands_json TEXT NOT NULL
                )
                """
            )

    def create_run(
        self,
        *,
        run_id: str,
        project_name: str,
        analysis: str,
        status: str,
        log_path: str,
        artifact_path: str,
        commands: list[list[str]],
    ) -> None:
        with self.connect() as connection:
            connection.execute(
                """
                INSERT INTO runs (
                    run_id, project_name, analysis, status, started_at,
                    log_path, artifact_path, commands_json
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    project_name,
                    analysis,
                    status,
                    utc_now(),
                    log_path,
                    artifact_path,
                    json.dumps(commands, ensure_ascii=False),
                ),
            )

    def update_run(self, run_id: str, **fields: str) -> None:
        if not fields:
            return
        allowed = {"status", "ended_at", "log_path", "artifact_path", "report_path", "commands_json"}
        invalid = sorted(set(fields) - allowed)
        if invalid:
            raise ValueError(f"不可更新字段: {', '.join(invalid)}")

        assignments = ", ".join(f"{key} = ?" for key in fields)
        values = list(fields.values()) + [run_id]
        with self.connect() as connection:
            connection.execute(f"UPDATE runs SET {assignments} WHERE run_id = ?", values)

    def get_run(self, run_id: str) -> RunRecord | None:
        with self.connect() as connection:
            row = connection.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
        return RunRecord(**dict(row)) if row else None

    def list_runs(self) -> list[RunRecord]:
        with self.connect() as connection:
            rows = connection.execute("SELECT * FROM runs ORDER BY started_at DESC").fetchall()
        return [RunRecord(**dict(row)) for row in rows]


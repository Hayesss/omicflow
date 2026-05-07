from __future__ import annotations

import subprocess
import uuid
from pathlib import Path

from .db import RunStore, utc_now
from .models import PlannedCommand, ProjectConfig
from .recipes import normalize_analysis, plan_commands


class RunError(RuntimeError):
    """A planned or executed workflow run failed."""


def _write_commands_log(path: Path, planned: list[PlannedCommand]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [" ".join(item.command) for item in planned]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def create_run(
    project: ProjectConfig,
    analysis: str,
    *,
    store: RunStore | None = None,
    execute: bool = False,
) -> str:
    store = store or RunStore()
    normalized = normalize_analysis(analysis)
    planned = plan_commands(project, normalized)
    run_id = f"{normalized}-{uuid.uuid4().hex[:8]}"
    artifact_path = f"{project.output_dir}/{normalized}"
    log_path = store.db_path.parent / "runs" / run_id / "commands.log"
    _write_commands_log(log_path, planned)

    store.create_run(
        run_id=run_id,
        project_name=project.name,
        analysis=normalized,
        status="running" if execute else "planned",
        log_path=log_path.as_posix(),
        artifact_path=artifact_path,
        commands=[item.command for item in planned],
    )

    if not execute:
        return run_id

    for item in planned:
        with log_path.open("a", encoding="utf-8") as handle:
            handle.write(f"\n$ {' '.join(item.command)}\n")
            completed = subprocess.run(
                item.command,
                check=False,
                text=True,
                stdout=handle,
                stderr=subprocess.STDOUT,
            )
        if completed.returncode != 0:
            store.update_run(run_id, status="failed", ended_at=utc_now())
            raise RunError(f"Pixi 命令失败: {' '.join(item.command)}")

    store.update_run(run_id, status="completed", ended_at=utc_now())
    return run_id


def resume_run(run_id: str, *, store: RunStore | None = None) -> None:
    store = store or RunStore()
    record = store.get_run(run_id)
    if record is None:
        raise RunError(f"运行不存在: {run_id}")
    store.update_run(run_id, status="resumed", ended_at=utc_now())

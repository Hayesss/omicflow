from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Sample:
    sample_id: str
    assay: str
    library_strategy: str
    fastq_1: str
    fastq_2: str = ""
    condition: str = ""
    batch: str = ""
    control_id: str = ""
    extra: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class IndexConfig:
    build: bool = False
    outdir: str = ""
    genome: str = ""
    gtf: str = ""
    extra: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ProjectConfig:
    path: Path
    name: str
    species: str
    references: dict[str, str]
    output_dir: str
    profile: str
    analyses: list[str]
    report_language: str
    samples_path: Path
    samples: list[Sample]
    index: IndexConfig = field(default_factory=IndexConfig)


@dataclass(frozen=True)
class PlannedCommand:
    sample_id: str
    analysis: str
    manifest_path: str
    command: list[str]
    outdir: str
    command_type: str = "run_pipeline"


@dataclass(frozen=True)
class RunRecord:
    run_id: str
    project_name: str
    analysis: str
    status: str
    started_at: str
    ended_at: str
    log_path: str
    artifact_path: str
    report_path: str
    commands_json: str

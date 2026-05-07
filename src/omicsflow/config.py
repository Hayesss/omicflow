from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from .models import IndexConfig, ProjectConfig, Sample
from .recipes import normalize_analysis


REQUIRED_SAMPLE_COLUMNS = ("sample_id", "assay", "library_strategy", "fastq_1")


class ConfigError(ValueError):
    """Project input does not match the omicsflow input contract."""


def _load_yaml(path: Path) -> dict[str, Any]:
    try:
        import yaml
    except ModuleNotFoundError as exc:
        raise ConfigError("缺少 PyYAML 依赖，无法读取 project.yaml") from exc

    with path.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)
    if not isinstance(data, dict):
        raise ConfigError("project.yaml 顶层必须是 mapping")
    return data


def _command_path(base: Path, value: str) -> str:
    if not value:
        return ""
    path = Path(value)
    if path.is_absolute():
        return path.as_posix()
    resolved = (base / path).resolve()
    try:
        return resolved.relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return resolved.as_posix()


def _resolve_for_read(base: Path, value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else base / path


def _bool_value(value: object) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "on"}
    return bool(value)


def load_index_config(base: Path, project: dict[str, Any]) -> IndexConfig:
    raw = project.get("index", {})
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ConfigError("project.index 必须是 mapping")
    extra_keys = {"build", "outdir", "genome", "gtf"}
    return IndexConfig(
        build=_bool_value(raw.get("build", False)),
        outdir=_command_path(base, str(raw.get("outdir", ""))),
        genome=_command_path(base, str(raw.get("genome", project.get("references", {}).get("genome", "")))),
        gtf=_command_path(base, str(raw.get("gtf", project.get("references", {}).get("gtf", "")))),
        extra={str(key): _command_path(base, str(value)) for key, value in raw.items() if key not in extra_keys},
    )


def load_samples(path: Path, base: Path) -> list[Sample]:
    if not path.exists():
        raise ConfigError(f"samples.tsv 不存在: {path}")

    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if not reader.fieldnames:
            raise ConfigError("samples.tsv 为空")

        missing = [column for column in REQUIRED_SAMPLE_COLUMNS if column not in reader.fieldnames]
        if missing:
            raise ConfigError(f"samples.tsv 缺少必需字段: {', '.join(missing)}")

        samples: list[Sample] = []
        sample_ids: set[str] = set()
        known = {
            "sample_id",
            "assay",
            "library_strategy",
            "fastq_1",
            "fastq_2",
            "condition",
            "batch",
            "control_id",
        }
        for row_number, row in enumerate(reader, start=2):
            sample_id = (row.get("sample_id") or "").strip()
            if not sample_id:
                raise ConfigError(f"samples.tsv 第 {row_number} 行 sample_id 为空")
            if sample_id in sample_ids:
                raise ConfigError(f"samples.tsv 第 {row_number} 行 sample_id 重复: {sample_id}")
            sample_ids.add(sample_id)
            samples.append(
                Sample(
                    sample_id=sample_id,
                    assay=(row.get("assay") or "").strip(),
                    library_strategy=(row.get("library_strategy") or "").strip(),
                    fastq_1=_command_path(base, (row.get("fastq_1") or "").strip()),
                    fastq_2=_command_path(base, (row.get("fastq_2") or "").strip()),
                    condition=(row.get("condition") or "").strip(),
                    batch=(row.get("batch") or "").strip(),
                    control_id=(row.get("control_id") or "").strip(),
                    extra={key: value for key, value in row.items() if key not in known and value},
                )
            )

    if not samples:
        raise ConfigError("samples.tsv 没有样本记录")
    return samples


def load_project(project_yaml: str | Path) -> ProjectConfig:
    path = Path(project_yaml).resolve()
    if not path.exists():
        raise ConfigError(f"project.yaml 不存在: {path}")

    base = path.parent
    data = _load_yaml(path)
    project = data.get("project", data)
    if not isinstance(project, dict):
        raise ConfigError("project 字段必须是 mapping")

    name = str(project.get("name", "")).strip()
    if not name:
        raise ConfigError("project.name 是必填项")

    analyses_raw = project.get("analyses")
    if isinstance(analyses_raw, str):
        analyses = [normalize_analysis(analyses_raw)]
    elif isinstance(analyses_raw, list) and analyses_raw:
        analyses = [normalize_analysis(str(item)) for item in analyses_raw]
    else:
        raise ConfigError("project.analyses 必须至少包含一个分析类型")

    references = project.get("references", {})
    if not isinstance(references, dict):
        raise ConfigError("project.references 必须是 mapping")

    samples_value = str(project.get("samples", "samples.tsv"))
    samples_path = _resolve_for_read(base, samples_value).resolve()

    return ProjectConfig(
        path=path,
        name=name,
        species=str(project.get("species", "")).strip(),
        references={str(key): _command_path(base, str(value)) for key, value in references.items()},
        output_dir=_command_path(base, str(project.get("output_dir", "results"))),
        profile=str(project.get("profile", "local")),
        analyses=analyses,
        report_language=str(project.get("report_language", "zh-CN")),
        samples_path=samples_path,
        samples=load_samples(samples_path, base),
        index=load_index_config(base, project),
    )

from __future__ import annotations

from pathlib import Path

from .models import PlannedCommand, ProjectConfig, Sample
from .registry import ANALYSIS_ALIASES, RECIPE_REGISTRY, RecipeSpec


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class RecipeError(ValueError):
    """A Pixi recipe cannot be selected or found."""


def normalize_analysis(value: str) -> str:
    key = value.strip().lower().replace("_", "-").replace(" ", "-")
    return ANALYSIS_ALIASES.get(key, key.replace("-", ""))


def get_recipe_spec(analysis: str) -> RecipeSpec:
    return RECIPE_REGISTRY[ensure_recipe_exists(analysis)]


def manifest_command_path(analysis: str) -> str:
    normalized = normalize_analysis(analysis)
    return f"recipes/{normalized}/pixi.toml"


def manifest_disk_path(analysis: str) -> Path:
    return PROJECT_ROOT / manifest_command_path(analysis)


def ensure_recipe_exists(analysis: str) -> str:
    normalized = normalize_analysis(analysis)
    if normalized not in RECIPE_REGISTRY:
        raise RecipeError(f"未注册的分析类型: {analysis}")
    path = manifest_disk_path(normalized)
    if not path.exists():
        raise RecipeError(f"缺少 Pixi recipe: {manifest_command_path(normalized)}")
    return normalized


def recipe_for_sample(sample: Sample) -> str:
    for value in (sample.library_strategy, sample.assay):
        normalized = normalize_analysis(value)
        if normalized in RECIPE_REGISTRY:
            return normalized
    raise RecipeError(f"样本 {sample.sample_id} 无法匹配 recipe: {sample.assay}/{sample.library_strategy}")


def reference_index(project: ProjectConfig, analysis: str) -> str:
    if project.index.build:
        base = project.index.outdir or f"{project.output_dir}/indexes/{analysis}"
        if analysis in {"atacseq", "chipseq", "cutandrun", "okseq", "smrnaseq"}:
            return f"{base}/genome"
        if analysis == "scrnaseq":
            return f"{base}/transcriptome.idx"
        return base
    spec = get_recipe_spec(analysis)
    for key in spec.reference_keys:
        if key in project.references:
            return project.references[key]
    raise RecipeError(f"project.references 缺少 {analysis} 可用索引")


def index_build_inputs(project: ProjectConfig, analysis: str) -> tuple[str, str, str]:
    if not project.index.build:
        raise RecipeError("project.index.build 未启用")
    genome = project.index.genome or project.references.get("genome", "")
    gtf = project.index.gtf or project.references.get("gtf", "")
    outdir = project.index.outdir or f"{project.output_dir}/indexes/{analysis}"
    if not genome:
        raise RecipeError(f"{analysis} 自动建 index 需要 project.index.genome 或 references.genome")
    if analysis in {"rnaseq", "scrnaseq"} and not gtf:
        raise RecipeError(f"{analysis} 自动建 index 需要 project.index.gtf 或 references.gtf")
    return genome, gtf, outdir


def plan_index_commands(project: ProjectConfig, analysis: str | None = None) -> list[PlannedCommand]:
    if not project.index.build:
        return []
    requested = ensure_recipe_exists(analysis) if analysis else None
    analyses = [requested] if requested else [ensure_recipe_exists(item) for item in project.analyses]
    planned: list[PlannedCommand] = []
    for selected in dict.fromkeys(analyses):
        genome, gtf, outdir = index_build_inputs(project, selected)
        manifest = manifest_command_path(selected)
        command = [
            "pixi",
            "run",
            "--manifest-path",
            manifest,
            "build_index",
            genome,
            gtf,
            outdir,
        ]
        planned.append(PlannedCommand("__index__", selected, manifest, command, outdir, "build_index"))
    return planned


def plan_commands(project: ProjectConfig, analysis: str | None = None) -> list[PlannedCommand]:
    requested = ensure_recipe_exists(analysis) if analysis else None
    planned: list[PlannedCommand] = []

    planned.extend(plan_index_commands(project, requested))

    for sample in project.samples:
        selected = ensure_recipe_exists(recipe_for_sample(sample))
        if requested and selected != requested:
            continue
        if selected not in project.analyses:
            continue

        outdir = f"{project.output_dir}/{selected}/{sample.sample_id}"
        manifest = manifest_command_path(selected)
        command = [
            "pixi",
            "run",
            "--manifest-path",
            manifest,
            "run_pipeline",
            sample.sample_id,
            sample.fastq_1,
            sample.fastq_2,
            reference_index(project, selected),
            outdir,
        ]
        planned.append(PlannedCommand(sample.sample_id, selected, manifest, command, outdir))

    if requested and not planned:
        raise RecipeError(f"没有样本匹配分析类型: {requested}")
    if not planned:
        raise RecipeError("没有可运行样本；请检查 analyses 与 samples.tsv")
    return planned

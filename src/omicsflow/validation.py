from __future__ import annotations

from dataclasses import dataclass

from .models import ProjectConfig
from .recipes import RecipeError, ensure_recipe_exists, recipe_for_sample, reference_index
from .recipes import index_build_inputs


@dataclass(frozen=True)
class ValidationResult:
    errors: tuple[str, ...]
    warnings: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return not self.errors


def validate_project_contract(project: ProjectConfig) -> ValidationResult:
    errors: list[str] = []
    warnings: list[str] = []

    seen: set[str] = set()
    for sample in project.samples:
        if sample.sample_id in seen:
            errors.append(f"样本 ID 重复: {sample.sample_id}")
        seen.add(sample.sample_id)
        if not sample.fastq_1:
            errors.append(f"样本 {sample.sample_id} 缺少 fastq_1")
        if not sample.fastq_2:
            warnings.append(f"样本 {sample.sample_id} 缺少 fastq_2，将按单端输入处理")

        try:
            selected = recipe_for_sample(sample)
        except RecipeError as exc:
            errors.append(str(exc))
            continue
        if selected not in project.analyses:
            warnings.append(f"样本 {sample.sample_id} 匹配 {selected}，但 project.analyses 未启用该分析")

    for analysis in project.analyses:
        try:
            normalized = ensure_recipe_exists(analysis)
            if project.index.build:
                index_build_inputs(project, normalized)
            else:
                reference_index(project, normalized)
        except RecipeError as exc:
            errors.append(str(exc))

    return ValidationResult(tuple(errors), tuple(warnings))


def require_valid_project(project: ProjectConfig) -> None:
    result = validate_project_contract(project)
    if not result.ok:
        raise RecipeError("; ".join(result.errors))

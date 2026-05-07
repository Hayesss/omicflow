from __future__ import annotations

import html
import json
from pathlib import Path

from .db import RunStore
from .interpretation import analysis_interpretation, llm_input_contract
from .models import RunRecord
from .parsers import (
    parse_counts_table,
    parse_flagstat,
    parse_matrix_summary,
    parse_multiqc_data_json,
    parse_multiqc_general_stats,
    parse_peak_file,
)


def _read_tail(path: Path, limit: int = 4000) -> str:
    if not path.exists():
        return ""
    text = path.read_text(encoding="utf-8", errors="replace")
    return text[-limit:]


def collect_metrics(artifact_path: str) -> dict[str, object]:
    root = Path(artifact_path)
    metrics: dict[str, object] = {
        "multiqc_found": False,
        "flagstat_files": [],
        "count_tables": [],
        "peak_files": [],
        "matrix_files": [],
        "multiqc_general_stats": {},
        "multiqc_data": {},
        "flagstat": [],
        "counts": [],
        "peaks": [],
        "matrix_summaries": [],
        "summary": {},
    }
    if not root.exists():
        return metrics

    multiqc_stats = list(root.rglob("multiqc_general_stats.txt"))
    multiqc_json = list(root.rglob("multiqc_data.json"))
    flagstat_files = list(root.rglob("*.flagstat.txt"))
    count_tables = list(root.rglob("*counts*.txt"))
    peak_files = list(root.rglob("*.narrowPeak")) + list(root.rglob("*peaks*.xls"))
    matrix_files = list(root.rglob("*.h5ad")) + list(root.rglob("matrix.mtx"))
    matrix_summary_files = list(root.rglob("*matrix_summary.json"))

    metrics["multiqc_found"] = bool(multiqc_stats or multiqc_json)
    metrics["flagstat_files"] = [path.as_posix() for path in flagstat_files]
    metrics["count_tables"] = [path.as_posix() for path in count_tables]
    metrics["peak_files"] = [path.as_posix() for path in peak_files]
    metrics["matrix_files"] = [path.as_posix() for path in matrix_files]
    metrics["multiqc_general_stats"] = {
        path.as_posix(): parse_multiqc_general_stats(path) for path in multiqc_stats
    }
    metrics["multiqc_data"] = {path.as_posix(): parse_multiqc_data_json(path) for path in multiqc_json}
    metrics["flagstat"] = [parse_flagstat(path) for path in flagstat_files]
    metrics["counts"] = [parse_counts_table(path) for path in count_tables]
    metrics["peaks"] = [parse_peak_file(path) for path in peak_files]
    metrics["matrix_summaries"] = [parse_matrix_summary(path) for path in matrix_summary_files]

    metrics["summary"] = {
        "flagstat_files": len(flagstat_files),
        "count_tables": len(count_tables),
        "peak_files": len(peak_files),
        "matrix_files": len(matrix_files),
        "total_assigned_reads": sum(int(item.get("assigned_reads", 0)) for item in metrics["counts"]),
        "total_peaks": sum(int(item.get("peaks", 0)) for item in metrics["peaks"]),
    }
    return metrics


def build_report_context(record: RunRecord) -> dict[str, object]:
    metrics = collect_metrics(record.artifact_path)
    context: dict[str, object] = {
        "run": {
            "run_id": record.run_id,
            "project_name": record.project_name,
            "analysis": record.analysis,
            "status": record.status,
            "started_at": record.started_at,
            "ended_at": record.ended_at,
            "artifact_path": record.artifact_path,
            "log_path": record.log_path,
            "report_path": record.report_path,
        },
        "commands": json.loads(record.commands_json),
        "metrics": metrics,
        "interpretation": analysis_interpretation(record.analysis, metrics),
        "log_tail": _read_tail(Path(record.log_path)),
    }
    context["llm_input_contract"] = llm_input_contract(context)
    return context


def render_markdown(context: dict[str, object]) -> str:
    run = context["run"]
    metrics = context["metrics"]
    commands = context["commands"]
    interpretation = context.get("interpretation", {})
    assert isinstance(run, dict)
    assert isinstance(metrics, dict)
    assert isinstance(commands, list)
    assert isinstance(interpretation, dict)

    command_lines = "\n".join(f"- `{' '.join(command)}`" for command in commands)
    summary = metrics.get("summary", {})
    assert isinstance(summary, dict)
    flagstat_lines = "\n".join(
        f"- `{item.get('path')}`: mapped {item.get('mapped_percent', 'NA')}%, total {item.get('total_reads', 'NA')}"
        for item in metrics.get("flagstat", [])
        if isinstance(item, dict)
    )
    counts_lines = "\n".join(
        f"- `{item.get('path')}`: genes {item.get('genes', 0)}, assigned reads {item.get('assigned_reads', 0)}"
        for item in metrics.get("counts", [])
        if isinstance(item, dict)
    )
    peak_lines = "\n".join(
        f"- `{item.get('path')}`: peaks {item.get('peaks', 0)}"
        for item in metrics.get("peaks", [])
        if isinstance(item, dict)
    )
    interpretation_lines = "\n".join(f"- {item}" for item in interpretation.get("interpretation", []))
    next_step_lines = "\n".join(f"- {item}" for item in interpretation.get("next_steps", []))
    risk_lines = "\n".join(f"- {item}" for item in interpretation.get("risks", []))
    return f"""# omicsflow 结果解读报告

## 运行事实

- 项目: {run["project_name"]}
- 分析: {run["analysis"]}
- Run ID: {run["run_id"]}
- 状态: {run["status"]}
- 开始时间: {run["started_at"]}
- 结束时间: {run["ended_at"] or "未记录"}
- 产物目录: `{run["artifact_path"]}`
- 日志路径: `{run["log_path"]}`

## 质量指标

- MultiQC: {"已发现" if metrics["multiqc_found"] else "未发现"}
- flagstat 文件数: {len(metrics["flagstat_files"])}
- counts 表数量: {len(metrics["count_tables"])}
- peak 文件数: {len(metrics["peak_files"])}
- matrix 文件数: {len(metrics["matrix_files"])}
- assigned reads 合计: {summary.get("total_assigned_reads", 0)}
- peak 合计: {summary.get("total_peaks", 0)}

## 指标明细

### 比对统计

{flagstat_lines or "- 暂无 flagstat 指标"}

### 计数矩阵

{counts_lines or "- 暂无 counts 指标"}

### Peak 统计

{peak_lines or "- 暂无 peak 指标"}

## Pixi 命令

{command_lines or "- 暂无命令"}

## 解释建议

当前报告由规则层生成，只读取 MultiQC、flagstat、counts、peak stats 和 matrix summary 等汇总产物。若流程尚未执行，报告会保留运行计划、命令和台账事实，等待后续产物补齐。

{interpretation_lines or "- 暂无分析类型解释模板"}

## 后续分析入口

{next_step_lines or "- 暂无后续分析建议"}

## 待确认风险

{risk_lines or "- 暂无风险提示"}

## LLM 输入边界

- 可选 LLM 只能读取 `report_context.json` 中的 `llm_input_contract.allowed_inputs`。
- 禁止读取 FASTQ、BAM、CRAM、原始图像和大体积原始矩阵。
"""


def render_html(markdown: str) -> str:
    body_parts: list[str] = []
    in_list = False
    for raw_line in markdown.splitlines():
        line = raw_line.rstrip()
        if not line:
            if in_list:
                body_parts.append("</ul>")
                in_list = False
            continue
        if line.startswith("# "):
            if in_list:
                body_parts.append("</ul>")
                in_list = False
            body_parts.append(f"<h1>{html.escape(line[2:])}</h1>")
        elif line.startswith("## "):
            if in_list:
                body_parts.append("</ul>")
                in_list = False
            body_parts.append(f"<h2>{html.escape(line[3:])}</h2>")
        elif line.startswith("- "):
            if not in_list:
                body_parts.append("<ul>")
                in_list = True
            body_parts.append(f"<li>{html.escape(line[2:])}</li>")
        else:
            if in_list:
                body_parts.append("</ul>")
                in_list = False
            body_parts.append(f"<p>{html.escape(line)}</p>")
    if in_list:
        body_parts.append("</ul>")

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>omicsflow report</title>
  <style>
    body {{ max-width: 960px; margin: 40px auto; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; color: #1f2937; line-height: 1.7; }}
    h1, h2 {{ color: #0f172a; }}
    li {{ margin: 0.2rem 0; }}
  </style>
</head>
<body>
{chr(10).join(body_parts)}
</body>
</html>
"""


def generate_report(run_id: str, *, store: RunStore | None = None) -> Path:
    store = store or RunStore()
    record = store.get_run(run_id)
    if record is None:
        raise KeyError(f"运行不存在: {run_id}")

    report_dir = Path(record.artifact_path) / "reports" / run_id
    report_dir.mkdir(parents=True, exist_ok=True)
    context = build_report_context(record)

    context_path = report_dir / "report_context.json"
    markdown_path = report_dir / "report.md"
    html_path = report_dir / "report.html"

    context_path.write_text(json.dumps(context, ensure_ascii=False, indent=2), encoding="utf-8")
    markdown = render_markdown(context)
    markdown_path.write_text(markdown, encoding="utf-8")
    html_path.write_text(render_html(markdown), encoding="utf-8")
    store.update_run(run_id, report_path=html_path.as_posix())
    return html_path

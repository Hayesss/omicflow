from __future__ import annotations

from typing import Any


def analysis_interpretation(analysis: str, metrics: dict[str, Any]) -> dict[str, list[str]]:
    summary = metrics.get("summary", {})
    if not isinstance(summary, dict):
        summary = {}

    common_risks = [
        "确认参考基因组、注释版本和样本物种一致。",
        "确认 condition、batch、control_id 与实验设计一致。",
        "MultiQC 或 flagstat 缺失时，不应直接做生物学结论。",
    ]

    if analysis == "rnaseq":
        return {
            "interpretation": [
                "优先检查 fastp/FastQC 与比对率，确认样本质量和参考索引匹配。",
                f"当前规则层统计到 assigned reads 合计 {summary.get('total_assigned_reads', 0)}。",
                "后续 DEG/GSEA 解读应基于标准化表达矩阵、差异分析结果和富集结果，而不是原始 FASTQ/BAM。",
            ],
            "next_steps": ["补充 featureCounts/StringTie 汇总", "生成 DEG 表", "生成 GSEA/通路富集摘要"],
            "risks": common_risks,
        }
    if analysis in {"atacseq", "chipseq", "eclipseq", "ripseq", "dripcseq"}:
        return {
            "interpretation": [
                "优先检查比对率、重复率、片段分布和 peak 数量。",
                f"当前规则层统计到 peak 合计 {summary.get('total_peaks', 0)}。",
                "peak 解释应结合对照样本、blacklist 过滤、FRiP 或等价质量指标。",
            ],
            "next_steps": ["补充 peak annotation", "补充 motif 或 differential binding 分析", "汇总样本间 peak overlap"],
            "risks": common_risks + ["没有 control 或 input 时，富集解释需要降低置信度。"],
        }
    if analysis == "scrnaseq":
        return {
            "interpretation": [
                "优先检查细胞数、基因数、UMI 数和线粒体比例等 QC 指标。",
                "聚类和注释解释应基于过滤后的 h5ad/matrix summary。",
                "LLM 解读只应读取 QC summary、聚类 marker 和精选表格。",
            ],
            "next_steps": ["补充细胞过滤阈值", "生成聚类和 marker 摘要", "生成细胞类型注释审阅表"],
            "risks": common_risks + ["批次效应和 doublet 会显著影响聚类解释。"],
        }
    if analysis == "proteomics":
        return {
            "interpretation": [
                "当前 proteomics recipe 是 LFQ/DDA 工具链框架，负责 search、FDR、protein inference、quantification 和统计报告入口。",
                "正式解读应读取 peptide/protein 定量表、缺失率、归一化结果和差异蛋白表。",
            ],
            "next_steps": ["接入 OpenMS/DIA-NN 量化产物解析", "补充蛋白定量 QC", "补充通路富集入口"],
            "risks": common_risks + ["蛋白组结论需要确认搜索数据库、FDR 阈值和定量策略。"],
        }
    return {
        "interpretation": [
            f"{analysis} 当前是已注册分析框架，已固定 manifest、参数、阶段摘要和报告 contract。",
            "生产执行前需要根据实验平台补齐或确认核心工具链参数。",
        ],
        "next_steps": ["补齐 Pixi-native 工具链", "补齐汇总指标 parser", "补齐领域报告模板"],
        "risks": common_risks + ["框架级结果需要结合真实工具产物和 QC 指标审阅。"],
    }


def llm_input_contract(context: dict[str, Any]) -> dict[str, Any]:
    run = context.get("run", {})
    metrics = context.get("metrics", {})
    interpretation = context.get("interpretation", {})
    return {
        "allowed_inputs": {
            "run": run,
            "metrics_summary": metrics.get("summary", {}) if isinstance(metrics, dict) else {},
            "multiqc_general_stats": metrics.get("multiqc_general_stats", {}) if isinstance(metrics, dict) else {},
            "flagstat": metrics.get("flagstat", []) if isinstance(metrics, dict) else [],
            "counts": metrics.get("counts", []) if isinstance(metrics, dict) else [],
            "peaks": metrics.get("peaks", []) if isinstance(metrics, dict) else [],
            "matrix_summaries": metrics.get("matrix_summaries", []) if isinstance(metrics, dict) else [],
            "interpretation": interpretation,
        },
        "forbidden_inputs": ["FASTQ", "BAM", "CRAM", "raw images", "large raw matrices"],
    }

# omicsflow implementation status

本文对应 `plan.md` 的首版验收状态。

## 已完成

- 标准输入：`project.yaml + samples.tsv`
- 输入合同校验：必需字段、重复样本、recipe 匹配、analysis 启用、reference key
- 自动创建 index：`project.index.build` 触发 recipe 内 `build_index` task，CLI 只编排 Pixi 命令
- CLI：`validate`, `plan`, `run`, `resume`, `report`, `web`
- Pixi recipe contract：统一参数、必需 task、明确依赖链
- 首批 recipe：RNA-seq、ATAC-seq、ChIP-seq、CUT&Tag/CUT&RUN、single-cell RNA-seq、proteomics
- 后续分析框架 recipe：spatial、Hi-C、eCLIP-seq、RIP-seq、DRIPc-seq、OK-seq、polysome profiling、Ribo-seq、small RNA-seq、DIA proteomics、differential abundance、CUT&Tag/CUT&RUN
- SQLite 运行台账：项目、分析、状态、开始/结束时间、日志、产物、报告、命令
- Web 首版：运行列表、状态查看、日志 tail、产物索引、报告预览、recipe 页面、JSON API
- 报告产物：`report_context.json`, `report.md`, `report.html`
- 规则层解析：MultiQC、flagstat、counts、peak、matrix summary
- 可选 LLM 输入边界：只允许汇总指标和精选表格
- Smoke examples：RNA-seq、ATAC-seq、ChIP-seq，并补充 scRNA-seq/proteomics 示例
- 测试：recipe、CLI、SQLite、报告、registry

## 边界说明

- 本项目默认执行目标是 Pixi，不包含 Nextflow 后端。
- `run` 默认不执行生信命令，只创建台账和命令日志；`--execute` 才调用 Pixi。
- framework tier recipe 已固定 manifest、统一参数、阶段摘要和报告 contract；生产执行能力按具体实验平台继续补齐。
- 报告不会读取 FASTQ、BAM、CRAM 或大体积原始矩阵。

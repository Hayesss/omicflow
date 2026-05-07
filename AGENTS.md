# AGENTS.md

本文件定义 omicsflow 项目的全局代码约束。任何人或自动化代理在本仓库中修改代码、recipe、测试或文档时，都必须先遵守这里的规则。

## 1. 项目定位

- omicsflow 是 Pixi 驱动的多组学流程平台，参考 nf-core 的工程结构，但不以 Nextflow 作为默认执行层。
- 首版目标是稳定 recipe 协议、CLI 编排、运行台账、报告生成和轻量 Web 管理，而不是一次性实现所有组学的完整生产级分析。
- 任何新增能力都必须围绕 `project.yaml + samples.tsv -> Pixi recipe -> SQLite run ledger -> report` 这条主链路设计。

## 2. 工程行为原则

- 第一性原理：所有新增功能必须能明确服务 `输入 -> Pixi recipe -> 台账 -> 报告` 主链路；说不清服务对象的能力先不做。
- 奥卡姆剃刀：优先选择能稳定完成当前需求的最小实现，不提前建设通用 DAG 引擎、插件系统、多执行后端、Nextflow 兼容层或复杂 Web 平台。
- 简单优先：不要为单次使用代码增加抽象，不要添加未被需求触发的配置项、扩展点或“未来可能用到”的灵活性。
- 手术式修改：只改和当前目标直接相关的文件；不顺手重构相邻代码、不改无关格式、不删除既有死代码，除非用户明确要求。
- 渐进披露：默认输出短而清楚；详细信息进入日志、报告、`report_context.json` 或显式调试命令。
- 中文优先：用户可见的 CLI 普通输出、报告、README、plan 和错误解释优先中文；代码标识符、模块名、CLI 参数和配置 key 保持英文。
- 避免过度防御：不要为不可能或未定义场景写复杂分支、宽泛兜底和沉默降级；真实边界必须清晰校验，包括 YAML/TSV、路径解析、Pixi 命令、SQLite 和报告文件。
- 暴露不确定性：需求有多种解释或会影响公共接口时，先说明假设和权衡；无法安全推断时再提问。
- 目标驱动验证：每次改动都要能对应到验证方式，至少是单元测试、CLI smoke、recipe contract 或报告生成检查。
- 可读胜过聪明：如果实现明显比需求复杂，先重写为更直接的版本；代码应让下一位维护者不用猜意图。

## 3. 不可破坏的公共接口

- CLI 名称必须保持为 `omicsflow`。
- 必须保留以下命令：
  - `omicsflow validate project.yaml`
  - `omicsflow plan project.yaml`
  - `omicsflow run project.yaml --analysis <analysis>`
  - `omicsflow resume <run_id>`
  - `omicsflow report <run_id>`
  - `omicsflow web`
- `plan` 只能生成和展示命令，不能执行生信工具。
- `run` 默认只创建台账和命令日志；只有显式 `--execute` 才能运行 Pixi。
- CLI 生成的 Pixi 命令必须保持以下形态：

```bash
pixi run --manifest-path recipes/<analysis>/pixi.toml run_pipeline <sample> <read1> <read2> <index> <outdir>
```

## 4. 输入文件约束

- 标准输入只能是 `project.yaml + samples.tsv`，不能引入第二套默认输入格式。
- `project.yaml` 中的相对路径必须按 `project.yaml` 所在目录解析。
- `samples.tsv` 必需字段：
  - `sample_id`
  - `assay`
  - `library_strategy`
  - `fastq_1`
- `samples.tsv` 推荐字段：
  - `fastq_2`
  - `condition`
  - `batch`
  - `control_id`
- 新增样本字段时，应放入 `Sample.extra` 或显式扩展 dataclass，并补充测试。

## 5. Recipe 约束

- 每个分析类型必须拥有独立 Pixi manifest：`recipes/<analysis>/pixi.toml`。
- 每个 recipe 必须包含 `[dependencies]` 和 `[tasks]`。
- 每个 recipe 必须至少包含以下 task：
  - `quality_control`
  - `mapping`
  - `process_results`
  - `multiqc_report`
  - `run_pipeline`
- 每个必需 task 的 `args` 必须完全一致并保持顺序：

```toml
args = ["sample", "read1", "read2", "index", "outdir"]
```

- `run_pipeline` 只能作为总入口，通过 `depends-on` 触发完整流程。
- `quality_control -> mapping -> process_results -> multiqc_report -> run_pipeline` 的依赖链必须清晰可测。
- 每个 task 只能写入 `outdir` 下自己负责的子目录，例如 `qc`, `mapping`, `counts`, `peaks`, `matrix`, `multiqc`。
- 新增 recipe 时，必须同步更新 recipe 选择逻辑、样例输入和测试。
- 暂未完整生产化的流程应注册为 framework tier，必须具备 recipe manifest、统一参数、阶段摘要和报告 contract；禁止提交空 recipe。

## 6. 分析类型和别名

- 分析类型内部标准名使用：
  - `rnaseq`
  - `atacseq`
  - `chipseq`
  - `scrnaseq`
  - `proteomics`
- 用户输入可以通过别名归一化，但生成的台账和输出目录必须使用标准名。
- 新增别名时必须修改 `recipes.py` 并补测试，避免同一分析出现多个目录命名。

## 7. 运行台账约束

- SQLite 是首版唯一运行台账存储。
- 默认数据库路径为 `.omicsflow/omicsflow.sqlite`。
- 台账必须至少记录：
  - `run_id`
  - `project_name`
  - `analysis`
  - `status`
  - `started_at`
  - `ended_at`
  - `log_path`
  - `artifact_path`
  - `report_path`
  - `commands_json`
- 状态值应优先使用：`planned`, `running`, `completed`, `failed`, `resumed`。
- 命令日志必须保存实际计划或执行的 Pixi 命令。
- 不允许把原始 FASTQ/BAM/CRAM 内容写入 SQLite。

## 8. 报告约束

- 每次报告生成必须输出：
  - `report_context.json`
  - `report.md`
  - `report.html`
- 报告默认语言为中文。
- 报告引擎必须优先使用规则层解析结构化指标。
- 可选 LLM 只能读取汇总指标、精选表格和规则层摘要。
- LLM 不得读取原始 FASTQ、BAM、CRAM 或其它大体积原始数据。
- 报告中应区分运行事实、质量指标、解释建议和待确认风险。

## 9. Web 约束

- Web 首版只做轻量管理：运行列表、状态查看、日志 tail、产物索引、报告预览。
- 默认使用 Python 标准库实现。
- 未经明确需求，不引入大型 Web 框架、前端构建链或数据库服务。
- Web 页面不能触发隐式执行生信命令；执行必须通过 CLI 的显式 `--execute`。

## 10. Python 代码约束

- Python 版本目标为 `>=3.11`。
- 首版依赖保持克制，当前运行依赖只应包含必要库，例如 `PyYAML`。
- 优先使用标准库：`argparse`, `csv`, `sqlite3`, `pathlib`, `dataclasses`, `http.server`, `tomllib`。
- 配置错误使用 `ConfigError`，recipe 错误使用 `RecipeError`，运行错误使用 `RunError`。
- 路径统一用 `pathlib.Path`，不要用脆弱的字符串拼接。
- 文件读写必须显式指定 `encoding="utf-8"`。
- 新逻辑应保持函数小而清晰，避免过早抽象。
- 不使用宽泛 `except Exception` 掩盖失败；确需捕获时必须转成用户可理解、可定位的错误。
- 不为当前不存在的 profile、调度器、云平台或执行后端预留复杂分支。

## 11. 安全和数据约束

- 不默认联网下载数据、索引或模型。
- 不在报告、日志或台账中保存原始测序数据内容。
- 不默认删除用户产物、日志、数据库或结果目录。
- 不把用户本地绝对路径发送给外部服务。
- 执行外部命令必须通过明确的 Pixi 命令链路，并在日志中留下记录。

## 12. 测试约束

- 修改 CLI、输入模型、recipe 选择、SQLite、报告生成时必须补充或更新测试。
- 所有 recipe 必须通过契约测试：必需 dependencies、必需 tasks、统一 args。
- 新增 example 时，应能被 `omicsflow validate` 读取。
- 基础验证命令：

```bash
PYTHONPATH=src python -m unittest discover -s tests
PYTHONPATH=src python -m omicsflow.cli validate examples/rnaseq/project.yaml
PYTHONPATH=src python -m omicsflow.cli plan examples/rnaseq/project.yaml
```

## 13. 文档约束

- `README.md` 面向快速启动。
- `plan.md` 面向实施路线、模块职责和验收清单。
- `AGENTS.md` 面向代码协作者和自动化代理的硬约束。
- 新增用户可见行为时，至少更新 `README.md` 或 `plan.md` 中对应位置。
- 新增全局约束时，必须更新本文件。

# omicflow / omicsflow

A Pixi-based multi-omic workflow pipeline collection toolkit.

`omicsflow` 是一个以 Pixi recipe 为执行核心的多组学流程平台骨架。首版重点稳定这条主链路：

```text
project.yaml + samples.tsv -> Pixi recipe -> SQLite run ledger -> report
```

默认不会执行生信命令。`omicsflow run` 只创建运行台账和命令日志；只有显式添加 `--execute` 才会调用 Pixi。

## 快速验证

```bash
PYTHONPATH=src python -m omicsflow.cli validate examples/rnaseq/project.yaml
PYTHONPATH=src python -m omicsflow.cli plan examples/rnaseq/project.yaml
PYTHONPATH=src python -m omicsflow.cli run examples/rnaseq/project.yaml --analysis rnaseq
```

## CLI

```bash
omicsflow validate project.yaml
omicsflow plan project.yaml
omicsflow run project.yaml --analysis rnaseq
omicsflow resume <run_id>
omicsflow report <run_id>
omicsflow web
```

`validate` 会检查：

- `project.yaml` 与 `samples.tsv` 是否可读取
- 必需字段是否存在
- `sample_id` 是否重复
- `assay/library_strategy` 是否能匹配已注册 recipe
- `project.analyses` 是否启用了样本对应分析
- 每个分析是否有可用 reference key

## 自动创建 Index

在 `project.yaml` 中开启：

```yaml
project:
  references:
    genome: refs/genome.fa
    gtf: refs/genes.gtf
  index:
    build: true
    outdir: results/indexes/rnaseq_star
```

开启后，`omicsflow plan` 会先生成：

```bash
pixi run --manifest-path recipes/rnaseq/pixi.toml build_index refs/genome.fa refs/genes.gtf results/indexes/rnaseq_star
```

随后样本的 `run_pipeline` 会自动使用新建 index。不同分析类型的 `build_index` 由各自 Pixi recipe 实现，CLI 不直接调用 STAR、Bowtie2、BWA 或 kb。

## Pixi 命令形态

CLI 生成的命令保持项目内相对 recipe 路径：

```bash
pixi run --manifest-path recipes/rnaseq/pixi.toml run_pipeline S1 data/S1_R1.fastq.gz data/S1_R2.fastq.gz refs/star_index results/rnaseq/S1
```

如果 `project.yaml` 不在当前目录，样本、参考和输出路径会按 `project.yaml` 所在目录解析后写入命令；manifest 仍保持 `recipes/<analysis>/pixi.toml`。

## 当前 recipe

首批 Pixi 化 recipe：

- `recipes/rnaseq/pixi.toml`
- `recipes/atacseq/pixi.toml`
- `recipes/chipseq/pixi.toml`
- `recipes/cutandrun/pixi.toml`
- `recipes/scrnaseq/pixi.toml`
- `recipes/differentialabundance/pixi.toml`
- `recipes/proteomics/pixi.toml`
- `recipes/spatial/pixi.toml`
- `recipes/hic/pixi.toml`
- `recipes/eclipseq/pixi.toml`
- `recipes/ripseq/pixi.toml`
- `recipes/dripcseq/pixi.toml`
- `recipes/okseq/pixi.toml`
- `recipes/polysome/pixi.toml`
- `recipes/riboseq/pixi.toml`
- `recipes/smrnaseq/pixi.toml`
- `recipes/diaproteomics/pixi.toml`

这些 recipe 都提供 Pixi manifest、统一参数、任务依赖链、阶段摘要和报告 contract。复杂流程的生产执行能力会按具体实验平台继续补齐工具参数和解析器。

## 报告系统

`omicsflow report <run_id>` 会生成：

- `report_context.json`
- `report.md`
- `report.html`

规则层会解析以下汇总产物：

- `multiqc_general_stats.txt`
- `multiqc_data.json`
- `*.flagstat.txt`
- `*counts*.txt`
- `*.narrowPeak`
- `*peaks*.xls`
- `*matrix_summary.json`
- `*.h5ad` / `matrix.mtx` 文件索引

报告上下文中包含 `llm_input_contract`，明确可选 LLM 只能读取汇总指标和精选表格，不能读取 FASTQ、BAM、CRAM 或大体积原始矩阵。

## Web

```bash
PYTHONPATH=src python -m omicsflow.cli web
```

Web 首版提供：

- 运行列表和状态筛选
- 运行详情
- 日志 tail
- 产物分类索引
- 报告预览
- recipe 注册信息
- `/api/runs` 与 `/api/run?run_id=...`

Web 不触发隐式执行。执行仍必须通过 `omicsflow run ... --execute`。

## 测试

```bash
PYTHONPATH=src python -B -m unittest discover -s tests
```

测试覆盖：

- Pixi recipe contract
- registry 与别名归一化
- example 输入合同校验
- CLI 命令生成
- SQLite 台账
- 报告 fixture 解析
- Markdown/HTML 报告生成

# Pixi 驱动的多组学 nf-core 风格流程平台计划

## Summary

新建一个以 `pixi.toml` 为执行核心的多组学分析平台。整体形态是 CLI 为主、轻量 Web 管理进度、标准输入驱动运行、流程结束后自动生成 Markdown + HTML 结果解读报告。

项目不再以 Nextflow 作为默认执行层，而是参考 nf-core 的流程结构、工具选择和报告 contract，把常见分析拆成 Pixi 原生任务：`[dependencies]` 定义工具环境，`[tasks]` 通过 `depends-on` 串联质控、比对、结果处理、统计汇总和报告生成。

nf-core 官网当前以 pipeline 目录形式聚合大量社区流程；本项目只吸收流程设计和工具链，不复制 Nextflow 执行层。复杂流程先注册为 framework tier recipe，并具备 manifest、统一参数、阶段摘要和报告 contract。

## Design Principles

- Pixi 是默认执行层，Nextflow 只作为流程参考。
- 每个分析类型一个 `recipes/<analysis>/pixi.toml`。
- CLI 统一生成：

```bash
pixi run --manifest-path recipes/<analysis>/pixi.toml run_pipeline <sample> <read1> <read2> <index> <outdir>
```

- `run_pipeline` 只作为总入口，通过 `depends-on` 触发完整流程。
- `omicsflow run` 默认只创建 SQLite 台账和命令日志；只有显式 `--execute` 才执行 Pixi。
- 报告只读取汇总指标和精选表格，不读取 FASTQ、BAM、CRAM 或大体积原始矩阵。
- Pixi 使用原则以官方 getting started / Basic Usage 为准：
  - Pixi manifest 是每个 recipe 的环境与任务声明入口。
  - 依赖维护优先使用 `pixi add`、`pixi remove`、`pixi update`、`pixi upgrade`，避免不可追踪的手工环境。
  - 使用 `pixi lock` 创建或更新 lockfile，保证流程环境可复现。
  - 使用 `pixi run` 执行 manifest 中的 task，不绕过 Pixi 直接调用生信工具。
  - 使用 Pixi task 的 `depends-on` 表达任务依赖，不在 Python CLI 中重新实现 DAG 引擎。
  - 多环境使用 Pixi environments/features，例如 `align`, `report`, `downstream`, `web`。
  - recipe 显式声明 `platforms`，首选 `linux-64`, `osx-arm64`, `osx-64`；平台相关限制必须写入文档。
- bulk 和 single-cell 的下游分析模板参考 omicverse `.claude/skills`，但 skills 只用于定义分析步骤、报告章节和解释模板，不作为执行器。

## Key Interfaces

### 标准输入

标准输入采用 `project.yaml + samples.tsv`。

`project.yaml` 描述：

- project name
- species
- samples path
- references
- output_dir
- profile
- analyses
- report_language

`samples.tsv` 描述：

- 必需字段：`sample_id`, `assay`, `library_strategy`, `fastq_1`
- 推荐字段：`fastq_2`, `condition`, `batch`, `control_id`
- 扩展字段：按组学类型追加，例如 `strandedness`, `umi`, `slide`, `area`, `image`, `fraction`, `library_id`, `replicate`

### CLI

```bash
omicsflow validate project.yaml
omicsflow plan project.yaml
omicsflow run project.yaml --analysis rnaseq
omicsflow resume <run_id>
omicsflow report <run_id>
omicsflow web
omicsflow recipes --with-aliases
```

### Recipe Contract

每个 recipe 必须包含：

- `[dependencies]`
- `[tasks]`
- 必需 tasks：
  - `quality_control`
  - `mapping`
  - `process_results`
  - `multiqc_report`
  - `run_pipeline`
- 统一参数：
  - `sample`
  - `read1`
  - `read2`
  - `index`
  - `outdir`

首版允许 recipe 内部把复杂流程进一步拆成 `trim_reads`, `mark_duplicates`, `call_peaks`, `build_matrix`, `summarise_metrics` 等，但对外必须保留上述五个公共入口。

### Pixi Manifest Rules

每个 `pixi.toml` 推荐结构：

```toml
[project]
name = "omicsflow-<analysis>"
channels = ["conda-forge", "bioconda"]
platforms = ["linux-64", "osx-arm64", "osx-64"]

[dependencies]
# core tools

[feature.report.dependencies]
# report parsing, plotting, html/pdf export

[feature.downstream.dependencies]
# DEG/GSEA/single-cell clustering/downstream analysis

[environments]
default = ["report"]
downstream = ["report", "downstream"]

[tasks]
quality_control = { ... }
mapping = { ..., depends-on = [...] }
process_results = { ..., depends-on = [...] }
multiqc_report = { ..., depends-on = [...] }
run_pipeline = { ..., depends-on = [...] }
```

规则：

- Python CLI 只负责选择 recipe、生成 Pixi 命令、记录台账和生成报告。
- 工具环境必须写入 Pixi manifest。
- task 顺序由 Pixi `depends-on` 表达。
- recipe 不写入用户机器绝对路径；路径通过 CLI 参数传入。
- 一次性调试可以使用 `pixi exec`，正式流程不得依赖 `pixi exec`。
- 发布 recipe 更新时同步更新 lockfile，或在 release note 中说明未锁定原因。

## Architecture

```text
project.yaml + samples.tsv
        |
        v
omicsflow validate
        |
        v
recipe registry + sample selection
        |
        v
pixi run --manifest-path recipes/<analysis>/pixi.toml run_pipeline ...
        |
        v
SQLite run ledger + command log
        |
        v
result parsers -> report_context.json -> report.md -> report.html
        |
        v
lightweight web UI
```

## Python Modules

- `models.py`: Sample、ProjectConfig、PlannedCommand、RunRecord。
- `config.py`: 读取并解析 `project.yaml + samples.tsv`。
- `validation.py`: 输入合同校验，包括必需字段、重复样本、analysis/recipe/reference 匹配。
- `registry.py`: recipe 注册表、别名、reference keys、主要产物目录、实现层级。
- `recipes.py`: recipe 选择、manifest 路径、Pixi 命令生成。
- `runner.py`: 创建运行台账、写命令日志、可选执行 Pixi。
- `db.py`: SQLite 运行台账。
- `parsers.py`: MultiQC、flagstat、counts、peak、matrix summary 解析。
- `interpretation.py`: 分析类型解释模板和 LLM 输入边界。
- `reporting.py`: 报告上下文、Markdown、HTML 生成。
- `web.py`: 运行列表、状态查看、日志 tail、产物索引、报告预览、recipe 页面和 JSON API。

## Pipeline Coverage

## Omicverse Skills Alignment

bulk 与 single-cell 的下游解释和报告模板参考 omicverse skills 目录中的技能分组。当前计划吸收以下方向：

### Bulk skills

- `bulk-deg-analysis`: DEG 结果检查、volcano、heatmap、PCA、上下调基因摘要、结果表导出。
- `bulk-deseq2-analysis`: design formula、contrast、size factor、dispersion、shrinkage、normalized counts。
- `bulk-combat-correction`: batch metadata 检查、批次校正、校正前后 PCA/UMAP 对比。
- `bulk-wgcna-analysis`: 表达矩阵过滤、soft threshold、module detection、module-trait correlation。
- `bulk-stringdb-ppi`: DEG 到 STRING/PPI 网络、hub gene 候选。
- `bulk-to-single-deconvolution`: bulk matrix 与 single-cell reference 对接、cell type fraction 推断。
- `gsea-enrichment`: GSEA/ORA、pathway ranking、NES/FDR 摘要。

### Single-cell skills

- `single-preprocessing`: QC filters、mitochondrial/ribosomal metrics、normalization、HVG、batch-aware preprocessing。
- `single-clustering`: PCA、neighbor graph、Leiden/Louvain、UMAP/tSNE、resolution sweep。
- `single-annotation`: marker/reference annotation、annotation confidence table。
- `single-popv-annotation`: PopV/reference annotation workflow。
- `single-downstream-analysis`: marker genes、cluster/condition DEG、composition analysis。
- `single-trajectory`: pseudotime、lineage/state transition。
- `single-cellphone-db`: ligand-receptor communication。
- `single-scenic-grn`: regulon/GRN inference。
- `single-multiomics`: multimodal single-cell integration。
- `single-to-spatial-mapping`: spatial mapping/deconvolution。

这些 skills 不改变 Pixi 执行原则：下游分析仍以 Pixi recipe task 运行，skills 只用于定义报告结构、参数合同和解释模板。

### 1. RNA-seq

参考：`nf-core/rnaseq`。该流程接收 samplesheet/FASTQ 或 BAM，执行 QC、trim、alignment 或 pseudoalignment，输出表达矩阵和 QC 报告。其流程包括 FastQC、UMI-tools、Trim Galore、BBSplit、SortMeRNA、STAR/Salmon、STAR/RSEM、HISAT2、SAMtools、StringTie、bigWig、RSeQC、Qualimap、dupRadar、Preseq、DESeq2 和 MultiQC。

Pixi recipe：`recipes/rnaseq/pixi.toml`

首版 Pixi tasks：

- `quality_control`
  - FastQC
  - fastp 或 Trim Galore
  - 可选 UMI extraction
  - 可选 rRNA / contaminant screening
- `mapping`
  - STAR genome alignment
  - Salmon transcript quantification
  - 可选 HISAT2 route
- `process_results`
  - SAMtools sort/index/flagstat
  - featureCounts
  - StringTie
  - coverage bedGraph/bigWig
  - counts matrix 整理
- `multiqc_report`
  - MultiQC 汇总 FastQC、alignment、featureCounts、RSeQC/Qualimap 等指标
- `run_pipeline`
  - 总入口

报告 contract：

- `multiqc_general_stats.txt`
- `*.flagstat.txt`
- `*.counts.txt`
- expression matrix summary
- DEG/GSEA 下游入口

下游解释：

- DEG 表
- PCA / sample distance
- GSEA / pathway enrichment
- gene biotype 和 strandedness QC

Omicverse bulk skill 对齐：

- `bulk-deseq2-analysis`: `process_results` 产物进入 `downstream_deseq2` task，生成 DESeq2 design/contrast、normalized counts、dispersion QC、shrunken log2FC。
- `bulk-deg-analysis`: 报告解释 DEG 数量、top genes、volcano、heatmap、PCA。
- `gsea-enrichment`: 报告解释 NES、FDR、leading edge genes。
- `bulk-combat-correction`: 若 `samples.tsv` 有 `batch`，生成批次校正建议和校正前后 PCA 对比入口。
- `bulk-wgcna-analysis`: 作为可选 `downstream_wgcna` task，不默认执行。

### 2. Differential abundance / downstream matrix analysis

参考：`nf-core/differentialabundance`。该流程用于 feature/observation matrix 的差异分析，支持 RNA-seq 以及其他矩阵型数据，包含输入一致性检查、contrast 差异分析、可选 gene set analysis、探索图、交互式 Shiny 和 HTML 报告。

Pixi recipe：`recipes/differentialabundance/pixi.toml`

Pixi tasks：

- `quality_control`
  - matrix、sample metadata、contrast 文件一致性检查
- `mapping`
  - 对矩阵型流程不做 read mapping，此 task 作为 `prepare_matrix` contract
- `process_results`
  - DESeq2 / edgeR / limma
  - contrast 结果合并
  - GSEA / ORA
  - PCA、volcano、heatmap
- `multiqc_report`
  - 汇总差异分析 QC 和图表索引
- `run_pipeline`

报告 contract：

- normalized matrix
- contrast statistics
- DEG tables
- enrichment tables
- exploratory plots

Omicverse bulk skill 对齐：

- 主体参考 `bulk-deg-analysis` 和 `bulk-deseq2-analysis`。
- 富集解释参考 `gsea-enrichment`。
- 批次校正参考 `bulk-combat-correction`。
- PPI 和 hub gene 解释参考 `bulk-stringdb-ppi`。

### 3. ATAC-seq

参考：`nf-core/atacseq`。该流程用于 ATAC-seq peak calling 和 QC，包含 FastQC、Trim Galore、多 aligner 路线、Picard duplicate marking、library 合并、SAMtools/BEDTools 过滤、peak calling 和质量控制。

Pixi recipe：`recipes/atacseq/pixi.toml`

Pixi tasks：

- `quality_control`
  - FastQC
  - fastp 或 Trim Galore
- `mapping`
  - Bowtie2 / BWA / Chromap
  - SAMtools sort
- `process_results`
  - Picard MarkDuplicates
  - blacklist filtering
  - mitochondrial read metrics
  - fragment BED
  - MACS2 peak calling
  - TSS enrichment / FRiP / insert size
- `multiqc_report`
  - MultiQC + ATAC QC summary
- `run_pipeline`

报告 contract：

- flagstat
- duplicate rate
- insert size
- FRiP
- TSS enrichment
- peak count
- consensus peak summary

### 4. ChIP-seq

参考：`nf-core/chipseq`。该流程用于 ChIP-seq peak calling、QC 和 differential analysis，包含 FastQC、Trim Galore、多 aligner、Picard、library 合并、SAMtools/BEDTools 过滤、blacklist 去除和 peak calling。

Pixi recipe：`recipes/chipseq/pixi.toml`

Pixi tasks：

- `quality_control`
  - FastQC
  - fastp 或 Trim Galore
- `mapping`
  - BWA / Bowtie2 / Chromap / STAR
- `process_results`
  - SAMtools sort/index/flagstat
  - Picard MarkDuplicates
  - blacklist filtering
  - MACS2 peak calling
  - input/control-aware peak filtering
  - consensus peaks
  - coverage bigWig
- `multiqc_report`
  - MultiQC
- `run_pipeline`

报告 contract：

- flagstat
- duplicate rate
- blacklist filtering summary
- peak count
- consensus peak count
- FRiP
- control/input relationship

### 5. CUT&Tag / CUT&RUN / TIPseq

参考：`nf-core/cutandrun`。该流程包含 input checks、FastQ merge、FastQC、Trim Galore、Bowtie2 比对到 target 和 spike-in genome、SAMtools 过滤/排序/索引、Picard duplicate marking、bedGraph/bigWig、SEACR/MACS2 peak calling、consensus peak、Preseq、deepTools 和 peak QC。

Pixi recipe：`recipes/cutandrun/pixi.toml`（可与 `chipseq` 共用首版，后续拆分）

Pixi tasks：

- `quality_control`
  - FastQC
  - fastp 或 Trim Galore
  - spike-in metadata 校验
- `mapping`
  - Bowtie2 target genome
  - Bowtie2 spike-in genome
- `process_results`
  - SAMtools filter/sort/index
  - Picard MarkDuplicates
  - bedGraph
  - bigWig
  - SEACR / MACS2
  - consensus peak
  - deepTools fragment QC
- `multiqc_report`
- `run_pipeline`

报告 contract：

- target/spike-in alignment ratio
- fragment size
- duplicate rate
- peak count
- consensus peak summary
- library complexity

### 6. single-cell RNA-seq

参考：`nf-core/scrnaseq`。该流程支持 10x、DropSeq、SmartSeq 等 barcode-based protocols，并支持 SimpleAF/Alevin-Fry + AlevinQC、STARSolo、Kallisto + BUStools、Cell Ranger 等路线。

Pixi recipe：`recipes/scrnaseq/pixi.toml`

Pixi tasks：

- `quality_control`
  - FastQC
  - barcode/chemistry metadata 校验
- `mapping`
  - kb-python / Kallisto + BUStools
  - Alevin-Fry
  - STARSolo
  - Cell Ranger compatible input route
- `process_results`
  - raw matrix
  - filtered matrix
  - h5ad
  - empty droplet summary
  - cell/gene/UMI QC
  - mitochondrial/ribosomal metrics
- `multiqc_report`
  - MultiQC + AlevinQC / kb summary
- `run_pipeline`

报告 contract：

- cells
- genes
- UMIs
- mitochondrial fraction
- empty droplet summary
- h5ad/matrix summary
- clustering/annotation downstream entry

Omicverse single-cell skill 对齐：

- `single-preprocessing`: `process_results` 输出 QC filters、normalization、HVG 和 h5ad summary。
- `single-clustering`: 可选 `downstream_clustering` task 生成 PCA、neighbors、Leiden/Louvain、UMAP 和 resolution sweep。
- `single-annotation`: 可选 `downstream_annotation` task 生成 marker table、cell type labels 和 confidence。
- `single-popv-annotation`: reference-based annotation 可作为独立 Pixi environment。
- `single-downstream-analysis`: cluster/condition DEG、composition analysis 和 marker report。
- `single-trajectory`: pseudotime/lineage 作为可选 downstream task。
- `single-cellphone-db`: ligand-receptor communication 作为可选 downstream task。
- `single-scenic-grn`: regulon/GRN 作为可选 downstream task。

### 7. Spatial transcriptomics / spatial omics

参考：

- `nf-core/spatialvi`: Visium spatial transcriptomics，可从 raw data 运行 Space Ranger，也可处理 Space Ranger 产物，包含 QC/filtering、normalisation、dimensionality reduction、clustering 和 differential gene expression。
- `nf-core/sopa`: 面向 Xenium、Visium HD、MERSCOPE、CosMX、PhenoCycler、MACSima、Molecular Cartography 等空间组学，输出 SpatialData `.zarr` 和 `.explorer`。

Pixi recipe：`recipes/spatial/pixi.toml`

Pixi tasks：

- `quality_control`
  - sample sheet 校验
  - image、slide、area、capture area 校验
- `mapping`
  - Space Ranger route
  - spaceranger_count module compatible route
  - processed matrix route
- `process_results`
  - SpatialData / h5ad / zarr 整理
  - spot/cell QC
  - normalisation
  - dimensionality reduction
  - clustering
  - spatial feature summary
- `multiqc_report`
  - QC summary and artifact index
- `run_pipeline`

报告 contract：

- tissue image path
- spots/cells
- detected genes
- UMI summary
- clustering summary
- spatial coordinates summary
- `.zarr` / `.h5ad` / `.explorer` artifact index

Omicverse single/spatial skill 对齐：

- `single-to-spatial-mapping`: single-cell reference 到 spatial spot/cell mapping。
- `spatial-tutorials`: 空间坐标、组织区域和 spatial feature 可视化报告章节。
- `single-annotation`: 空间细胞类型或 spot annotation 解释模板。

### 8. Hi-C

参考：`nf-core/hic`。该流程包含 FastQC、HiC-Pro 两步 mapping、valid interaction detection、duplicate removal、raw/normalised contact maps、cooler multi-resolution contact maps、balancing、contact map export、HiC-Pro/HiCExplorer QC、cooltools compartment calling、TAD calling 和 MultiQC。

Pixi recipe：`recipes/hic/pixi.toml`

Pixi tasks：

- `quality_control`
  - FastQC
- `mapping`
  - Bowtie2 two-step Hi-C mapping
  - valid pair extraction
  - duplicate removal
- `process_results`
  - pairtools pairs
  - cooler `.cool` / `.mcool`
  - balancing
  - contact map export
  - compartments
  - TADs
- `multiqc_report`
  - HiC-Pro / HiCExplorer / MultiQC
- `run_pipeline`

报告 contract：

- valid pairs
- cis/trans ratio
- duplicate rate
- contact map resolutions
- compartment summary
- TAD summary

### 9. Proteomics LFQ

参考：`nf-core/proteomicslfq`。该流程面向 label-free quantification，使用 OpenMS 和 MSstats，包含 indexed mzML conversion、database search、re-scoring、FDR filtering、modification localization、protein inference/grouping、spectral counting 或 feature-based alignment/integration、MSstats 统计和 PTXQC。

Pixi recipe：`recipes/proteomics/pixi.toml`

Pixi tasks：

- `quality_control`
  - raw/mzML metadata
  - PTXQC-ready input
- `mapping`
  - database search
  - peptide-spectrum matching
  - Percolator-style rescoring
- `process_results`
  - FDR filtering
  - protein inference
  - LFQ quantification
  - MSstats contrasts
  - protein table summary
- `multiqc_report`
  - PTXQC / summary HTML index
- `run_pipeline`

报告 contract：

- PSM count
- peptide count
- protein count
- missingness
- LFQ intensity summary
- differential protein table

### 10. DIA proteomics

参考：`nf-core/diaproteomics`。默认步骤包括可选 EasyPQP DDA spectral library generation、OpenSwathWorkflow DIA targeted extraction、PyProphet FDR estimation、DIAlignR chromatogram alignment 和 MSstats statistical postprocessing。

Pixi recipe：`recipes/diaproteomics/pixi.toml`

Pixi tasks：

- `quality_control`
  - mzML / spectral library / iRT sheet 校验
- `mapping`
  - EasyPQP library generation 可选
  - OpenSwathWorkflow targeted extraction
- `process_results`
  - PyProphet FDR
  - DIAlignR alignment
  - MSstats statistics
- `multiqc_report`
  - DIA summary report
- `run_pipeline`

报告 contract：

- library summary
- peptide/protein FDR
- aligned chromatogram summary
- quantitative protein table

### 11. Ribo-seq

参考：`nf-core/riboseq`。该流程借用 RNA-seq 预处理：FastQ merge、strandedness inference、FastQC、UMI-tools、Trim Galore、BBSplit、SortMeRNA、STAR genome/transcriptome alignment、SAMtools、UMI dedup；下游包括 Ribo-TISH reading frame/P-site offset/TIS 或 ORF prediction、Ribotricer candidate ORF detection，以及可选 anota2seq translational efficiency。

Pixi recipe：`recipes/riboseq/pixi.toml`

Pixi tasks：

- `quality_control`
  - FastQC
  - adapter trimming
  - rRNA removal
  - footprint length QC
- `mapping`
  - STAR genome and transcriptome alignment
- `process_results`
  - SAMtools sort/index
  - P-site offset
  - frame periodicity
  - Ribo-TISH / Ribotricer
  - translational efficiency with matched RNA-seq
- `multiqc_report`
- `run_pipeline`

报告 contract：

- footprint length distribution
- frame bias
- P-site offset
- ORF/TIS predictions
- translational efficiency tables

### 12. small RNA-seq

参考：`nf-core/smrnaseq`。该流程是 Small RNA-seq best-practice pipeline。

Pixi recipe：`recipes/smrnaseq/pixi.toml`

Pixi tasks：

- `quality_control`
  - FastQC
  - small RNA adapter trimming
  - length distribution
- `mapping`
  - Bowtie / STAR small RNA route
  - miRBase / small RNA annotation reference
- `process_results`
  - miRNA counts
  - isomiR summary
  - small RNA class composition
- `multiqc_report`
- `run_pipeline`

报告 contract：

- read length distribution
- adapter trimming rate
- miRNA assignment rate
- small RNA class summary
- expression matrix

### 13. eCLIP-seq

Pixi recipe：`recipes/eclipseq/pixi.toml`

nf-core 目前没有作为首批稳定 Pixi-native 的直接执行目标。首版参考 RNA-seq 和 peak-based workflows 的公共结构，保留 manifest 和报告 contract。

Pixi tasks：

- `quality_control`: FastQC、adapter trimming、UMI 处理
- `mapping`: STAR/Bowtie2
- `process_results`: duplicate/UMI collapse、peak calling、control-aware enrichment、motif/annotation entry
- `multiqc_report`
- `run_pipeline`

报告 contract：

- UMI collapse summary
- mapping rate
- peak count
- control enrichment
- motif/annotation summary

### 14. RIP-seq

Pixi recipe：`recipes/ripseq/pixi.toml`

首版注册为 RNA-binding enrichment workflow contract。

Pixi tasks：

- `quality_control`: FastQC、trim
- `mapping`: STAR/Bowtie2
- `process_results`: enrichment windows、peak calling、input/control comparison
- `multiqc_report`
- `run_pipeline`

报告 contract：

- mapping rate
- enrichment region count
- input/control ratio
- annotation summary

### 15. DRIPc-seq

Pixi recipe：`recipes/dripcseq/pixi.toml`

首版注册为 R-loop associated transcript workflow contract。

Pixi tasks：

- `quality_control`
- `mapping`
- `process_results`
  - stranded alignment summary
  - peak/enrichment regions
  - gene overlap
- `multiqc_report`
- `run_pipeline`

报告 contract：

- strandedness
- enrichment region count
- gene overlap summary

### 16. OK-seq

Pixi recipe：`recipes/okseq/pixi.toml`

首版注册为 replication fork directionality workflow contract。

Pixi tasks：

- `quality_control`
- `mapping`
- `process_results`
  - genome binning
  - Watson/Crick read balance
  - replication fork directionality
- `multiqc_report`
- `run_pipeline`

报告 contract：

- bin-level counts
- directionality score
- replication domain summary

### 17. Polysome profiling

Pixi recipe：`recipes/polysome/pixi.toml`

首版注册为 fraction-level expression workflow contract。

Pixi tasks：

- `quality_control`
- `mapping`
- `process_results`
  - fraction-level counts
  - translational state summaries
  - optional DE over fractions
- `multiqc_report`
- `run_pipeline`

报告 contract：

- fraction QC
- expression matrix
- translational shift summary

## Recipe Implementation Tiers

### Tier 1: 首版 Pixi-native

- `rnaseq`
- `atacseq`
- `chipseq`
- `scrnaseq`

要求：

- Pixi dependencies 使用真实工具名。
- 五个必需 task 串联完整。
- 能生成可审计命令。
- 报告 parser 至少能解析 MultiQC、flagstat 和核心矩阵/peak 指标。

### Tier 2: Framework tier，逐步生产化

- `proteomics`
- `spatial`
- `hic`
- `riboseq`
- `smrnaseq`
- `differentialabundance`
- `diaproteomics`

要求：

- 保留 recipe manifest。
- 保留统一参数。
- 保留报告 contract。
- 在 README/registry 中明确 framework tier、主要产物和报告 contract。

### Tier 3: 先保留 contract

- `eclipseq`
- `ripseq`
- `dripcseq`
- `okseq`
- `polysome`

要求：

- 不承诺生产执行。
- 先固定输出目录、指标、报告字段。
- 后续补齐 Pixi-native 工具链。

## Reporting

每次标准流程结束后生成：

- `report_context.json`: 机器可读指标。
- `report.md`: 中文详细结果解读。
- `report.html`: 可浏览报告。

报告引擎采用“规则 + 可选 LLM”：

- 规则层解析：
  - MultiQC
  - flagstat
  - counts
  - peak stats
  - matrix summary
  - contact map summary
  - proteomics quant summary
  - spatial summary
- LLM 只读取 `report_context.json` 中的 `llm_input_contract.allowed_inputs`。
- LLM 不读取 FASTQ、BAM、CRAM、raw、mzML、raw image 或大体积原始矩阵。

### Downstream Report Sections

bulk RNA-seq / matrix 型报告章节：

- 样本和设计矩阵
- QC 汇总
- normalization summary
- PCA/sample distance
- DEG contrast summary
- volcano / heatmap
- GSEA/ORA
- batch effect notes
- PPI / hub gene 可选章节

single-cell 报告章节：

- raw/filtered cell matrix summary
- QC threshold
- mitochondrial/ribosomal metrics
- normalization/HVG
- PCA/neighbors/clustering
- UMAP/tSNE
- marker genes
- annotation confidence
- trajectory / communication / GRN 可选章节

spatial 报告章节：

- tissue/image/slide metadata
- spot/cell QC
- spatial coordinate summary
- cluster/region summary
- single-cell reference mapping
- spatial feature plots artifact index

## Web

Web 首版只做轻量管理：

- 运行列表
- 状态筛选
- 运行详情
- 日志 tail
- 产物索引
- 报告预览
- recipe registry 页面
- JSON API:
  - `/api/runs`
  - `/api/run?run_id=<run_id>`

Web 不触发隐式执行；所有执行必须通过 CLI 的 `--execute`。

## SQLite Run Ledger

默认数据库：`.omicsflow/omicsflow.sqlite`

字段：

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

状态：

- `planned`
- `running`
- `completed`
- `failed`
- `resumed`

## Test Plan

- Pixi recipe 测试：
  - 每个 `pixi.toml` 有 `[dependencies]` 和 `[tasks]`
  - 必需 task 存在
  - 统一 args 存在且顺序一致
  - `depends-on` 链完整
- Registry 测试：
  - 每个 registry 项都有 manifest
  - alias 能正确归一化
  - tier 状态明确
- 参数测试：
  - `run_pipeline sample read1 read2 index outdir`
  - manifest path 保持 `recipes/<analysis>/pixi.toml`
- CLI 测试：
  - `validate`
  - `plan`
  - `run` 默认只建台账
  - `resume`
  - `report`
- SQLite 测试：
  - run ledger 创建
  - 状态更新
  - command log
- 报告测试：
  - 固定 MultiQC/flagstat/counts/peak/matrix fixture
  - 稳定生成 Markdown/HTML/context
- Smoke examples：
  - `examples/rnaseq`
  - `examples/atacseq`
  - `examples/chipseq`
  - `examples/scrnaseq`
  - `examples/proteomics`

## nf-core References Used For Workflow Design

- nf-core pipelines directory: `https://nf-co.re/pipelines`
- `nf-core/rnaseq`: `https://github.com/nf-core/rnaseq`
- `nf-core/atacseq`: `https://github.com/nf-core/atacseq`
- `nf-core/chipseq`: `https://github.com/nf-core/chipseq`
- `nf-core/cutandrun`: `https://github.com/nf-core/cutandrun`
- `nf-core/scrnaseq`: `https://nf-co.re/scrnaseq`
- `nf-core/differentialabundance`: `https://github.com/nf-core/differentialabundance`
- `nf-core/spatialvi`: `https://github.com/nf-core/spatialvi`
- `nf-core/sopa`: `https://nf-co.re/sopa/dev/`
- `nf-core/hic`: `https://github.com/nf-core/hic`
- `nf-core/proteomicslfq`: `https://github.com/nf-core/proteomicslfq`
- `nf-core/diaproteomics`: `https://github.com/nf-core/diaproteomics`
- `nf-core/riboseq`: `https://github.com/nf-core/riboseq`
- `nf-core/smrnaseq`: `https://nf-co.re/smrnaseq/dev`
- Pixi Basic Usage: `https://pixi.prefix.dev/latest/getting_started/`
- omicverse skills: `https://github.com/omicverse/omicverse/tree/master/.claude/skills`

## Assumptions

- 默认执行目标是 Pixi，不默认调用 Nextflow。
- nf-core 作为流程设计参考和工具选择参考，不直接复制完整 Nextflow 实现。
- 首版优先保证 recipe 协议、CLI 编排、报告生成和 Web 台账稳定。
- 没有稳定 Pixi-native 方案的流程先作为 framework tier 注册 manifest、阶段摘要和报告 contract，再逐步补齐生产执行参数。

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RecipeSpec:
    name: str
    title: str
    description: str
    assays: tuple[str, ...]
    library_strategies: tuple[str, ...]
    reference_keys: tuple[str, ...]
    primary_outputs: tuple[str, ...]
    tier: str


RECIPE_REGISTRY: dict[str, RecipeSpec] = {
    "rnaseq": RecipeSpec(
        name="rnaseq",
        title="RNA-seq",
        description="bulk RNA-seq quality control, alignment or quantification, count matrix and MultiQC summary.",
        assays=("rna", "transcriptome"),
        library_strategies=("rna-seq", "rnaseq", "bulk-rna-seq", "bulk-rnaseq", "mrna-seq"),
        reference_keys=("star_index", "salmon_index", "rnaseq_index", "genome"),
        primary_outputs=("qc", "mapping", "counts", "multiqc"),
        tier="pixi-native",
    ),
    "atacseq": RecipeSpec(
        name="atacseq",
        title="ATAC-seq",
        description="ATAC-seq quality control, bowtie2/bwa alignment, fragments, peak calling and MultiQC summary.",
        assays=("atac", "chromatin-accessibility"),
        library_strategies=("atac-seq", "atacseq"),
        reference_keys=("bowtie2_index", "bwa_index", "atacseq_index", "genome"),
        primary_outputs=("qc", "mapping", "fragments", "peaks", "multiqc"),
        tier="pixi-native",
    ),
    "chipseq": RecipeSpec(
        name="chipseq",
        title="ChIP-seq",
        description="ChIP-seq quality control, alignment, peak calling and MultiQC summary.",
        assays=("chip", "chip-seq"),
        library_strategies=("chip-seq", "chipseq"),
        reference_keys=("bowtie2_index", "bwa_index", "chipseq_index", "genome"),
        primary_outputs=("qc", "mapping", "peaks", "multiqc"),
        tier="pixi-native",
    ),
    "cutandrun": RecipeSpec(
        name="cutandrun",
        title="CUT&Tag / CUT&RUN",
        description="CUT&Tag and CUT&RUN framework with target/spike-in alignment, fragment QC and SEACR/MACS2 peak summaries.",
        assays=("cut&tag", "cut-tag", "cut&run", "cut-run", "tipseq"),
        library_strategies=("cut&tag", "cut-tag", "cut&run", "cut-run", "tipseq"),
        reference_keys=("bowtie2_index", "spikein_index", "bwa_index", "genome"),
        primary_outputs=("qc", "mapping", "spikein", "fragments", "peaks", "multiqc"),
        tier="framework",
    ),
    "scrnaseq": RecipeSpec(
        name="scrnaseq",
        title="single-cell RNA-seq",
        description="single-cell RNA-seq quality control, kb-compatible count matrix and QC summary.",
        assays=("scrna", "single-cell", "single-cell-rna"),
        library_strategies=("scrna-seq", "scrnaseq", "single-cell-rna-seq", "10x", "10xv3"),
        reference_keys=("transcriptome", "kb_index", "scrnaseq_index", "genome"),
        primary_outputs=("qc", "matrix", "summary", "multiqc"),
        tier="pixi-native",
    ),
    "differentialabundance": RecipeSpec(
        name="differentialabundance",
        title="differential abundance",
        description="Matrix-level differential abundance framework for DESeq2/edgeR/limma style contrasts and enrichment reports.",
        assays=("matrix", "differential", "differential-abundance"),
        library_strategies=("differentialabundance", "deg", "deseq2", "edger", "limma"),
        reference_keys=("matrix", "annotation", "gene_sets", "genome"),
        primary_outputs=("qc", "matrix", "differential", "enrichment", "multiqc"),
        tier="framework",
    ),
    "proteomics": RecipeSpec(
        name="proteomics",
        title="proteomics",
        description="LFQ/DDA proteomics framework for search, FDR filtering, protein inference, quantification and MSstats-ready reports.",
        assays=("proteomics", "protein"),
        library_strategies=("lfq", "dia", "dda", "proteomics"),
        reference_keys=("database", "fasta", "proteomics_index"),
        primary_outputs=("qc", "search", "quant", "multiqc"),
        tier="framework",
    ),
    "diaproteomics": RecipeSpec(
        name="diaproteomics",
        title="DIA proteomics",
        description="DIA proteomics framework for spectral library handling, targeted extraction, FDR, alignment and statistical summaries.",
        assays=("dia", "proteomics-dia"),
        library_strategies=("dia", "diaproteomics", "swath"),
        reference_keys=("library", "database", "fasta"),
        primary_outputs=("qc", "library", "extraction", "statistics", "multiqc"),
        tier="framework",
    ),
    "spatial": RecipeSpec(
        name="spatial",
        title="spatial transcriptomics",
        description="Spatial transcriptomics framework for Visium-like matrices, image metadata, SpatialData/h5ad summaries and reports.",
        assays=("spatial", "spatial-transcriptomics"),
        library_strategies=("visium", "spatial-rna-seq", "spatial-transcriptomics"),
        reference_keys=("transcriptome", "spaceranger_reference", "genome"),
        primary_outputs=("qc", "matrix", "spatial", "multiqc"),
        tier="framework",
    ),
    "hic": RecipeSpec(
        name="hic",
        title="Hi-C",
        description="Hi-C framework for read QC, valid pairs, cooler contact maps, compartments, TADs and QC summaries.",
        assays=("hic", "chromatin-conformation"),
        library_strategies=("hi-c", "hic"),
        reference_keys=("bwa_index", "hic_index", "genome"),
        primary_outputs=("qc", "mapping", "contacts", "multiqc"),
        tier="framework",
    ),
    "eclipseq": RecipeSpec(
        name="eclipseq",
        title="eCLIP-seq",
        description="eCLIP-seq framework for UMI-aware QC, alignment, RNA-binding peak summaries and annotation reports.",
        assays=("eclip", "eclip-seq"),
        library_strategies=("eclip-seq", "eclipseq"),
        reference_keys=("star_index", "bowtie2_index", "genome"),
        primary_outputs=("qc", "mapping", "peaks", "multiqc"),
        tier="framework",
    ),
    "ripseq": RecipeSpec(
        name="ripseq",
        title="RIP-seq",
        description="RIP-seq framework for RNA-binding enrichment, input/control comparison and annotation summaries.",
        assays=("rip", "rip-seq"),
        library_strategies=("rip-seq", "ripseq"),
        reference_keys=("star_index", "bowtie2_index", "genome"),
        primary_outputs=("qc", "mapping", "peaks", "multiqc"),
        tier="framework",
    ),
    "dripcseq": RecipeSpec(
        name="dripcseq",
        title="DRIPc-seq",
        description="DRIPc-seq framework for R-loop associated transcript enrichment and stranded region summaries.",
        assays=("dripc", "dripc-seq"),
        library_strategies=("dripc-seq", "dripcseq"),
        reference_keys=("star_index", "bowtie2_index", "genome"),
        primary_outputs=("qc", "mapping", "peaks", "multiqc"),
        tier="framework",
    ),
    "okseq": RecipeSpec(
        name="okseq",
        title="OK-seq",
        description="OK-seq framework for replication fork directionality, bin-level counts and domain summaries.",
        assays=("okseq", "ok-seq"),
        library_strategies=("ok-seq", "okseq"),
        reference_keys=("bowtie2_index", "bwa_index", "genome"),
        primary_outputs=("qc", "mapping", "directionality", "multiqc"),
        tier="framework",
    ),
    "polysome": RecipeSpec(
        name="polysome",
        title="polysome profiling",
        description="Polysome profiling framework for fraction-level expression, translational state and shift summaries.",
        assays=("polysome", "polysome-profiling"),
        library_strategies=("polysome-profiling", "polysome-rna-seq"),
        reference_keys=("star_index", "salmon_index", "genome"),
        primary_outputs=("qc", "mapping", "counts", "multiqc"),
        tier="framework",
    ),
    "riboseq": RecipeSpec(
        name="riboseq",
        title="Ribo-seq",
        description="Ribo-seq framework for footprint QC, P-site/frame summaries, ORF detection and translational efficiency reports.",
        assays=("ribo", "riboseq", "ribo-seq"),
        library_strategies=("ribo-seq", "riboseq"),
        reference_keys=("star_index", "bowtie2_index", "genome"),
        primary_outputs=("qc", "mapping", "counts", "multiqc"),
        tier="framework",
    ),
    "smrnaseq": RecipeSpec(
        name="smrnaseq",
        title="small RNA-seq",
        description="Small RNA-seq framework for adapter trimming, length distribution, miRNA assignment and small RNA class summaries.",
        assays=("small-rna", "smrna", "mirna"),
        library_strategies=("small-rna-seq", "smrnaseq", "mirna-seq"),
        reference_keys=("bowtie_index", "mirbase", "genome"),
        primary_outputs=("qc", "mapping", "counts", "classes", "multiqc"),
        tier="framework",
    ),
}


def _normalize_key(value: str) -> str:
    return value.strip().lower().replace("_", "-").replace(" ", "-")


def build_alias_index() -> dict[str, str]:
    """Map user-facing assay and strategy names to one internal standard analysis name."""
    aliases: dict[str, str] = {}
    for name, spec in RECIPE_REGISTRY.items():
        aliases[name] = name
        aliases[_normalize_key(spec.title)] = name
        for value in spec.assays + spec.library_strategies:
            aliases[_normalize_key(value)] = name
    return aliases


ANALYSIS_ALIASES = build_alias_index()

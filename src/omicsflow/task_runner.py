from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from .registry import RECIPE_REGISTRY


STAGE_DIRS = {
    "quality_control": "qc",
    "mapping": "mapping",
    "process_results": "summary",
    "multiqc_report": "multiqc",
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def discover_artifacts(outdir: Path) -> dict[str, list[str]]:
    groups = {
        "qc": [],
        "mapping": [],
        "counts": [],
        "peaks": [],
        "matrix": [],
        "contacts": [],
        "quant": [],
        "multiqc": [],
        "other": [],
    }
    if not outdir.exists():
        return groups
    for path in sorted(outdir.rglob("*")):
        if not path.is_file():
            continue
        probe = path.as_posix().lower()
        if "multiqc" in probe:
            groups["multiqc"].append(path.as_posix())
        elif "qc" in probe or "fastp" in probe or "fastqc" in probe:
            groups["qc"].append(path.as_posix())
        elif "mapping" in probe or probe.endswith(".bam") or "flagstat" in probe:
            groups["mapping"].append(path.as_posix())
        elif "count" in probe:
            groups["counts"].append(path.as_posix())
        elif "peak" in probe or "narrowpeak" in probe:
            groups["peaks"].append(path.as_posix())
        elif "matrix" in probe or probe.endswith((".h5ad", ".mtx", ".zarr")):
            groups["matrix"].append(path.as_posix())
        elif "contact" in probe or probe.endswith((".cool", ".mcool", ".pairs")):
            groups["contacts"].append(path.as_posix())
        elif "quant" in probe or "protein" in probe or "peptide" in probe:
            groups["quant"].append(path.as_posix())
        else:
            groups["other"].append(path.as_posix())
    return groups


def write_stage_summary(
    *,
    analysis: str,
    stage: str,
    sample: str,
    read1: str,
    read2: str,
    index: str,
    outdir: Path,
) -> Path:
    if analysis not in RECIPE_REGISTRY:
        raise SystemExit(f"Unknown analysis: {analysis}")
    spec = RECIPE_REGISTRY[analysis]
    stage_dir = outdir / STAGE_DIRS.get(stage, "summary")
    stage_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "analysis": analysis,
        "title": spec.title,
        "tier": spec.tier,
        "stage": stage,
        "sample": sample,
        "read1": read1,
        "read2": read2,
        "index": index,
        "outdir": outdir.as_posix(),
        "primary_outputs": list(spec.primary_outputs),
        "timestamp": utc_now(),
        "artifacts": discover_artifacts(outdir),
    }
    path = stage_dir / f"{sample}.{stage}.summary.json"
    path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="omicsflow-task")
    parser.add_argument("analysis")
    parser.add_argument("stage")
    parser.add_argument("sample")
    parser.add_argument("read1")
    parser.add_argument("read2")
    parser.add_argument("index")
    parser.add_argument("outdir")
    args = parser.parse_args(argv)

    path = write_stage_summary(
        analysis=args.analysis,
        stage=args.stage,
        sample=args.sample,
        read1=args.read1,
        read2=args.read2,
        index=args.index,
        outdir=Path(args.outdir),
    )
    print(path.as_posix())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from .registry import RECIPE_REGISTRY


def write_index_summary(analysis: str, genome: str, gtf: str, outdir: str) -> Path:
    if analysis not in RECIPE_REGISTRY:
        raise SystemExit(f"Unknown analysis: {analysis}")
    path = Path(outdir)
    path.mkdir(parents=True, exist_ok=True)
    summary = {
        "analysis": analysis,
        "title": RECIPE_REGISTRY[analysis].title,
        "tier": RECIPE_REGISTRY[analysis].tier,
        "genome": genome,
        "gtf": gtf,
        "outdir": path.as_posix(),
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "note": "Index framework summary. Tool-specific index files are produced by recipe commands when configured.",
    }
    summary_path = path / f"{analysis}.index_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="omicsflow-index")
    parser.add_argument("analysis")
    parser.add_argument("genome")
    parser.add_argument("gtf")
    parser.add_argument("outdir")
    args = parser.parse_args(argv)
    print(write_index_summary(args.analysis, args.genome, args.gtf, args.outdir).as_posix())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from omicsflow.task_runner import write_stage_summary


class TaskRunnerTests(unittest.TestCase):
    def test_stage_summary_indexes_existing_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            outdir = Path(tmp) / "results"
            (outdir / "counts").mkdir(parents=True)
            (outdir / "counts" / "S1.counts.txt").write_text("Geneid\tS1\nGENE1\t1\n", encoding="utf-8")
            summary_path = write_stage_summary(
                analysis="rnaseq",
                stage="process_results",
                sample="S1",
                read1="R1.fq.gz",
                read2="R2.fq.gz",
                index="refs/star_index",
                outdir=outdir,
            )

            summary = json.loads(summary_path.read_text(encoding="utf-8"))
        self.assertEqual(summary["analysis"], "rnaseq")
        self.assertEqual(summary["stage"], "process_results")
        self.assertIn("counts", summary["artifacts"])
        self.assertEqual(len(summary["artifacts"]["counts"]), 1)


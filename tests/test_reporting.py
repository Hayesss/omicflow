from __future__ import annotations

import shutil
import tempfile
import unittest
from pathlib import Path

from omicsflow.reporting import collect_metrics, render_markdown


ROOT = Path(__file__).resolve().parents[1]


class ReportingTests(unittest.TestCase):
    def test_collect_metrics_parses_fixture_values(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "artifacts"
            (root / "multiqc").mkdir(parents=True)
            (root / "mapping").mkdir()
            (root / "counts").mkdir()
            (root / "peaks").mkdir()
            (root / "matrix").mkdir()

            fixture = ROOT / "tests/fixtures/report"
            shutil.copy(fixture / "multiqc_general_stats.txt", root / "multiqc/multiqc_general_stats.txt")
            shutil.copy(fixture / "S1.flagstat.txt", root / "mapping/S1.flagstat.txt")
            shutil.copy(fixture / "S1.counts.txt", root / "counts/S1.counts.txt")
            shutil.copy(fixture / "S1.narrowPeak", root / "peaks/S1.narrowPeak")
            shutil.copy(fixture / "S1.matrix_summary.json", root / "matrix/S1.matrix_summary.json")

            metrics = collect_metrics(root.as_posix())

        self.assertTrue(metrics["multiqc_found"])
        self.assertEqual(metrics["flagstat"][0]["mapped_percent"], 90.0)
        self.assertEqual(metrics["counts"][0]["assigned_reads"], 50)
        self.assertEqual(metrics["peaks"][0]["peaks"], 2)
        self.assertEqual(metrics["matrix_summaries"][0]["cells"], 1000)
        self.assertEqual(metrics["summary"]["total_assigned_reads"], 50)
        self.assertEqual(metrics["summary"]["total_peaks"], 2)

    def test_render_markdown_includes_parsed_sections(self) -> None:
        context = {
            "run": {
                "project_name": "demo",
                "analysis": "rnaseq",
                "run_id": "rnaseq-test",
                "status": "completed",
                "started_at": "2026-01-01T00:00:00+00:00",
                "ended_at": "2026-01-01T00:01:00+00:00",
                "artifact_path": "results/rnaseq",
                "log_path": ".omicsflow/runs/rnaseq-test/commands.log",
            },
            "metrics": {
                "multiqc_found": True,
                "flagstat_files": ["S1.flagstat.txt"],
                "count_tables": ["S1.counts.txt"],
                "peak_files": ["S1.narrowPeak"],
                "matrix_files": [],
                "summary": {"total_assigned_reads": 50, "total_peaks": 2},
                "flagstat": [{"path": "S1.flagstat.txt", "mapped_percent": 90.0, "total_reads": 100}],
                "counts": [{"path": "S1.counts.txt", "genes": 2, "assigned_reads": 50}],
                "peaks": [{"path": "S1.narrowPeak", "peaks": 2}],
            },
            "interpretation": {
                "interpretation": ["规则层解释"],
                "next_steps": ["生成 DEG 表"],
                "risks": ["确认参考版本"],
            },
            "commands": [["pixi", "run", "run_pipeline"]],
        }
        markdown = render_markdown(context)
        self.assertIn("## 指标明细", markdown)
        self.assertIn("assigned reads 合计: 50", markdown)
        self.assertIn("mapped 90.0%", markdown)
        self.assertIn("## LLM 输入边界", markdown)

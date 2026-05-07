from __future__ import annotations

import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from omicsflow.config import load_project
from omicsflow.db import RunStore
from omicsflow.recipes import plan_commands
from omicsflow.reporting import generate_report
from omicsflow.runner import create_run
from omicsflow.validation import validate_project_contract


ROOT = Path(__file__).resolve().parents[1]


class CliContractTests(unittest.TestCase):
    def test_plan_uses_relative_recipe_manifest(self) -> None:
        project = load_project(ROOT / "examples/rnaseq/project.yaml")
        planned = plan_commands(project, "rnaseq")
        self.assertEqual(len(planned), 2)
        self.assertEqual(
            planned[0].command,
            [
                "pixi",
                "run",
                "--manifest-path",
                "recipes/rnaseq/pixi.toml",
                "run_pipeline",
                "S1",
                "examples/rnaseq/data/S1_R1.fastq.gz",
                "examples/rnaseq/data/S1_R2.fastq.gz",
                "examples/rnaseq/refs/star_index",
                "examples/rnaseq/results/rnaseq/S1",
            ],
        )

    def test_validate_project_contract_checks_references(self) -> None:
        project = load_project(ROOT / "examples/rnaseq/project.yaml")
        result = validate_project_contract(project)
        self.assertTrue(result.ok)
        self.assertEqual(result.errors, ())

    def test_auto_index_plan_adds_build_index_command(self) -> None:
        project = load_project(ROOT / "examples/rnaseq_autoindex/project.yaml")
        planned = plan_commands(project, "rnaseq")
        self.assertEqual(planned[0].command_type, "build_index")
        self.assertEqual(planned[0].command[:5], ["pixi", "run", "--manifest-path", "recipes/rnaseq/pixi.toml", "build_index"])
        self.assertEqual(planned[1].command_type, "run_pipeline")
        self.assertIn("examples/rnaseq_autoindex/results/indexes/rnaseq_star", planned[1].command)

    def test_run_creates_ledger_without_execution(self) -> None:
        project = load_project(ROOT / "examples/rnaseq/project.yaml")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            project = replace(project, output_dir=(tmp_path / "results").as_posix())
            store = RunStore(tmp_path / "runs.sqlite")
            run_id = create_run(project, "rnaseq", store=store)
            record = store.get_run(run_id)
            self.assertIsNotNone(record)
            self.assertEqual(record.status, "planned")
            self.assertTrue((tmp_path / record.log_path).exists())

    def test_report_generation_uses_rule_context(self) -> None:
        project = load_project(ROOT / "examples/rnaseq/project.yaml")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            project = replace(project, output_dir=(tmp_path / "results").as_posix())
            store = RunStore(tmp_path / "runs.sqlite")
            run_id = create_run(project, "rnaseq", store=store)
            record = store.get_run(run_id)
            assert record is not None
            artifact_root = Path(record.artifact_path)
            (artifact_root / "S1" / "mapping").mkdir(parents=True)
            (artifact_root / "S1" / "counts").mkdir(parents=True)
            (artifact_root / "S1" / "multiqc" / "multiqc_data").mkdir(parents=True)
            (artifact_root / "S1" / "mapping" / "S1.flagstat.txt").write_text(
                "10 + 0 in total\n",
                encoding="utf-8",
            )
            (artifact_root / "S1" / "counts" / "S1.counts.txt").write_text(
                "Geneid\tS1\nGENE1\t42\n",
                encoding="utf-8",
            )
            (artifact_root / "S1" / "multiqc" / "multiqc_data" / "multiqc_general_stats.txt").write_text(
                "sample\tmetric\nS1\t1\n",
                encoding="utf-8",
            )
            html_path = generate_report(run_id, store=store)

            self.assertTrue(html_path.exists())
            self.assertTrue((html_path.parent / "report.md").exists())
            context = (html_path.parent / "report_context.json").read_text(encoding="utf-8")
            self.assertIn('"multiqc_found": true', context)


if __name__ == "__main__":
    unittest.main()

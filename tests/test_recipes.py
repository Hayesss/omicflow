from __future__ import annotations

import re
import unittest
from pathlib import Path

from omicsflow.registry import RECIPE_REGISTRY


ROOT = Path(__file__).resolve().parents[1]
REQUIRED_TASKS = ["quality_control", "mapping", "process_results", "multiqc_report", "run_pipeline"]
REQUIRED_ARGS = 'args = ["sample", "read1", "read2", "index", "outdir"]'
BUILD_INDEX_ARGS = 'args = ["genome", "gtf", "outdir"]'
DEPENDENCY_CHAIN = {
    "mapping": "quality_control",
    "process_results": "mapping",
    "multiqc_report": "process_results",
    "run_pipeline": "multiqc_report",
}


class RecipeContractTests(unittest.TestCase):
    def test_all_recipes_follow_contract(self) -> None:
        manifests = sorted((ROOT / "recipes").glob("*/pixi.toml"))
        manifest_names = {path.parent.name for path in manifests}
        self.assertEqual(set(RECIPE_REGISTRY), manifest_names)

        for manifest in manifests:
            text = manifest.read_text(encoding="utf-8")
            with self.subTest(manifest=manifest):
                self.assertIn("[dependencies]", text)
                self.assertIn("[tasks]", text)
                self.assertIn("multiqc", text)
                build_line = self._task_line(text, "build_index")
                self.assertIn(BUILD_INDEX_ARGS, build_line)
                for task in REQUIRED_TASKS:
                    line = self._task_line(text, task)
                    self.assertIn(REQUIRED_ARGS, line)
                for task, dependency in DEPENDENCY_CHAIN.items():
                    line = self._task_line(text, task)
                    self.assertIn(f'task = "{dependency}"', line)

    def _task_line(self, text: str, task: str) -> str:
        match = re.search(rf"^{task}\s*=\s*.*$", text, flags=re.MULTILINE)
        self.assertIsNotNone(match, f"missing task {task}")
        return match.group(0) if match else ""

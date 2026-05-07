from __future__ import annotations

import unittest
from pathlib import Path

from omicsflow.config import load_project
from omicsflow.validation import validate_project_contract


ROOT = Path(__file__).resolve().parents[1]


class ExampleSmokeTests(unittest.TestCase):
    def test_all_examples_validate(self) -> None:
        for project_yaml in sorted((ROOT / "examples").glob("*/project.yaml")):
            with self.subTest(project_yaml=project_yaml):
                project = load_project(project_yaml)
                result = validate_project_contract(project)
                self.assertEqual(result.errors, ())


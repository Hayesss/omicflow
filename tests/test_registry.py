from __future__ import annotations

import unittest

from omicsflow.recipes import normalize_analysis, reference_index
from omicsflow.registry import RECIPE_REGISTRY


class RegistryTests(unittest.TestCase):
    def test_aliases_are_explained_by_registry(self) -> None:
        self.assertEqual(normalize_analysis("RNA-seq"), "rnaseq")
        self.assertEqual(normalize_analysis("CUT&Tag"), "cutandrun")
        self.assertEqual(normalize_analysis("10xv3"), "scrnaseq")
        self.assertEqual(normalize_analysis("DIA"), "diaproteomics")
        self.assertEqual(normalize_analysis("Hi-C"), "hic")
        self.assertEqual(normalize_analysis("Ribo-seq"), "riboseq")
        self.assertEqual(normalize_analysis("small-RNA-seq"), "smrnaseq")

    def test_reference_keys_live_with_recipe_specs(self) -> None:
        self.assertEqual(RECIPE_REGISTRY["rnaseq"].reference_keys[0], "star_index")
        self.assertIn("primary_outputs", RECIPE_REGISTRY["atacseq"].__dataclass_fields__)
        self.assertEqual(RECIPE_REGISTRY["spatial"].tier, "framework")

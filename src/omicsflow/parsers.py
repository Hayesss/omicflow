from __future__ import annotations

import csv
import json
import re
from pathlib import Path
from typing import Any


def parse_multiqc_general_stats(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8", errors="replace", newline="") as handle:
        reader = csv.DictReader(handle, delimiter="\t")
        if not reader.fieldnames:
            return {}
        sample_column = reader.fieldnames[0]
        parsed: dict[str, dict[str, str]] = {}
        for row in reader:
            sample = row.get(sample_column, "").strip()
            if sample:
                parsed[sample] = {key: value for key, value in row.items() if key != sample_column and value}
        return parsed


def parse_multiqc_data_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    return data if isinstance(data, dict) else {}


def parse_flagstat(path: Path) -> dict[str, int | float | str]:
    text = path.read_text(encoding="utf-8", errors="replace")
    metrics: dict[str, int | float | str] = {"path": path.as_posix()}

    total = re.search(r"^(\d+) \+ \d+ in total", text, flags=re.MULTILINE)
    mapped = re.search(r"^(\d+) \+ \d+ mapped \(([\d.]+)%", text, flags=re.MULTILINE)
    properly_paired = re.search(r"^(\d+) \+ \d+ properly paired \(([\d.]+)%", text, flags=re.MULTILINE)
    duplicates = re.search(r"^(\d+) \+ \d+ duplicates", text, flags=re.MULTILINE)

    if total:
        metrics["total_reads"] = int(total.group(1))
    if mapped:
        metrics["mapped_reads"] = int(mapped.group(1))
        metrics["mapped_percent"] = float(mapped.group(2))
    if properly_paired:
        metrics["properly_paired_reads"] = int(properly_paired.group(1))
        metrics["properly_paired_percent"] = float(properly_paired.group(2))
    if duplicates:
        metrics["duplicate_reads"] = int(duplicates.group(1))
    return metrics


def parse_counts_table(path: Path) -> dict[str, int | str]:
    total = 0
    genes = 0
    with path.open("r", encoding="utf-8", errors="replace", newline="") as handle:
        for line in handle:
            if not line.strip() or line.startswith("#"):
                continue
            fields = line.rstrip("\n").split("\t")
            if fields[0] in {"Geneid", "gene_id", "gene"}:
                continue
            numeric_values = []
            for value in fields[1:]:
                try:
                    numeric_values.append(int(float(value)))
                except ValueError:
                    continue
            if numeric_values:
                genes += 1
                total += sum(numeric_values)
    return {"path": path.as_posix(), "genes": genes, "assigned_reads": total}


def parse_peak_file(path: Path) -> dict[str, int | str]:
    peak_count = 0
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if line.strip() and not line.startswith(("#", "track", "browser")):
                peak_count += 1
    return {"path": path.as_posix(), "peaks": peak_count}


def parse_matrix_summary(path: Path) -> dict[str, Any]:
    if path.suffix == ".json":
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {"path": path.as_posix()}
    return {"path": path.as_posix()}


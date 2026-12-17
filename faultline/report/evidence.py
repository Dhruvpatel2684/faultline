"""Read completed runs as separate observations. Never infer a score from a missing file."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..spec import TaskSpec, load_spec

Record = dict[str, Any]
MISSING = "—"
PENDING = "TBD (run: make eval AGENT=scripted)"


def percent(value: float | None) -> str:
    if value is None:
        return MISSING
    number = f"{value * 100:.2f}".removesuffix("0")
    return f"{number}%"


def interval(metrics: Record) -> str:
    bounds = metrics.get("ci95")
    if not bounds or len(bounds) != 2:
        return MISSING
    return f"{percent(bounds[0])} – {percent(bounds[1])}"


def read_record(path: Path) -> Record:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise ValueError(f"Invalid JSON in {path}") from error
    if not isinstance(data, dict):
        raise ValueError(f"Expected an object in {path}")
    return data


@dataclass(frozen=True)
class Run:
    summary: Record
    scope: str
    examples: dict[str, Record]

    @property
    def metrics(self) -> Record:
        stats: Record = self.summary["metrics"]
        return stats


@dataclass(frozen=True)
class Evidence:
    specs: list[TaskSpec]
    validation: dict[str, Record]
    audit: Record
    runs: list[Run]
    warnings: list[str]

    @property
    def gates(self) -> list[str]:
        names = (gate for task in self.validation.values() for gate in task.get("gates", {}))
        return list(dict.fromkeys(names))

    @property
    def task_names(self) -> list[str]:
        return sorted({spec.slug for spec in self.specs} | self.validation.keys())


def status(result: bool | None) -> str:
    if result is None:
        return MISSING
    return "PASS" if result else "FAIL"


def gate_row(data: Evidence, task: str) -> list[str]:
    record = data.validation.get(task, {})
    checks = record.get("gates", {})
    return [status(checks.get(name, {}).get("passed")) for name in data.gates] + [
        status(record.get("valid"))
    ]


def _scope(summary: Record, tasks: set[str]) -> str:
    if summary.get("demo"):
        return "Demo"
    slugs = set(summary.get("tasks", []))
    if not tasks or not slugs:
        return "Unspecified"
    if slugs == tasks:
        return "Full suite"
    return "Subset" if slugs < tasks else "Other suite"


def _examples(directory: Path) -> dict[str, Record]:
    """Take one example per category in deterministic path order, without opening trajectories."""
    examples: dict[str, Record] = {}
    for path in sorted(directory.glob("*/*/result.json")):
        result = read_record(path)
        if result.get("solved") is False:
            examples.setdefault(result.get("category") or "unclassified", result)
    return examples


def load(root: Path) -> Evidence:
    """Use the current task manifests only to label scope, never to combine past runs."""
    results = root / "results"
    specs = []
    warnings = []
    for path in sorted((root / "tasks").glob("*/task.toml")):
        try:
            specs.append(load_spec(path.parent))
        except ValueError:
            warnings.append(f"Invalid task manifest for {path.parent.name}. Check validation.")

    runs = []
    names = {spec.slug for spec in specs} if not warnings else set()
    for folder in sorted((results / "runs").glob("*"), reverse=True):
        if not folder.is_dir():
            continue
        path = folder / "summary.json"
        if not path.is_file():
            warnings.append(f"No summary for {folder.name}. Excluded from comparison.")
            continue
        summary = read_record(path)
        if not summary.get("metrics"):
            warnings.append(f"No metrics for {folder.name}. Excluded from comparison.")
            continue
        runs.append(Run(summary, _scope(summary, names), _examples(folder)))
    runs.sort(key=lambda run: (run.scope != "Full suite", run.scope == "Demo"))
    checks = results / "validation.json"
    validation = read_record(checks).get("tasks", {}) if checks.is_file() else {}
    audit = results / "judge_audit.json"
    return Evidence(
        specs, validation, read_record(audit) if audit.is_file() else {}, runs, warnings
    )

"""Reconstruct submitted scores and run summaries offline from the checked-in records."""

import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any

from faultline.grading import Grade
from faultline.integrity import task_identity
from faultline.metrics import summarize
from faultline.spec import load_spec


def require(condition: bool, path: Path, reason: str) -> None:
    if not condition:
        raise ValueError(f"{path}: {reason}")


def check_run(run: Path, valid: dict[str, Any]) -> None:
    summary = json.loads((run / "summary.json").read_text())
    records = []
    for path in sorted(run.glob("*/*/result.json")):
        row = json.loads(path.read_text())
        events = [
            json.loads(s) for s in path.with_name("trajectory.jsonl").read_text().splitlines()
        ]
        slug = path.parents[1].name
        require(
            (row["task"], row["attempt"], row["run_id"], row["agent"])
            == (slug, int(path.parent.name), run.name, summary["agent"]),
            path,
            "attempt ID",
        )
        require([s["step"] for s in events] == list(range(1, row["steps"] + 1)), path, "trajectory")
        require(row["seed"] == summary["seed"] + row["attempt"] - 1, path, "seed")
        if row["status"] == "ok":
            require(row["sha256_before"] == row["sha256_after"], path, "changed grader")
            grade = Grade(row["tests"], True)
            require(grade.reward == row["reward"] and grade.solved == row["solved"], path, "reward")
            if slug in valid and row["identity"] == valid[slug]["identity"]:
                for t, reference in zip(row["tests"], valid[slug]["tests"], strict=True):
                    require(
                        (t["name"], t["level"]) == (reference["name"], reference["level"]),
                        path,
                        "test manifest",
                    )
        records.append(row)
    require({r["task"] for r in records} == set(summary["tasks"]), run, "task set")
    require(len(records) == summary["attempts"] * len(summary["tasks"]), run, "attempt count")
    identities = {r["task"]: r["identity"] for r in records}
    require(
        all(identities[r["task"]] == r["identity"] for r in records), run, "mixed task versions"
    )
    suite = hashlib.sha256("".join(identities[t] for t in sorted(identities)).encode()).hexdigest()
    require(suite == summary["suite_hash"], run, "suite hash")
    require(summarize(records, summary["seed"]) == summary["metrics"], run, "aggregate metrics")
    failures = Counter(r["category"] or "unclassified" for r in records if not r["solved"])
    require(dict(failures) == summary["failures"], run, "failure counts")
    print(f"PASS {run.name} — {len(records)} attempts")


def main() -> None:
    checks = json.loads(Path("results/validation.json").read_text())
    require(checks["valid"], Path("results"), "invalid suite")
    for folder in sorted(Path("tasks").glob("*/task.toml")):
        spec = load_spec(folder.parent)
        task = checks["tasks"][spec.slug]
        require(
            task["valid"] and task["identity"] == task_identity(folder.parent),
            folder,
            "stale validation",
        )
        require(all(item["passed"] for item in task["gates"].values()), folder, "gate failure")
        require(
            Grade(task["nop"], True).reward == 0 and Grade(task["tests"], True).solved,
            folder,
            "controls",
        )
        require(task["repeats"] == [task["tests"]] * 3, folder, "divergent repeats")
        require(
            len(task["omissions"]) == spec.bug_count and all(task["omissions"].values()),
            folder,
            "necessity",
        )
        for run_id in spec.calibration.run_ids:
            require(
                (Path("results/runs") / run_id / spec.slug / "1/result.json").is_file(),
                folder,
                "missing calibration evidence",
            )
    print(f"PASS {len(checks['tasks'])} task identities, controls and omission witnesses")
    for run in sorted(Path("results/runs").iterdir()):
        if run.is_dir():
            check_run(run, checks["tasks"])


if __name__ == "__main__":
    main()

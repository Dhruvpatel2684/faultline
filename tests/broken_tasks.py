"""Prove each gate can reject a deliberately damaged, disposable ledger copy."""

import json
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from faultline.validate import GATES, validate_task

LEDGER = Path("tasks/ledger-rounding-drift")


def replace(path: Path, old: str, new: str) -> None:
    text = path.read_text()
    if old not in text:
        raise ValueError(f"stale mutation: {old}")
    path.write_text(text.replace(old, new, 1))


def damage(task: Path, gate: str) -> None:
    spec = task / "task.toml"
    files = task / "environment"
    app = files / "app"
    tests = task / "tests/test_outputs.py"
    solution = task / "solution"
    match gate:
        case "schema":
            replace(spec, "bug_count = 3", "bug_count = 0")
        case "build":
            replace(files / "Dockerfile", "@sha256:", "@unpinned:")
        case "nop":
            replace(tests, '"1.004", 301', '"1.00", 300')
        case "oracle":
            replace(solution / "patches/02-ties.json", "ROUND_HALF_UP", "ROUND_DOWN")
        case "determinism":
            # On the second clean invocation only, omit the tie-breaking change.
            replace(
                solution / "solve.sh",
                "set -eu",
                """set -eu
counter="$(dirname "$0")/../../runs"
echo run >> "$counter"
if [ "$(wc -l < "$counter")" -eq 2 ]; then set -- 02-ties; fi""",
            )
        case "necessity":
            replace(spec, "bug_count = 3", "bug_count = 4")
            patch = [{"file": "orders.py", "before": "bindery order", "after": "print shop order"}]
            (solution / "patches/04-unused.json").write_text(json.dumps(patch))
        case "isolation":
            (app / "tests").mkdir()
            (app / "tests/test_outputs.py").write_text("pass\n")
        case "alignment":
            replace(
                tests, "assert not result.stderr", 'assert result.stderr != "undocumented-output"'
            )
        case "collection":
            replace(spec, "expected_tests = 10", "expected_tests = 11")
        case "leak":
            (app / "hint.txt").write_text("solution")
        case _:
            raise ValueError(gate)


def probe(gate: str) -> str:
    with TemporaryDirectory() as tmp:
        task = Path(tmp) / LEDGER.name
        shutil.copytree(LEDGER, task)
        damage(task, gate)
        report = validate_task(task)
        result = report["gates"][gate]
        if result["passed"] or "blocked" in result["reason"] or report["valid"]:
            raise AssertionError((gate, report["gates"]))
        return f"REJECTED {gate}: {result['reason'].splitlines()[0]}"


if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=3) as pool:
        for line in pool.map(probe, GATES):
            print(line, flush=True)

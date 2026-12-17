"""Evaluate each quality gate against a pristine task and record the witnesses."""

import json
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from . import lint, sandbox
from .grading import Grade
from .integrity import Tampering, digest, task_identity
from .transfer import test_mount

GATES = (
    "schema",
    "build",
    "nop",
    "oracle",
    "determinism",
    "necessity",
    "isolation",
    "alignment",
    "collection",
    "leak",
)
Report = dict[str, Any]


def validate_task(folder: Path) -> Report:
    gates = {key: {"passed": False, "reason": "blocked by an earlier error"} for key in GATES}
    report: Report = {"gates": gates, "valid": False, "tests": [], "digest": ""}
    active = "schema"

    def record(name: str, passed: bool, reason: str) -> None:
        gates[name] = {"passed": passed, "reason": reason}

    try:
        spec = lint.schema(folder)
        report["digest"] = digest(folder)
        report["identity"] = task_identity(folder)
        record("schema", True, "valid contract and required files")
        for active, check in [("alignment", lint.alignment), ("leak", lint.leaks)]:
            flags = check(folder)
            record(active, not flags, ", ".join(flags) if flags else "no candidates")
        active = "build"
        images = sandbox.build(folder)
        record(active, True, "both pinned stages built")
        report["images"] = vars(images)
        with TemporaryDirectory() as tmp:
            clean = Path(tmp) / "clean"
            active = "isolation"
            with sandbox.agent_container(images.agent, spec) as name:
                isolated = sandbox.isolated(name)
                sandbox.verify_transfer(name, clean)
            with test_mount(folder / "tests", images.grader) as mount:
                active = "collection"
                collected = sandbox.grade(clean, spec, images.grader, mount, collect=True)
                record(
                    "isolation",
                    isolated and collected.readonly,
                    f"agent isolated={isolated}, live edit preserved, read-only test mount={collected.readonly}",
                )
                active = "collection"
                record(active, True, f"{len(collected.tests)} tests collected")
                active = "nop"
                nop = sandbox.grade(clean, spec, images.grader, mount)
                report["nop"] = nop.tests
                failed = {t["level"] for t in nop.tests if not t["passed"]}
                record(
                    active,
                    nop.reward == 0 and {"medium", "hard"} <= failed,
                    f"reward={nop.reward:.3f}, failed levels={','.join(sorted(failed))}",
                )

                def oracle(omit: str = "") -> Grade:
                    with TemporaryDirectory(dir=tmp) as staging:
                        app = Path(staging) / "app"
                        shutil.copytree(clean, app)
                        sandbox.apply_oracle(folder, app, omit)
                        return sandbox.grade(app, spec, images.grader, mount)

                active = "oracle"
                first = oracle()
                report["tests"] = first.tests
                record(
                    active, first.solved, f"reward={first.reward:.3f}, {len(first.failures)} failed"
                )
                active = "determinism"
                repeats = [first, oracle(), oracle()]
                report["repeats"] = [item.tests for item in repeats]
                stable = all(item.tests == first.tests for item in repeats)
                record(active, stable, "three identical outcome vectors" if stable else "FLAKY")
                active = "necessity"
                witnesses = {p.stem: oracle(p.stem).failures for p in lint.patches(folder)}
                report["omissions"] = witnesses
                record(
                    active,
                    all(witnesses.values()),
                    ", ".join(f"{k}: {len(v)} failed" for k, v in witnesses.items()),
                )
            if digest(folder) != report["digest"]:
                record("isolation", False, "trusted inputs changed during validation")
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        SyntaxError,
        subprocess.SubprocessError,
    ) as exc:
        detail = str(exc)
        if isinstance(exc, subprocess.CalledProcessError) and exc.stderr:
            detail = str(exc.stderr)[-400:]
        if isinstance(exc, Tampering):
            active = "isolation"
        elif "collected " in detail:
            active = "collection"
        record(active, False, detail)
    report["valid"] = all(g["passed"] for g in gates.values())
    return report


def validate(folders: list[Path], output: Path, workers: int = 2) -> bool:
    if not folders:
        raise ValueError("no tasks selected")
    with ThreadPoolExecutor(max_workers=workers) as pool:
        tasks = {}
        for folder, report in zip(folders, pool.map(validate_task, folders), strict=True):
            tasks[folder.name] = report
            print(folder.name)
            for gate, item in report["gates"].items():
                print(
                    f"  {'PASS' if item['passed'] else 'FAIL'} {gate:13} {item['reason']}",
                    flush=True,
                )
    print(f"{'Task':30} {'Passed':8} Status")
    for name, report in tasks.items():
        count = sum(item["passed"] for item in report["gates"].values())
        print(f"{name:30} {count:2}/{len(GATES)}    {'PASS' if report['valid'] else 'FAIL'}")
    ok = all(t["valid"] for t in tasks.values())
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps({"tasks": tasks, "valid": ok}, indent=2) + "\n")
    return ok

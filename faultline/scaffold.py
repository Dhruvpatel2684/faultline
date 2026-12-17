"""Create an intentionally unvalidated authoring draft without copying any exercise."""

import re
import shutil
from datetime import UTC, datetime
from pathlib import Path

from .spec import SLUG


def scaffold(tasks: Path, slug: str) -> Path:
    if not re.fullmatch(SLUG, slug) or len(slug) > 64:
        raise ValueError("use lowercase words separated by hyphens")
    task = tasks / slug
    if task.exists() or task.is_symlink():
        raise ValueError(f"already exists: {task}")
    base = tasks / "ledger-rounding-drift"
    for rel in ("environment/app", "tests", "solution/patches"):
        (task / rel).mkdir(parents=True)
    for name in (
        "environment/Dockerfile",
        "environment/grader.lock",
        "environment/.dockerignore",
        "tests/pytest.ini",
        "tests/run_tests.sh",
        "solution/solve.sh",
    ):
        shutil.copy2(base / name, task / name)
    (task / "task.toml").write_text(f'''slug = "{slug}"
title = "Draft"
domain = "Replace with your domain"
author = "Replace with your name"
created = {datetime.now(UTC).date()}
difficulty = "medium"
version = "0.1.0"
timeout_sec = 300
bug_count = 2
expected_tests = 8
tags = ["python"]

[limits]
cpu = 1.0
memory = "256m"
pids = 64

[calibration]
''')
    (task / "instruction.md").write_text(f"# {slug}\n\nDescribe the CLI under /app.\n")
    (task / "scripted.txt").write_text("ls -la\n")
    (task / "tests/test_outputs.py").write_text(
        '"""Write original weighted behavior checks here."""\n'
    )
    (task / "environment/app/main.py").write_text('"""Implement the ticket application here."""\n')
    (task / "environment/app/generate.py").write_text('"""Generate the seeded fixtures here."""\n')
    for name in ["01-first", "02-second"]:
        (task / f"solution/patches/{name}.json").write_text("[]\n")
    return task

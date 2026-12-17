"""Emit a single trusted test manifest and outcome record for the harness."""

import json
import os
import sys

import pytest

LEVELS = {"easy", "medium", "hard"}
levels: dict[str, str] = {}
outcomes: dict[str, bool] = {}


def pytest_collection_finish(session: pytest.Session) -> None:
    for item in session.items:
        marks = [m.name for m in item.iter_markers() if m.name in LEVELS]
        if len(marks) != 1:
            raise pytest.UsageError(f"expected one weight on {item.nodeid}")
        levels[item.nodeid] = marks[0]


def pytest_runtest_logreport(report: pytest.TestReport) -> None:
    if report.when == "call" or not report.passed:
        outcomes[report.nodeid] = report.passed


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    rows = [
        {"name": node, "level": level, "passed": outcomes.get(node)}
        for node, level in levels.items()
    ]
    readonly = bool(os.statvfs("/grade/tests").f_flag & os.ST_RDONLY)
    print("\nFAULTLINE=" + json.dumps({"readonly": readonly, "tests": rows}), file=sys.__stdout__)

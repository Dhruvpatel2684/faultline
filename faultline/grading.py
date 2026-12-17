"""Validate the trusted pytest record before computing a weighted reward."""

import json
from dataclasses import dataclass
from typing import Any

WEIGHTS = {"easy": 1, "medium": 2, "hard": 3}
Row = dict[str, Any]


@dataclass(frozen=True)
class Grade:
    tests: list[Row]
    readonly: bool

    @property
    def reward(self) -> float:
        points = sum(WEIGHTS[t["level"]] for t in self.tests if t["passed"])
        return points / sum(WEIGHTS[t["level"]] for t in self.tests)

    @property
    def solved(self) -> bool:
        return all(t["passed"] for t in self.tests)

    @property
    def failures(self) -> list[str]:
        return [str(t["name"]) for t in self.tests if not t["passed"]]


def parse_grade(output: str, code: int, expected: int, collect: bool = False) -> Grade:
    records = [
        line.removeprefix("FAULTLINE=")
        for line in output.splitlines()
        if line.startswith("FAULTLINE=")
    ]
    if code not in (0, 1) or len(records) != 1:
        raise ValueError(f"invalid pytest exit or record ({code}): {output[-500:]}")
    data = json.loads(records[0])
    rows = data["tests"]
    if len(rows) != expected or len({t["name"] for t in rows}) != expected or not rows:
        raise ValueError(f"collected {len(rows)} tests, expected {expected} unique tests")
    for row in rows:
        if row["level"] not in WEIGHTS or (not collect and type(row["passed"]) is not bool):
            raise ValueError("invalid marker or missing test outcome")
    grade = Grade(rows, data["readonly"] is True)
    if (code == 0) != (collect or grade.solved):
        raise ValueError("pytest exit disagrees with results")
    return grade

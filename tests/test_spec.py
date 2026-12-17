"""The schema rejects malformed tasks at load time."""

import tomllib
from pathlib import Path

import pytest
from pydantic import ValidationError

from faultline.spec import TaskSpec, load_spec

LEDGER = Path("tasks/ledger-rounding-drift")


def test_real_contract() -> None:
    spec = load_spec(LEDGER)
    assert spec.slug == LEDGER.name and spec.limits.cpu == 1.0
    assert spec.created.year == 2026


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("slug", "../a"),
        ("slug", "x_"),
        ("timeout_sec", True),
        ("timeout_sec", "60"),
        ("author", " "),
        ("tags", []),
        ("version", "1"),
        ("bug_count", 1),
        ("bug_count", 5),
        ("difficulty", "mixed"),
        ("expected_tests", 15),
        ("extra", "oops"),
        ("calibration", {"notes": "unsubstantiated"}),
    ],
)
def test_bad_contract(key: str, value: object) -> None:
    data = tomllib.loads((LEDGER / "task.toml").read_text())
    with pytest.raises(ValidationError):
        TaskSpec.model_validate({**data, key: value})


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("memory", "1g"),
        ("memory", "32m"),
        ("memory", "5000m"),
        ("cpu", 0),
        ("cpu", float("nan")),
        ("pids", 0),
        ("pids", 513),
    ],
)
def test_resource_bounds(field: str, value: object) -> None:
    data = tomllib.loads((LEDGER / "task.toml").read_text())
    data["limits"][field] = value
    with pytest.raises(ValidationError):
        TaskSpec.model_validate(data)


def test_mismatched_folder(tmp_path: Path) -> None:
    (tmp_path / "task.toml").write_bytes((LEDGER / "task.toml").read_bytes())
    with pytest.raises(ValueError, match="slug"):
        load_spec(tmp_path)

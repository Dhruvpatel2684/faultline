"""Verify the exact settings and error document returned for individual print jobs."""

import json
import os
import sys
from pathlib import Path
from typing import Any

import guest
import pytest

APP = Path(os.environ.get("FAULTLINE_APP", "/app")).resolve()


def _card(
    *,
    copies: int = 1,
    landscape: bool = False,
    columns: tuple[str, ...] = ("clay", "glaze"),
    enabled: bool = True,
    title: str = "Kiln card",
    swatches: tuple[str, ...] = ("stoneware",),
) -> dict[str, Any]:
    return {
        "layout": {"copies": copies, "landscape": landscape, "columns": list(columns)},
        "legend": {"enabled": enabled, "title": title, "swatches": list(swatches)},
    }


def _preview(
    job: dict[str, Any], expected: dict[str, Any], *, status: int = 0, **overrides: str
) -> None:
    env = {key: value for key, value in os.environ.items() if not key.startswith("KILN_")}
    result = guest.run(
        [sys.executable, "-I", str(APP / "main.py")],
        cwd=APP,
        input=json.dumps(job),
        env={**env, **overrides},
        encoding="utf-8",
        capture_output=True,
        check=False,
        timeout=5,
    )
    assert result.returncode == status, result.stderr
    document, other = (
        (result.stdout, result.stderr) if status == 0 else (result.stderr, result.stdout)
    )
    assert not other
    # JSON serialization distinguishes booleans from the integers 0 and 1.
    assert json.dumps(json.loads(document), sort_keys=True) == json.dumps(expected, sort_keys=True)


@pytest.mark.easy
def test_recipe_overrides_studio_count() -> None:
    _preview(
        {"recipe": {"layout": {"copies": 9}}, "studio": {"layout": {"copies": 4}}},
        _card(copies=9),
    )


@pytest.mark.easy
def test_clear_default_swatches() -> None:
    _preview({"studio": {"legend": {"swatches": []}}}, _card(swatches=()))


@pytest.mark.easy
def test_operator_hides_legend() -> None:
    _preview({}, _card(enabled=False), KILN_LEGEND="false")


@pytest.mark.medium
def test_leave_untouched_siblings_when_overriding() -> None:
    _preview(
        {
            "studio": {"legend": {"title": "Session", "enabled": True}, "layout": {"copies": 5}},
            "recipe": {"legend": {"enabled": False}},
        },
        _card(copies=5, enabled=False, title="Session"),
    )


@pytest.mark.medium
def test_recipe_selects_ordered_columns() -> None:
    _preview(
        {"recipe": {"layout": {"columns": ["shelf", "clay", "shelf"]}}},
        _card(columns=("shelf", "clay", "shelf")),
    )


@pytest.mark.medium
def test_operator_disables_landscape_but_preserves_text_and_count() -> None:
    _preview(
        {"recipe": {"layout": {"landscape": True}}},
        _card(title="  false  ", copies=8),
        KILN_LANDSCAPE="  fAlSe ",
        KILN_COPIES=" 008",
        KILN_TITLE="  false  ",
    )


@pytest.mark.medium
def test_reject_empty_boolean() -> None:
    _preview({}, {"invalid": "KILN_LEGEND"}, status=2, KILN_LEGEND="")


@pytest.mark.hard
def test_two_layers_of_selections_and_final_count() -> None:
    _preview(
        {
            "studio": {
                "layout": {"copies": 3, "columns": ["shelf"], "landscape": True},
                "legend": {"swatches": ["rust", "ice"], "title": "Studio"},
            },
            "recipe": {
                "layout": {"copies": 6, "columns": []},
                "legend": {"swatches": ["ice"], "title": ""},
            },
        },
        _card(copies=99, landscape=True, columns=(), swatches=("ice",), title=""),
        KILN_COPIES="99",
    )


@pytest.mark.hard
def test_false_recipe_flag_and_operator_switches() -> None:
    _preview(
        {
            "studio": {"legend": {"enabled": True}, "layout": {"landscape": True}},
            "recipe": {"legend": {"enabled": False, "title": "絵"}, "layout": {"landscape": False}},
        },
        _card(enabled=False, landscape=True, title="絵"),
        KILN_LANDSCAPE="TrUe",
        KILN_LEGEND="false",
        KILN_COLUMNS="ignored",
    )


@pytest.mark.hard
def test_invalid_operator_input_takes_priority_over_valid_layers() -> None:
    _preview(
        {
            "studio": {"layout": {"landscape": True, "copies": 5}},
            "recipe": {"layout": {"landscape": False, "copies": 3}},
        },
        {"invalid": "KILN_LANDSCAPE"},
        status=2,
        KILN_LANDSCAPE="0",
        KILN_COPIES="7",
        KILN_LEGEND="true",
    )

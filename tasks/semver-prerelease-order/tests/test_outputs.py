"""Exercise release filtering and the exact fallback sequence through the CLI."""

import json
import os
import sys
from pathlib import Path

import guest
import pytest

APP = Path(os.environ.get("FAULTLINE_APP", "/app")).resolve()


def _check(requirement: str, available: list[str], eligible: list[str]) -> None:
    request = {"requirement": requirement, "available": available}
    expected = {"selected": eligible[0] if eligible else None, "eligible": eligible}
    result = guest.run(
        [sys.executable, "-I", str(APP / "main.py")],
        cwd=APP,
        input=json.dumps(request),
        capture_output=True,
        encoding="utf-8",
        check=False,
        timeout=5,
    )
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    assert json.loads(result.stdout) == expected


@pytest.mark.easy
def test_candidate_numbers_over_nine() -> None:
    _check(
        "^1.2.0-rc.1",
        ["1.2.0-rc.2", "1.2.0-rc.10", "1.2.0-rc.3"],
        ["1.2.0-rc.10", "1.2.0-rc.3", "1.2.0-rc.2"],
    )


@pytest.mark.easy
def test_exact_pin_uses_the_first_mirror() -> None:
    _check(
        "=3.7.8+desk",
        ["3.7.8+east", "3.7.8+west", "3.7.9", "3.7.8-rc"],
        ["3.7.8+east", "3.7.8+west"],
    )


@pytest.mark.easy
def test_caret_before_major_one() -> None:
    _check("^0.8.4", ["0.8.6", "0.9.0", "0.8.3", "0.8.4"], ["0.8.6", "0.8.4"])


@pytest.mark.medium
def test_patch_only_family_can_be_empty() -> None:
    _check("^0.0.8", ["0.0.9", "0.0.7", "0.0.8-preview", "0.1.0"], [])


@pytest.mark.medium
def test_preview_lower_bound_and_stable_patch() -> None:
    _check(
        "~2.1.0-beta.9+local",
        ["2.1.0-beta.10", "2.1.0", "2.1.2-rc.1", "2.1.0-beta.8", "2.1.1", "2.2.0"],
        ["2.1.1", "2.1.0", "2.1.0-beta.10"],
    )


@pytest.mark.medium
def test_ascii_label_and_numeric_identifier_in_one_position() -> None:
    _check(
        "^1.4.2-0",
        ["1.4.2-3", "1.4.2-2a", "1.4.2-3.edge", "1.4.2-RC", "1.4.2-rc", "1.4.2--dev"],
        ["1.4.2-rc", "1.4.2-RC", "1.4.2-2a", "1.4.2--dev", "1.4.2-3.edge", "1.4.2-3"],
    )


@pytest.mark.medium
def test_ties_preserve_repetitions_across_a_minor_upgrade() -> None:
    _check(
        "^4.9.0",
        ["4.10.0+a", "4.9.1", "4.10.0+z", "4.10.1-rc", "4.9.1+3", "4.10.0+a", "5.0.0"],
        ["4.10.0+a", "4.10.0+z", "4.10.0+a", "4.9.1", "4.9.1+3"],
    )


@pytest.mark.hard
def test_arbitrary_length_numbers_and_longer_identifier_sequences() -> None:
    smaller = "5.1.0-test." + "9" * 25
    larger = "5.1.0-test.1" + "0" * 25
    _check(
        "~5.1.0-test",
        [smaller, larger, smaller + ".a", "5.1.0-test.00b", "5.1.0-test", "5.2.0"],
        ["5.1.0-test.00b", larger, smaller + ".a", smaller, "5.1.0-test"],
    )


@pytest.mark.hard
def test_initial_development_promotes_to_stable_only_on_same_core() -> None:
    _check(
        "^0.0.0-dev.2",
        ["0.0.0-dev.10", "0.0.1", "0.0.0", "0.0.0-dev.2+01", "0.0.0-dev.1", "0.1.0-rc.1"],
        ["0.0.0", "0.0.0-dev.10", "0.0.0-dev.2+01"],
    )


@pytest.mark.hard
def test_zero_minor_tilde_upgrade_with_preview_builds() -> None:
    _check(
        "~0.0.2-a.2",
        ["0.0.2-a.2+a", "0.0.2-a.12", "0.0.2-a.2+b", "0.0.2-a.2.1", "0.0.3", "0.1.0"],
        ["0.0.3", "0.0.2-a.12", "0.0.2-a.2.1", "0.0.2-a.2+a", "0.0.2-a.2+b"],
    )

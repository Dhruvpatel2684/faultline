"""Check render decisions, residual credit and exact integer retry times."""

import json
import os
import sys
from pathlib import Path

import guest
import pytest

APP = Path(os.environ.get("FAULTLINE_APP", "/app")).resolve()

# Elapsed milliseconds, wall clock offset from opening, cost, admitted, balance, wait.
Case = tuple[int, int, int, bool, int, int]


def _check(capacity: int, rate: int, *cases: Case) -> None:
    opened = 1_700_000_000_000
    jobs = []
    decisions = []
    for index, (elapsed, wall, cost, accepted, remaining, wait) in enumerate(cases):
        tile = f"block-{index}"
        jobs.append({"tile": tile, "cost": cost, "elapsed_ms": elapsed, "utc_ms": opened + wall})
        decisions.append(
            {"tile": tile, "accepted": accepted, "remaining": remaining, "wait_ms": wait}
        )
    request = {
        "capacity": capacity,
        "tokens_per_second": rate,
        "opened_at_ms": opened,
        "jobs": jobs,
    }
    expected = {"decisions": decisions}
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
    assert json.dumps(json.loads(result.stdout), sort_keys=True) == json.dumps(
        expected, sort_keys=True
    )


@pytest.mark.easy
def test_first_arrival_after_idle_time() -> None:
    _check(4, 3, (3000, 3000, 3, True, 1, 0))


@pytest.mark.easy
def test_half_second_earns_one_token() -> None:
    _check(
        2,
        2,
        (0, 0, 2, True, 0, 0),
        (500, 500, 1, True, 0, 0),
    )


@pytest.mark.easy
def test_wall_jump_during_simultaneous_requests() -> None:
    _check(
        4,
        1,
        (0, 0, 4, True, 0, 0),
        (0, 3000, 1, False, 0, 1000),
    )


@pytest.mark.medium
def test_refill_during_wall_clock_rollback() -> None:
    _check(
        4,
        1,
        (0, 0, 4, True, 0, 0),
        (1000, -60000, 1, True, 0, 0),
        (2000, -59000, 1, True, 0, 0),
    )


@pytest.mark.medium
def test_frequent_rejections_keep_fractional_credit() -> None:
    _check(
        5,
        3,
        (0, 0, 5, True, 0, 0),
        (99, 99, 1, False, 0, 235),
        (222, 222, 1, False, 0, 112),
        (333, 333, 1, False, 0, 1),
        (334, 334, 1, True, 0, 0),
    )


@pytest.mark.medium
def test_capacity_precedes_admission_for_a_burst() -> None:
    _check(
        3,
        2,
        (0, 0, 1, True, 2, 0),
        (1000, 1000, 3, True, 0, 0),
        (1000, 1000, 2, False, 0, 1000),
    )


@pytest.mark.medium
def test_denied_large_job_does_not_block_smaller_one() -> None:
    _check(
        6,
        4,
        (0, 0, 5, True, 1, 0),
        (375, 375, 3, False, 2, 125),
        (375, 375, 2, True, 0, 0),
        (500, 500, 1, True, 0, 0),
    )


@pytest.mark.hard
def test_submillisecond_wait_rounds_up_at_a_high_rate() -> None:
    _check(
        10000,
        9999,
        (0, 0, 10000, True, 0, 0),
        (1, 1, 10, False, 9, 1),
        (2, 2, 10, True, 9, 0),
        (2, 2, 10, False, 9, 1),
        (3, 3, 19, True, 0, 0),
    )


@pytest.mark.hard
def test_saturation_discards_fraction_before_exact_capacity_spend() -> None:
    _check(
        3,
        3,
        (0, 0, 2, True, 1, 0),
        (750, 750, 3, True, 0, 0),
        (1000, 1000, 1, False, 0, 84),
        (1084, 1084, 1, True, 0, 0),
    )


@pytest.mark.hard
def test_idle_saturation_followed_by_wandering_clock() -> None:
    _check(
        7,
        7,
        (0, 0, 7, True, 0, 0),
        (60000, 1000, 6, True, 1, 0),
        (60050, -5000, 2, False, 1, 93),
        (60143, -10, 2, True, 0, 0),
        (60143, 70000, 1, False, 0, 143),
        (60286, 0, 1, True, 0, 0),
    )

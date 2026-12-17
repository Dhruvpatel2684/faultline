"""Check planned openings across local calendar and offset boundaries."""

import json
import os
import sys
from pathlib import Path

import guest
import pytest

APP = Path(os.environ.get("FAULTLINE_APP", "/app")).resolve()


def _check(zone: str, schedule: str, after: str, until: str, *fires: str) -> None:
    request = {
        "job": "east",
        "time_zone": zone,
        "schedule": schedule,
        "after": after,
        "until": until,
    }
    expected = {"job": request["job"], "fires": list(fires)}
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
def test_date_or_sunday() -> None:
    _check(
        "UTC",
        "0 6 2 * 0",
        "2024-01-01T00:00Z",
        "2024-01-07T12:00Z",
        "2024-01-02T06:00Z",
        "2024-01-07T06:00Z",
    )


@pytest.mark.easy
def test_spring_gap_is_empty() -> None:
    _check("America/Toronto", "15 2 * * *", "2024-03-10T06:00Z", "2024-03-10T08:00Z")


@pytest.mark.easy
def test_both_occurrences_open_the_valve() -> None:
    _check(
        "America/Toronto",
        "35 1 * * *",
        "2024-11-03T04:00Z",
        "2024-11-03T07:00Z",
        "2024-11-03T05:35Z",
        "2024-11-03T06:35Z",
    )


@pytest.mark.medium
def test_absent_date_still_allows_thursday_in_local_february() -> None:
    _check(
        "Asia/Kolkata", "10 0 31 2 4", "2024-02-28T15:00Z", "2024-02-29T15:00Z", "2024-02-28T18:40Z"
    )


@pytest.mark.medium
def test_neighboring_hours_survive_the_gap() -> None:
    _check(
        "Europe/Berlin",
        "20 1,2,4 * * 7",
        "2024-03-30T23:00Z",
        "2024-03-31T03:00Z",
        "2024-03-31T00:20Z",
        "2024-03-31T02:20Z",
    )


@pytest.mark.medium
def test_window_starts_between_the_two_occurrences() -> None:
    _check(
        "America/Toronto",
        "15,45 1 3 * *",
        "2024-11-03T05:45Z",
        "2024-11-03T06:45Z",
        "2024-11-03T06:15Z",
        "2024-11-03T06:45Z",
    )


@pytest.mark.medium
def test_month_filter_and_overlapping_day_fields() -> None:
    _check(
        "UTC",
        "0 5 1,7 1 0,7",
        "2023-12-31T00:00Z",
        "2024-01-08T00:00Z",
        "2024-01-01T05:00Z",
        "2024-01-07T05:00Z",
    )


@pytest.mark.hard
def test_half_hour_gap_leaves_real_slots_and_the_following_day() -> None:
    _check(
        "Australia/Lord_Howe",
        "0,15,30 2 * * *",
        "2024-10-05T15:00Z",
        "2024-10-06T15:30Z",
        "2024-10-05T15:30Z",
        "2024-10-06T15:00Z",
        "2024-10-06T15:15Z",
        "2024-10-06T15:30Z",
    )


@pytest.mark.hard
def test_half_hour_fold_orders_interleaved_instants() -> None:
    _check(
        "Australia/Lord_Howe",
        "15,30,45 1 * * *",
        "2024-04-06T14:00Z",
        "2024-04-06T16:00Z",
        "2024-04-06T14:15Z",
        "2024-04-06T14:30Z",
        "2024-04-06T14:45Z",
        "2024-04-06T15:00Z",
        "2024-04-06T15:15Z",
    )


@pytest.mark.hard
def test_weekday_fold_followed_by_an_ordinary_calendar_date() -> None:
    _check(
        "Europe/Berlin",
        "0,30 2 28 10 0",
        "2024-10-26T21:00Z",
        "2024-10-28T02:00Z",
        "2024-10-27T00:00Z",
        "2024-10-27T00:30Z",
        "2024-10-27T01:00Z",
        "2024-10-27T01:30Z",
        "2024-10-28T01:00Z",
        "2024-10-28T01:30Z",
    )

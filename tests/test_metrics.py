"""Synthetic counts exercise the estimator, resampling unit and run integrity checks."""

from itertools import combinations
from math import inf, nan
from typing import Any

import pytest

from faultline.metrics import pass_at_k, summarize


def _attempt(task: str, index: int, reward: float = 0.0, **options: Any) -> dict[str, Any]:
    return {
        "task": task,
        "attempt": index,
        "domain": "text",
        "difficulty": "easy",
        "reward": reward,
        "solved": reward == 1,
        "status": "ok",
        "steps": 1,
        "wall_sec": 0.1,
        "tokens": 5,
        "cost_usd": 0.01,
        **options,
    }


def test_estimator_matches_exhaustive_sampling_without_replacement() -> None:
    for n in range(1, 8):
        for c in range(n + 1):
            for k in range(1, n + 1):
                subsets = list(combinations(range(n), k))
                hits = sum(any(i < c for i in group) for group in subsets)
                assert pass_at_k(n, c, k) == hits / len(subsets)


@pytest.mark.parametrize("counts", [(0, 0, 0), (2, -1, 1), (4, 5, 1), (4, 1, 0), (4, 1, 5)])
def test_estimator_rejects_impossible_samples(counts: tuple[int, int, int]) -> None:
    with pytest.raises(ValueError, match="pass@k"):
        pass_at_k(*counts)


def test_accuracy_and_intervals_use_whole_tasks() -> None:
    records = [
        _attempt("b", 1, 1.0, difficulty="hard", domain="math"),
        _attempt("a", 1, 0.0),
        _attempt("a", 2, 0.5),
        _attempt("b", 2, 0.5, difficulty="hard", domain="math"),
    ]
    result = summarize(records)
    assert result["tasks"] == 2
    assert result["attempts"] == 4
    assert result["k"] == 2
    assert result["pass_at_1"] == 0.25
    assert result["pass_at_k"] == 0.5
    assert result["mean_reward"] == 0.5
    # Sampling individual attempts would incorrectly permit endpoint means 0 and 1.
    assert result["ci95"] == [0.25, 0.75]
    easy = result["by_difficulty"]["easy"]
    assert easy["tasks"] == 1
    assert easy["attempts"] == 2
    assert easy["ci95"] == [0.25, 0.25]
    assert easy["pass_at_k"] == 0.0
    assert "by_domain" not in easy
    assert result["by_domain"]["math"] == result["by_difficulty"]["hard"]
    assert result["by_domain"]["math"]["pass_at_k"] == 1.0


def test_resource_and_failure_statistics_include_unsuccessful_attempts() -> None:
    records = [
        _attempt("a", 1, 1, steps=3, tokens=21, cost_usd=0.03, wall_sec=2.0),
        _attempt("a", 2, status="timeout", wall_sec=60, steps=4, tokens=10, cost_usd=0.02),
        _attempt("a", 3, status="tampering", cost_usd=0),
        _attempt("a", 4, status="crash", steps=0, tokens=0, wall_sec=0, cost_usd=0),
    ]
    result = summarize(records)
    assert result["pass_at_1"] == 0.25
    assert result["pass_at_k"] == 1.0
    assert result["mean_reward"] == 0.25
    assert result["rates"] == {"timeout": 0.25, "crash": 0.25, "tampering": 0.25}
    assert result["medians"] == {"steps": 2, "tokens": 7.5, "cost_usd": 0.01, "wall_sec": 1.05}


def test_unavailable_cost_does_not_lower_median() -> None:
    result = summarize([_attempt("a", 1), _attempt("a", 2, cost_usd=None)])
    assert result["medians"]["cost_usd"] is None
    assert result["ci95"] == [0.0, 0.0]


def test_bootstrap_is_reproducible_across_parallel_result_arrival_orders() -> None:
    records = [_attempt(str(i), 1, i / 10) for i in range(11)]
    result = summarize(records, seed=999)
    assert summarize(records[::-1], seed=999) == result
    low, high = result["ci95"]
    assert 0 < low < result["mean_reward"] < high < 1


@pytest.mark.parametrize(
    "records",
    [
        [],
        [_attempt("a", 1), _attempt("a", 1)],
        [_attempt("a", 1), _attempt("a", 3)],
        [_attempt("a", 1), _attempt("a", 2), _attempt("b", 1)],
        [_attempt("a", 1), _attempt("a", 2, difficulty="medium")],
        [_attempt("a", 1), _attempt("a", 2, domain="layout")],
        [_attempt("a", 1, agent="one"), _attempt("b", 1, agent="two")],
        [_attempt("a", 1, run_id="run-a"), _attempt("b", 1, run_id="run-b")],
    ],
)
def test_broken_grid_is_an_error(records: list[dict[str, Any]]) -> None:
    with pytest.raises(ValueError):
        summarize(records)


@pytest.mark.parametrize(
    "fields",
    [
        {"attempt": 0},
        {"reward": 1.01},
        {"reward": nan},
        {"wall_sec": inf},
        {"tokens": -1},
        {"steps": False},
        {"cost_usd": -0.001},
        {"solved": True},
        {"solved": "false"},
        {"reward": 0.5, "status": "crash"},
        {"status": "missing"},
    ],
)
def test_invalid_observations_fail_closed(fields: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        summarize([{**_attempt("a", 1), **fields}])

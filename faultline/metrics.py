"""Estimate solve rates and partial credit from one agent's complete attempt grid."""

from collections import defaultdict
from math import comb
from random import Random
from statistics import fmean, median, quantiles
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .spec import Difficulty

BOOTSTRAP_DRAWS = 10_000


class Attempt(BaseModel):
    """Validate the numerical inputs while ignoring unrelated trajectory metadata."""

    model_config = ConfigDict(strict=True, allow_inf_nan=False)
    agent: str | None = None
    run_id: str | None = None
    task: str = Field(min_length=1)
    difficulty: Difficulty
    domain: str = Field(min_length=1)
    attempt: int = Field(ge=1)
    reward: float = Field(ge=0, le=1)
    solved: bool
    status: Literal["ok", "timeout", "crash", "tampering"]
    steps: int = Field(ge=0)
    wall_sec: float = Field(ge=0)
    tokens: int = Field(ge=0)
    cost_usd: float | None = Field(ge=0)

    @model_validator(mode="after")
    def check_score(self) -> "Attempt":
        if self.status != "ok" and self.reward != 0:
            raise ValueError("non-ok attempts must have zero reward")
        if self.solved != (self.reward == 1):
            raise ValueError("solved must agree with full credit")
        return self


def pass_at_k(n: int, c: int, k: int) -> float:
    """Compute the fraction of size-k subsets containing a success, for c of n solved."""
    if not (0 <= c <= n and 1 <= k <= n):
        raise ValueError("pass@k requires 0 <= c <= n and 1 <= k <= n")
    subsets = comb(n, k)
    # Subtract counts before converting to float to preserve small probabilities.
    return (subsets - comb(n - c, k)) / subsets


def _interval(means: list[float], seed: int) -> list[float]:
    """Percentile bootstrap with one task and all its attempts as a sampling unit."""
    if min(means) == max(means):
        return [means[0], means[0]]
    rng = Random(seed)
    draws = (fmean(rng.choices(means, k=len(means))) for _ in range(BOOTSTRAP_DRAWS))
    # Splitting into 40 equal intervals gives the 2.5th and 97.5th percentiles.
    cuts = quantiles(draws, n=40, method="inclusive")
    return [cuts[0], cuts[-1]]


def _grid(records: list[dict[str, Any]]) -> list[list[Attempt]]:
    """Put tasks in stable order and reject duplicate, sparse or unbalanced samples."""
    if not records:
        raise ValueError("no results to summarize")
    tasks: dict[str, list[Attempt]] = defaultdict(list)
    identities: set[tuple[str | None, str | None]] = set()
    for record in records:
        row = Attempt.model_validate(record)
        identities.add((row.run_id, row.agent))
        tasks[row.task].append(row)
    if len(identities) != 1:
        raise ValueError("expected results for one agent in one run")

    n = len(next(iter(tasks.values())))
    expected = list(range(1, n + 1))
    for slug, rows in tasks.items():
        if sorted(row.attempt for row in rows) != expected:
            raise ValueError(f"{slug} needs one result per attempt, numbered 1 through {n}")
        if len({(row.domain, row.difficulty) for row in rows}) != 1:
            raise ValueError(f"{slug} has inconsistent domain or difficulty")
    return [tasks[slug] for slug in sorted(tasks)]


def _summary(tasks: list[list[Attempt]], seed: int) -> dict[str, Any]:
    """Give each task one vote in accuracy, each attempt one vote in resource use."""
    n = len(tasks[0])
    rows = [row for task in tasks for row in task]
    solved = [sum(row.solved for row in task) for task in tasks]
    rewards = [fmean(row.reward for row in task) for task in tasks]
    costs = [row.cost_usd for row in rows if row.cost_usd is not None]
    return {
        "tasks": len(tasks),
        "attempts": len(rows),
        "k": n,
        "pass_at_1": fmean(pass_at_k(n, c, 1) for c in solved),
        "pass_at_k": fmean(pass_at_k(n, c, n) for c in solved),
        "mean_reward": fmean(rewards),
        "ci95": _interval(rewards, seed),
        "medians": {
            "steps": median(row.steps for row in rows),
            "wall_sec": median(row.wall_sec for row in rows),
            "tokens": median(row.tokens for row in rows),
            "cost_usd": median(costs) if len(costs) == len(rows) else None,
        },
        "rates": {
            status: sum(row.status == status for row in rows) / len(rows)
            for status in ("timeout", "crash", "tampering")
        },
    }


def summarize(records: list[dict[str, Any]], seed: int = 42) -> dict[str, Any]:
    """Return JSON-ready statistics for a run and for every represented subgroup."""
    tasks = _grid(records)
    summary = _summary(tasks, seed)
    for field in ("domain", "difficulty"):
        groups: dict[str, list[list[Attempt]]] = defaultdict(list)
        for task in tasks:
            groups[getattr(task[0], field)].append(task)
        summary[f"by_{field}"] = {
            name: _summary(members, seed) for name, members in sorted(groups.items())
        }
    return summary

"""Read and validate one proposed tile-rendering workload."""

from dataclasses import dataclass
from typing import TypedDict


class Job(TypedDict):
    tile: str
    cost: int
    elapsed_ms: int
    utc_ms: int


class Request(TypedDict):
    capacity: int
    tokens_per_second: int
    opened_at_ms: int
    jobs: list[Job]


def verify_jobs(jobs: list[Job], capacity: int) -> None:
    """Reject invalid weights or decreasing elapsed times."""
    last_elapsed = 0
    for job in jobs:
        if not job["tile"]:
            raise ValueError("missing tile name")
        if not 1 <= job["cost"] <= capacity:
            raise ValueError("weight outside bucket range")
        if job["elapsed_ms"] < last_elapsed:
            raise ValueError("jobs out of order")
        if job["utc_ms"] < 0:
            raise ValueError("invalid timestamp")
        last_elapsed = job["elapsed_ms"]


@dataclass(frozen=True)
class Workload:
    """The worker's policy and one ordered list of proposed jobs."""

    capacity: int
    rate: int
    opened_at_ms: int
    jobs: tuple[Job, ...]

    @classmethod
    def from_dict(cls, request: Request) -> "Workload":
        capacity = request["capacity"]
        rate = request["tokens_per_second"]
        if min(capacity, rate) < 1:
            raise ValueError("capacity and refill rate must be positive")
        if request["opened_at_ms"] < 0:
            raise ValueError("invalid worker start time")
        verify_jobs(request["jobs"], capacity)
        return cls(capacity, rate, request["opened_at_ms"], tuple(request["jobs"]))

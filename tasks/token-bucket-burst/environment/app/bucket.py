"""Track the rendering credits available to one worker."""

from collections.abc import Iterator
from typing import TypedDict

from workload import Workload

MILLIS = 1000


class Decision(TypedDict):
    tile: str
    accepted: bool
    remaining: int
    wait_ms: int


class TokenBucket:
    """Store credit in thousandths of a token for the millisecond scheduler."""

    def __init__(self, capacity: int, rate: int) -> None:
        self.limit = capacity * MILLIS
        self.rate = rate
        self.balance = self.limit

    def advance(self, duration_ms: int) -> None:
        """Account for the time since the last admission request."""
        seconds = duration_ms // MILLIS
        earned = seconds * self.rate * MILLIS
        self.balance = min(self.limit, self.balance) + earned

    def request(self, tile: str, cost: int) -> Decision:
        """Spend a whole tile cost or report when to try again."""
        required = cost * MILLIS
        accepted = self.balance >= required
        wait = 0
        if accepted:
            self.balance -= required
        else:
            deficit = required - self.balance
            wait = (deficit + self.rate - 1) // self.rate
        return Decision(
            tile=tile,
            accepted=accepted,
            remaining=self.balance // MILLIS,
            wait_ms=wait,
        )


def admit(workload: Workload) -> Iterator[Decision]:
    """Open a bucket at worker startup and visit jobs in arrival order."""
    bucket = TokenBucket(workload.capacity, workload.rate)
    previous_ms = workload.opened_at_ms
    for job in workload.jobs:
        current_ms = job["utc_ms"]
        bucket.advance(max(0, current_ms - previous_ms))
        yield bucket.request(job["tile"], job["cost"])
        previous_ms = current_ms

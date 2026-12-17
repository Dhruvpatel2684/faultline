"""The small interface shared by interactive, model-driven and control agents."""

from dataclasses import dataclass
from math import isfinite
from time import monotonic
from typing import Protocol

from ..spec import TaskSpec


class ShellSession(Protocol):
    """Access to the ticket and runner-controlled commands inside the task."""

    instruction: str

    def exec(self, cmd: str, timeout: float) -> tuple[int, str, str]: ...


@dataclass(frozen=True)
class Budget:
    wall_sec: float
    max_steps: int = 30
    max_tokens: int = 16_000
    max_cost_usd: float = 1.0

    def __post_init__(self) -> None:
        if not isfinite(self.wall_sec) or self.wall_sec <= 0:
            raise ValueError("wall_sec must be positive and finite")
        if not isfinite(self.max_cost_usd) or self.max_cost_usd < 0:
            raise ValueError("max_cost_usd must be nonnegative and finite")
        if any(type(value) is not int or value < 0 for value in (self.max_steps, self.max_tokens)):
            raise ValueError("max_steps and max_tokens must be nonnegative integers")


@dataclass(frozen=True)
class AgentResult:
    tokens: int = 0
    cost_usd: float | None = 0.0
    stop_reason: str | None = None


class Agent(Protocol):
    name: str

    def run(self, task: TaskSpec, shell: ShellSession, budget: Budget) -> AgentResult: ...


def remaining(deadline: float) -> float:
    """Use a single monotonic deadline across requests, reading and command execution."""
    seconds = deadline - monotonic()
    if seconds <= 0:
        raise TimeoutError("agent wall time exhausted")
    return seconds

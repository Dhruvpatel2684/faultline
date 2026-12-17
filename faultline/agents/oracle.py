"""Trusted control with a runner-supplied operation for the reference changes."""

from collections.abc import Callable
from dataclasses import dataclass

from ..spec import TaskSpec
from .base import AgentResult, Budget, ShellSession


@dataclass
class Oracle:
    apply: Callable[[], None]
    name = "oracle"

    def run(self, task: TaskSpec, shell: ShellSession, budget: Budget) -> AgentResult:
        self.apply()
        return AgentResult()

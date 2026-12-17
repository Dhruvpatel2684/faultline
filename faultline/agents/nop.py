"""Control that measures how the untouched application performs."""

from ..spec import TaskSpec
from .base import AgentResult, Budget, ShellSession


class Nop:
    name = "nop"

    def run(self, task: TaskSpec, shell: ShellSession, budget: Budget) -> AgentResult:
        return AgentResult()

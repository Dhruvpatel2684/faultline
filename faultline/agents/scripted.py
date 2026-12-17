"""Replay shell commands in order, including recovery after nonzero exits."""

from dataclasses import dataclass
from time import monotonic

from ..spec import TaskSpec
from .base import AgentResult, Budget, ShellSession, remaining


@dataclass
class Scripted:
    commands: list[str]
    name = "scripted"

    def run(self, task: TaskSpec, shell: ShellSession, budget: Budget) -> AgentResult:
        deadline = monotonic() + budget.wall_sec
        for step, command in enumerate(self.commands):
            if step >= budget.max_steps:
                return AgentResult(stop_reason="step_budget")
            shell.exec(command, remaining(deadline))
        return AgentResult()

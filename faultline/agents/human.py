"""Let a person work through the same timed shell interface as the other agents."""

import select
import sys
from time import monotonic

from ..spec import TaskSpec
from .base import AgentResult, Budget, ShellSession, remaining


def _display(text: str) -> str:
    """Keep terminal control sequences from being interpreted in observations."""
    return "".join(ch if ch.isprintable() or ch in "\n\t" else repr(ch)[1:-1] for ch in text)


class Human:
    name = "human"

    def run(self, task: TaskSpec, shell: ShellSession, budget: Budget) -> AgentResult:
        deadline = monotonic() + budget.wall_sec
        print(_display(shell.instruction))
        print("Enter one shell command per line. Type :done to submit.")
        for _ in range(budget.max_steps):
            print("/app $ ", end="", flush=True)
            readable, _, _ = select.select([sys.stdin], [], [], remaining(deadline))
            if not readable:
                raise TimeoutError("timed out waiting for a command")
            line = sys.stdin.readline()
            if not line or line.strip() == ":done":
                return AgentResult()
            code, stdout, stderr = shell.exec(line.rstrip("\n"), remaining(deadline))
            print(_display(stdout), end="")
            print(_display(stderr), end="", file=sys.stderr)
            print(f"\nexit {code}")
        return AgentResult(stop_reason="step_budget")

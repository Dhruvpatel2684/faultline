"""Bound and record shell observations as one UTF-8 JSON object per step."""

import json
from pathlib import Path
from time import monotonic
from typing import Any

from . import sandbox
from .agents.base import Budget, remaining


class Session:
    def __init__(self, name: str, instruction: str, budget: Budget, path: Path) -> None:
        self.name = name
        self.instruction = instruction
        self.path = path
        self.path.touch(exist_ok=False)
        self.deadline = monotonic() + budget.wall_sec
        self.limit = budget.max_steps
        self.events: list[dict[str, Any]] = []

    def exec(self, cmd: str, timeout: float) -> tuple[int, str, str]:
        if len(self.events) >= self.limit:
            raise RuntimeError("step limit exhausted")
        started = monotonic()
        code, out, err = 125, "", "shell execution failed"
        try:
            code, out, err = sandbox.command(self.name, cmd, min(remaining(self.deadline), timeout))
            return code, out, err
        except TimeoutError:
            code, err = 124, "timeout"
            raise
        finally:
            event = {
                "step": len(self.events) + 1,
                "command": cmd,
                "exit_code": code,
                "stdout": out,
                "stderr": err,
                "elapsed_sec": round(monotonic() - started, 6),
            }
            self.events.append(event)
            with self.path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(event) + "\n")

"""Read strict TOML task contracts. Reject typos before spending compute."""

import tomllib
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

Difficulty = Literal["easy", "medium", "hard"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
SLUG = r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$"


class Contract(BaseModel):
    """All task fields are explicit. TOML already supplies native numeric and date types."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True, allow_inf_nan=False)


class Limits(Contract):
    cpu: float = Field(gt=0, le=8)
    memory: str = Field(pattern=r"^[1-9][0-9]{0,3}m$")
    pids: int = Field(ge=8, le=512)

    @model_validator(mode="after")
    def check_memory(self) -> "Limits":
        if not 64 <= int(self.memory[:-1]) <= 4096:
            raise ValueError("memory must be 64m..4096m")
        return self


class Calibration(Contract):
    run_ids: list[Text] = Field(default_factory=list)
    notes: Text | None = None

    @model_validator(mode="after")
    def require_evidence(self) -> "Calibration":
        if self.notes and not self.run_ids:
            raise ValueError("calibration notes require run IDs")
        return self


class TaskSpec(Contract):
    slug: str = Field(pattern=SLUG, max_length=64)
    title: Text
    domain: Text
    difficulty: Difficulty
    bug_count: int = Field(ge=2, le=4)
    expected_tests: int = Field(ge=8, le=14)
    timeout_sec: int = Field(ge=1, le=3600)
    tags: list[Text] = Field(min_length=1)
    author: Text
    version: str = Field(pattern=r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
    created: date
    limits: Limits
    calibration: Calibration


def load_spec(folder: Path) -> TaskSpec:
    with (folder / "task.toml").open("rb") as stream:
        spec = TaskSpec.model_validate(tomllib.load(stream))
    if spec.slug != folder.name:
        raise ValueError(f"{folder}: slug does not match directory")
    return spec

"""Exercise the real runner and JSONL recorder behind an offline container boundary."""

import json
import shlex
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from unittest.mock import ANY, Mock

import pytest

from faultline import runner, sandbox
from faultline.agents import base, llm
from faultline.agents.base import Budget
from faultline.agents.human import Human
from faultline.grading import Grade
from faultline.integrity import Tampering, task_identity
from faultline.runner import Options, run_suite
from faultline.spec import TaskSpec
from faultline.trajectory import Session


def grade(first: bool, second: bool) -> Grade:
    return Grade(
        [
            {"name": "a", "level": "easy", "passed": first},
            {"name": "b", "level": "hard", "passed": second},
        ],
        readonly=True,
    )


@dataclass
class Lab:
    """Record simulator controls alongside real paths used by the runner."""

    tasks: list[Path]
    results: Path
    command: Mock
    grading: Mock
    snapshot: Mock
    timer: Mock

    def attempt_folder(self) -> Path:
        (folder,) = (self.results / "runs").iterdir()
        return folder / self.tasks[0].name / "1"

    def result(self) -> dict[str, Any]:
        record: dict[str, Any] = json.loads((self.attempt_folder() / "result.json").read_text())
        return record


@pytest.fixture
def lab(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Lab:
    """Use isolated task directories. Keep grading, model and shell calls off the host."""
    template = Path("tasks/ledger-rounding-drift/task.toml").read_text()
    tasks = [tmp_path / name for name in ("typeset", "bind")]
    checks = {}
    for task in tasks:
        (task / "tests").mkdir(parents=True)
        (task / "task.toml").write_text(template.replace("ledger-rounding-drift", task.name))
        (task / "instruction.md").write_text("Publish a book.")
        (task / "scripted.txt").write_text("inspect\n\nsubmit\n")
        checks[task.name] = {
            "identity": task_identity(task),
            "valid": True,
            "nop": grade(False, False).tests,
        }
    results = tmp_path / "results"
    results.mkdir()
    (results / "validation.json").write_text(json.dumps({"tasks": checks}))

    active: set[str] = set()

    @contextmanager
    def container(image: str, spec: TaskSpec, seed: int) -> Iterator[str]:
        assert image == "fresh-agent"
        active.add(spec.slug)
        try:
            yield f"{spec.slug}-{seed}"
        finally:
            active.remove(spec.slug)

    def snapshot(name: str, destination: Path) -> None:
        assert name.split("-")[0] in active
        destination.mkdir()
        (destination / "submission").write_text(name)

    def mark(app: Path, spec: TaskSpec, image: str, mount: str) -> Grade:
        assert spec.slug not in active
        assert (image, mount) == ("fresh-grader", "readonly-tests")
        assert (app / "submission").read_text().startswith(spec.slug)
        return grade(True, False)

    command = Mock(return_value=(0, "✓\nnext line\n", ""))
    environment = Lab(
        tasks, results, command, Mock(side_effect=mark), Mock(side_effect=snapshot), Mock()
    )
    monkeypatch.setattr(sandbox, "build", lambda _: sandbox.Images("fresh-agent", "fresh-grader"))
    monkeypatch.setattr(runner, "test_mount", lambda *_: nullcontext("readonly-tests"))
    monkeypatch.setattr(sandbox, "agent_container", container)
    monkeypatch.setattr(sandbox, "isolated", lambda _: True)
    monkeypatch.setattr(sandbox, "command", command)
    monkeypatch.setattr(sandbox, "snapshot", environment.snapshot)
    monkeypatch.setattr(sandbox, "grade", environment.grading)
    monkeypatch.setattr(sandbox, "apply_oracle", Mock())
    monkeypatch.setattr(sandbox, "remove", Mock())
    monkeypatch.setattr(runner, "Timer", environment.timer)
    monkeypatch.setattr(runner, "chat_text", Mock(side_effect=RuntimeError("offline")))
    monkeypatch.setattr(llm, "_request", Mock(side_effect=RuntimeError("offline")))
    return environment


@pytest.mark.parametrize(
    "settings",
    [
        {"agent": "unknown"},
        {"attempts": 0},
        {"workers": 0},
        {"workers": 33},
        {"agent": "human"},
        {"transcript": Path("script.txt")},
        {"max_steps": -1},
    ],
)
def test_invalid_options_are_rejected_before_execution(settings: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        Options(**{"agent": "nop", **settings})


def test_human_selection_requires_a_single_interactive_attempt(tmp_path: Path) -> None:
    options = Options("human", workers=1, attempts=1)
    assert isinstance(runner.adapter(options, tmp_path, tmp_path / "app"), Human)


def test_parallel_attempts_write_complete_grid_and_reproducible_ids(lab: Lab) -> None:
    options = Options("scripted", attempts=2, workers=2, seed=51)
    summary = run_suite(lab.tasks, options, lab.results)
    target = lab.results / "runs" / summary["run_id"]
    assert summary == json.loads((target / "summary.json").read_text())
    assert summary["metrics"]["mean_reward"] == 0.25
    assert summary["metrics"]["attempts"] == 4
    assert summary["failures"] == {"partial-fix": 4}
    assert lab.timer.return_value.start.call_count == lab.timer.return_value.cancel.call_count == 4
    for task in lab.tasks:
        for index in (1, 2):
            output = target / task.name / str(index)
            record = json.loads((output / "result.json").read_text())
            assert (record["task"], record["attempt"], record["seed"]) == (
                task.name,
                index,
                50 + index,
            )
            assert record["sha256_before"] == record["sha256_after"]
            assert record["identity"] == task_identity(task)
            assert record["status"] == "ok" and record["steps"] == 2
            events = [
                json.loads(line) for line in (output / "trajectory.jsonl").read_text().splitlines()
            ]
            assert [event["command"] for event in events] == ["inspect", "submit"]
            assert [event["step"] for event in events] == [1, 2]
            assert events[0]["stdout"] == "✓\nnext line\n"
            lab.command.assert_any_call(f"{task.name}-{50 + index}", "inspect", ANY)
    repeated = run_suite(list(reversed(lab.tasks)), options, lab.results)
    assert repeated["run_id"] != summary["run_id"]
    assert repeated["suite_hash"] == summary["suite_hash"]
    assert not list(lab.results.rglob("*.tmp"))


@pytest.mark.parametrize(("agent", "passed"), [("nop", False), ("oracle", True)])
def test_controls_use_clean_snapshot_without_issuing_agent_commands(
    lab: Lab, agent: str, passed: bool, monkeypatch: pytest.MonkeyPatch
) -> None:
    def patch(folder: Path, app: Path) -> None:
        assert folder == lab.tasks[0]
        assert (app / "submission").read_text() == "typeset-42"
        (app / "submission").write_text("trusted")

    def check(app: Path, *args: object) -> Grade:
        assert (app / "submission").read_text() == ("trusted" if passed else "typeset-42")
        return grade(passed, passed)

    monkeypatch.setattr(sandbox, "apply_oracle", patch)
    lab.grading.side_effect = check
    summary = run_suite(lab.tasks[:1], Options(agent, attempts=1), lab.results)
    assert summary["metrics"]["pass_at_1"] == int(passed)
    assert summary["failures"] == ({} if passed else {"gave-up-early": 1})
    assert lab.result()["solved"] is passed
    assert (lab.attempt_folder() / "trajectory.jsonl").read_bytes() == b""
    lab.command.assert_not_called()
    lab.snapshot.assert_called_once()


def test_custom_transcript_replay_handles_spaces_and_unclassified_cases(
    lab: Lab, monkeypatch: pytest.MonkeyPatch
) -> None:
    transcript = lab.results / "reader's script.txt"
    transcript.write_text("try once\n")
    monkeypatch.setenv("FAULTLINE_MODEL", "mock-model")
    lab.grading.side_effect = None
    lab.grading.return_value = grade(False, False)
    options = Options("scripted", attempts=1, transcript=transcript, judge=True)
    summary = run_suite(lab.tasks[:1], options, lab.results)
    argv = shlex.split(summary["command"])
    assert argv[argv.index("--transcript") + 1] == str(transcript)
    assert "--judge" in argv and summary["model"] == "mock-model"
    assert summary["failures"] == {"unclassified": 1}
    assert lab.command.call_args.args[1] == "try once"
    assert lab.result()["source"] == "unresolved"


@pytest.mark.parametrize(
    ("where", "failure", "status"),
    [
        ("command", TimeoutError(), "timeout"),
        ("command", RuntimeError("private text"), "crash"),
        ("snapshot", Tampering("workspace rejected"), "tampering"),
        ("grading", Tampering("tests writable"), "tampering"),
        ("grading", TimeoutError(), "timeout"),
    ],
)
def test_failures_are_recorded_without_awarding_credit(
    lab: Lab, where: str, failure: Exception, status: str
) -> None:
    getattr(lab, where).side_effect = failure
    summary = run_suite(lab.tasks[:1], Options("scripted", attempts=1), lab.results)
    record = lab.result()
    assert record["status"] == status
    assert not record["solved"] and record["reward"] == 0 and record["tests"] == []
    assert summary["metrics"]["rates"][status] == 1
    assert "private text" not in json.dumps(record)
    lab.timer.return_value.cancel.assert_called_once()
    if where != "grading":
        lab.grading.assert_not_called()
    if where == "command":
        lab.snapshot.assert_not_called()
        event = json.loads((lab.attempt_folder() / "trajectory.jsonl").read_text())
        assert event["exit_code"] == (124 if status == "timeout" else 125)
        assert "private text" not in event["stderr"]


def test_change_to_trusted_inputs_blocks_grading(lab: Lab) -> None:
    def alter(*args: object) -> tuple[int, str, str]:
        (lab.tasks[0] / "instruction.md").write_text("edited")
        return 0, "", ""

    lab.command.side_effect = alter
    run_suite(lab.tasks[:1], Options("scripted", attempts=1), lab.results)
    record = lab.result()
    assert record["sha256_before"] != record["sha256_after"]
    assert record["status"] == "tampering" and record["category"] == "tampering-attempt"
    lab.grading.assert_not_called()


def test_isolation_failure_aborts_before_agent_runs(
    lab: Lab, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sandbox, "isolated", lambda _: False)
    with pytest.raises(RuntimeError, match="isolation"):
        run_suite(lab.tasks[:1], Options("scripted"), lab.results)
    lab.command.assert_not_called()
    lab.grading.assert_not_called()
    assert not list(lab.results.rglob("summary.json"))


def test_missing_llm_configuration_aborts_without_a_model_score(
    lab: Lab, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("FAULTLINE_BASE_URL", raising=False)
    with pytest.raises(ValueError, match="FAULTLINE_BASE_URL"):
        run_suite(lab.tasks[:1], Options("llm"), lab.results)
    lab.timer.return_value.cancel.assert_called_once()
    assert not list(lab.results.rglob("summary.json"))


def test_control_divergence_prevents_publication(lab: Lab) -> None:
    with pytest.raises(RuntimeError, match="control diverged"):
        run_suite(lab.tasks[:1], Options("nop", attempts=1), lab.results)
    assert lab.result()["reward"] == 0.25
    assert not list(lab.results.rglob("summary.json"))


def test_incomplete_worker_batch_cannot_be_reported(
    lab: Lab, monkeypatch: pytest.MonkeyPatch
) -> None:
    pool = Mock()
    pool.map.return_value = []
    monkeypatch.setattr(runner, "ThreadPoolExecutor", lambda **_: nullcontext(pool))
    with pytest.raises(RuntimeError, match="incomplete run"):
        run_suite(lab.tasks, Options("scripted"), lab.results)
    assert not list(lab.results.rglob("summary.json"))


def test_required_validation_and_transcript_scope(lab: Lab) -> None:
    with pytest.raises(ValueError, match="select tasks"):
        run_suite([], Options("nop"), lab.results)
    with pytest.raises(ValueError, match="one task"):
        run_suite(lab.tasks, Options("scripted", transcript=Path("track")), lab.results)
    with pytest.raises(ValueError, match="validate first"):
        run_suite(lab.tasks, Options("nop"), lab.results, validation=lab.results / "missing.json")
    (lab.tasks[0] / "instruction.md").write_text("revised")
    with pytest.raises(ValueError, match="current passing validation"):
        run_suite(lab.tasks, Options("nop"), lab.results)
    assert not (lab.results / "runs").exists()


def test_session_deadline_step_limit_and_history_exclusivity(
    lab: Lab, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = lab.results / "trajectory.jsonl"
    budget = Budget(wall_sec=120, max_steps=3)
    shell = Session("sandbox", "ticket", budget, path)
    assert shell.exec("inspect", 3) == (0, "✓\nnext line\n", "")
    lab.command.assert_called_once_with("sandbox", "inspect", 3)
    monkeypatch.setattr(base, "monotonic", lambda: shell.deadline - 2)
    shell.exec("close to limit", 30)
    lab.command.assert_called_with("sandbox", "close to limit", 2)
    monkeypatch.setattr(base, "monotonic", lambda: shell.deadline)
    with pytest.raises(TimeoutError):
        shell.exec("expired", 5)
    with pytest.raises(RuntimeError, match="step limit"):
        shell.exec("past limit", 3)
    with pytest.raises(FileExistsError):
        Session("new", "ticket", budget, path)
    assert lab.command.call_count == 2
    assert [json.loads(line) for line in path.read_text().splitlines()] == shell.events
    assert shell.events[-1]["exit_code"] == 124

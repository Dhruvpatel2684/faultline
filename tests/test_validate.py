"""Run the validation state machine against real task files and a Docker-free grader."""

import json
import shutil
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass, field
from pathlib import Path

import pytest

from faultline import lint, sandbox, validate
from faultline.grading import Grade
from faultline.integrity import digest, task_identity
from faultline.spec import TaskSpec

LEDGER = Path("tasks/ledger-rounding-drift")


@pytest.fixture
def task(tmp_path: Path) -> Path:
    return shutil.copytree(LEDGER, tmp_path / LEDGER.name)


def test_required_files_and_patch_count(task: Path) -> None:
    spec = lint.schema(task)
    assert len(lint.patches(task)) == spec.bug_count
    script = task / "solution/solve.sh"
    original = script.read_bytes()
    script.write_bytes(b"")
    with pytest.raises(ValueError, match="solve.sh"):
        lint.schema(task)
    script.write_bytes(original)
    lint.patches(task)[0].unlink()
    with pytest.raises(ValueError, match="patch per bug"):
        lint.schema(task)


def test_alignment_checks_only_asserted_literals_against_ticket_and_app(task: Path) -> None:
    app = task / "environment/app"
    (app / "words.txt").write_text("visible status", encoding="utf-8-sig")
    (app / "__pycache__").mkdir(exist_ok=True)
    (app / "__pycache__/module.pyc").write_bytes(b"\xff")
    (task / "instruction.md").write_text("Save in /app/receipts.")
    (task / "tests/test_outputs.py").write_text(
        'example = "test-only input"\n'
        'assert status == "visible status", "diagnostic"\n'
        'assert root == "/app/receipts"\n'
        'assert name in ("words.txt", " ")\n'
        'assert result.get("hidden-key") == "/unlisted"\n'
    )
    flags = lint.alignment(task)
    assert len(flags) == 2
    assert all("line 5" in flag for flag in flags)
    assert "hidden-key" in str(flags) and "/unlisted" in str(flags)


def test_leak_scan_checks_patch_content_and_word_boundaries(task: Path) -> None:
    patch = lint.patches(task)[0]
    patch.write_text(
        json.dumps(
            [
                {"before": "old amount", "after": "corrected amount"},
                {"before": "existing longer text", "after": "existing longer text"},
            ]
        )
    )
    (task / "environment/app/note").write_text(
        "existing longer text, prefix, suffix, FIXED, bugs, corrected amount"
    )
    assert set(lint.leaks(task)) == {"FIXED", "bugs", f"{patch.stem} replacement present"}


@dataclass
class Runtime:
    """Represent each oracle application with a marker on its own disposable tree."""

    task: Path
    fault: str = ""
    calls: list[str] = field(default_factory=list)
    running: bool = False

    @contextmanager
    def agent(self, image: str, spec: TaskSpec) -> Iterator[str]:
        self.running = True
        try:
            yield "agent"
        finally:
            self.running = False

    def snapshot(self, name: str, clean: Path) -> None:
        assert self.running
        shutil.copytree(self.task / "environment/app", clean)

    def apply(self, folder: Path, app: Path, omit: str) -> None:
        assert folder == self.task
        assert not (app / "variant").exists(), "prior oracle state leaked into the next run"
        (app / "variant").write_text(omit or "oracle")

    def grade(
        self, app: Path, spec: TaskSpec, image: str, mount: str, *, collect: bool = False
    ) -> Grade:
        assert not self.running
        assert image == "grader" and mount.endswith(":ro")
        marker = app / "variant"
        variant = marker.read_text() if marker.exists() else "nop"
        self.calls.append("collect" if collect else variant)
        if self.fault == "collection" and collect:
            raise ValueError("collected fewer tests than expected")
        if self.fault == "changed" and collect:
            (self.task / "instruction.md").write_text("edited during validation")
        levels = ("easy", "medium", "hard") if self.fault != "levels" else ("easy",)
        passed = set(range(spec.expected_tests))
        if variant == "nop":
            passed = {0} if self.fault == "nop" else set()
        elif variant == "oracle":
            if self.fault == "oracle" or (
                self.fault == "determinism" and self.calls.count("oracle") == 2
            ):
                passed.remove(0)
        elif self.fault != "necessity":
            passed.remove(0)
        rows = [
            {"name": f"case-{i}", "level": levels[i % len(levels)], "passed": i in passed}
            for i in range(spec.expected_tests)
        ]
        return Grade(rows, readonly=True)


@pytest.fixture
def runtime(task: Path, monkeypatch: pytest.MonkeyPatch) -> Runtime:
    fake = Runtime(task)
    monkeypatch.setattr(sandbox, "build", lambda _: sandbox.Images("agent", "grader"))
    monkeypatch.setattr(sandbox, "agent_container", fake.agent)
    monkeypatch.setattr(sandbox, "isolated", lambda _: fake.fault != "isolation")
    monkeypatch.setattr(sandbox, "verify_transfer", fake.snapshot)
    monkeypatch.setattr(sandbox, "apply_oracle", fake.apply)
    monkeypatch.setattr(sandbox, "grade", fake.grade)
    monkeypatch.setattr(validate, "test_mount", lambda *_: nullcontext("volume:/grade/tests:ro"))
    return fake


def test_collect_nop_repeats_and_omissions_are_independent(runtime: Runtime) -> None:
    report = validate.validate_task(runtime.task)
    assert report["valid"] and set(report["gates"]) == set(validate.GATES)
    assert report["digest"] == digest(runtime.task)
    assert report["identity"] == task_identity(runtime.task)
    assert report["images"] == {"agent": "agent", "grader": "grader"}
    names = [p.stem for p in lint.patches(runtime.task)]
    assert runtime.calls == ["collect", "nop", "oracle", "oracle", "oracle", *names]
    assert report["omissions"] == {name: ["case-0"] for name in names}
    assert report["repeats"] == [report["tests"]] * 3
    assert not any(t["passed"] for t in report["nop"])


@pytest.mark.parametrize(
    ("fault", "gate", "detail"),
    [
        ("nop", "nop", "reward="),
        ("levels", "nop", "easy"),
        ("oracle", "oracle", "failed"),
        ("determinism", "determinism", "FLAKY"),
        ("necessity", "necessity", "0 failed"),
        ("isolation", "isolation", "isolated=False"),
        ("changed", "isolation", "changed"),
        ("collection", "collection", "collected fewer"),
    ],
)
def test_failure_is_attributed_to_its_gate(
    runtime: Runtime, fault: str, gate: str, detail: str
) -> None:
    runtime.fault = fault
    report = validate.validate_task(runtime.task)
    assert not report["valid"]
    assert not report["gates"][gate]["passed"]
    assert detail in report["gates"][gate]["reason"]


def test_static_flags_remain_failures_after_a_clean_dynamic_run(runtime: Runtime) -> None:
    (runtime.task / "environment/app/hint").write_text("solution")
    (runtime.task / "tests/test_outputs.py").write_text('assert value == "hidden label"')
    report = validate.validate_task(runtime.task)
    assert not report["valid"]
    assert "hidden label" in report["gates"]["alignment"]["reason"]
    assert "solution" in report["gates"]["leak"]["reason"]
    assert report["gates"]["oracle"]["passed"]


def test_build_error_uses_bounded_stderr_and_blocks_dependent_checks(
    runtime: Runtime, monkeypatch: pytest.MonkeyPatch
) -> None:
    def rejected(folder: Path) -> None:
        raise subprocess.CalledProcessError(1, "build", stderr="x" * 600 + "invalid digest")

    monkeypatch.setattr(sandbox, "build", rejected)
    report = validate.validate_task(runtime.task)
    assert not report["valid"] and not runtime.calls
    reason = report["gates"]["build"]["reason"]
    assert len(reason) <= 400 and reason.endswith("invalid digest")
    assert not report["gates"]["nop"]["passed"]


def test_multitask_summary_records_failures_and_preserves_order(
    runtime: Runtime, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    output = tmp_path / "results" / "validation.json"
    with pytest.raises(ValueError, match="no tasks"):
        validate.validate([], output)
    assert not output.exists()
    assert validate.validate([runtime.task], output, workers=1)
    bad = tmp_path / "missing"
    assert not validate.validate([bad, runtime.task], output, workers=2)
    report = json.loads(output.read_text())
    assert not report["valid"] and list(report["tasks"]) == [bad.name, runtime.task.name]
    assert report["tasks"][runtime.task.name]["valid"]
    assert not report["tasks"][bad.name]["gates"]["schema"]["passed"]
    text = capsys.readouterr().out
    assert "PASS oracle" in text and "FAIL schema" in text

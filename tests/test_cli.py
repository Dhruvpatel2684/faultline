"""Exercise CLI parsing, templates, demo composition and live-export checks."""

import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

from faultline import cli, sandbox
from faultline.integrity import Tampering
from faultline.scaffold import scaffold
from faultline.spec import load_spec


def invoke(monkeypatch: pytest.MonkeyPatch, *args: str) -> int:
    monkeypatch.setattr(sys, "argv", ["faultline", *args])
    return cli.main()


def test_list(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    assert invoke(monkeypatch, "list") == 0
    assert "ledger-rounding-drift" in capsys.readouterr().out


@pytest.mark.parametrize(
    "args",
    [
        ("validate", "--all", "--workers", "0"),
        ("run", "--agent", "nop", "--tasks", "../x"),
        ("validate", "ledger-rounding-drift", "--all"),
        ("new-task", "../x"),
        ("run", "--agent", "nop", "--tasks", "ledger-rounding-drift,ledger-rounding-drift"),
    ],
)
def test_invalid_selection(args: tuple[str, ...], monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(SystemExit, match="2"):
        invoke(monkeypatch, *args)


def test_scaffold(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = Path("tasks/ledger-rounding-drift").resolve()
    tasks = tmp_path / "tasks"
    tasks.mkdir()
    (tasks / source.name).symlink_to(source, target_is_directory=True)
    monkeypatch.chdir(tmp_path)
    assert invoke(monkeypatch, "new-task", "signal-lamps") == 0
    draft = tasks / "signal-lamps"
    assert load_spec(draft).slug == draft.name
    assert "ledger" not in (draft / "instruction.md").read_text()
    assert (draft / "environment/Dockerfile").read_bytes() == (
        source / "environment/Dockerfile"
    ).read_bytes()
    with pytest.raises(ValueError, match="exists"):
        scaffold(tasks, draft.name)
    (tasks / "draft").mkdir()
    assert invoke(monkeypatch, "list") == 0


def test_workflows(monkeypatch: pytest.MonkeyPatch) -> None:
    checks, runner, report, opener = Mock(return_value=True), Mock(), Mock(), Mock()
    monkeypatch.setattr(cli, "validate", checks)
    monkeypatch.setattr(cli, "run_suite", runner)
    monkeypatch.setattr(cli, "build", report)
    monkeypatch.setattr(cli.webbrowser, "open", opener)
    monkeypatch.delenv("FAULTLINE_NO_OPEN", raising=False)
    monkeypatch.delenv("CI", raising=False)
    assert invoke(monkeypatch, "validate", "--all") == 0
    assert checks.call_args.args[1].name == "validation.json"
    assert invoke(monkeypatch, "run", "--agent", "nop", "--attempts", "2") == 0
    assert runner.call_args.args[1].attempts == 2
    assert invoke(monkeypatch, "report") == 0
    assert invoke(monkeypatch, "demo") == 0
    assert report.call_count == 2 and opener.call_count == 1
    assert [call.args[1].agent for call in runner.call_args_list] == ["nop", "nop", "oracle"]
    checks.return_value = False
    assert invoke(monkeypatch, "demo") == 1
    assert runner.call_count == 3


@pytest.mark.parametrize("preserved", [True, False])
def test_export_witness(preserved: bool, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    def edit(name: str, cmd: str, timeout: float) -> tuple[int, str, str]:
        marker = cmd.split()[-1]
        if preserved:
            (tmp_path / marker).write_text(marker)
        return 0, "", ""

    monkeypatch.setattr(sandbox, "command", edit)
    monkeypatch.setattr(sandbox, "snapshot", Mock())
    if preserved:
        sandbox.verify_transfer("worker", tmp_path)
        assert not list(tmp_path.iterdir())
    else:
        with pytest.raises(Tampering, match="missing"):
            sandbox.verify_transfer("worker", tmp_path)

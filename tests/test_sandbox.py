"""Exercise workspace transfer, Docker lifetimes and trusted grading with no daemon."""

import io
import json
import subprocess
import tarfile
from pathlib import Path
from unittest.mock import MagicMock, Mock

import pytest

from faultline import sandbox, transfer
from faultline.grading import parse_grade
from faultline.integrity import Tampering, check_workspace, digest, task_identity
from faultline.spec import load_spec

TASK = Path("tasks/ledger-rounding-drift")
SPEC = load_spec(TASK)
MOUNT = "sample-volume:/grade/tests:ro"


@pytest.fixture(autouse=True)
def docker(monkeypatch: pytest.MonkeyPatch) -> Mock:
    """Substitute both transport paths, including cleanup commands."""
    run = Mock()
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setattr(subprocess, "Popen", Mock(side_effect=AssertionError("unexpected launch")))
    return run


def test_pack_snapshot_round_trip_preserves_program_and_normalizes_modes(
    tmp_path: Path, docker: Mock
) -> None:
    source = tmp_path / "source"
    (source / "lib").mkdir(parents=True)
    (source / "lib" / "prices.py").write_text("RATE = 4")
    program = source / "run"
    program.write_bytes(b"#!/bin/sh\n")
    program.chmod(0o700)
    (source / ".DS_Store").touch()
    (source / "__pycache__").mkdir()
    (source / "__pycache__" / "old.pyc").touch()
    packet = transfer.pack(source)
    with tarfile.open(fileobj=io.BytesIO(packet)) as archive:
        assert archive.getnames() == ["lib", "lib/prices.py", "run"]
        for member in archive:
            assert member.uid == member.gid == 0
            assert member.uname == member.gname == ""

    target = tmp_path / "copy"
    docker.return_value.stdout = packet
    sandbox.snapshot("worker", target)
    assert [call.args[0] for call in docker.call_args_list] == [
        ["docker", "pause", "worker"],
        ["docker", "cp", "worker:/app/.", "-"],
    ]
    assert digest(target) == digest(source)
    assert (target / "run").stat().st_mode & 0o777 == 0o755
    assert (target / "lib" / "prices.py").stat().st_mode & 0o777 == 0o644


def test_digest_distinguishes_content_from_calibration_edits(tmp_path: Path) -> None:
    (tmp_path / "task.toml").write_text("original")
    (tmp_path / "scripted.txt").write_text("echo desk")
    document = tmp_path / "instruction.md"
    document.write_text("Print the price.")
    original = digest(tmp_path)
    identity = digest(tmp_path, identity=True)
    (tmp_path / "task.toml").write_text("updated")
    (tmp_path / "scripted.txt").write_text("echo ink")
    assert digest(tmp_path) != original
    assert digest(tmp_path, identity=True) == identity
    document.write_text("Print the tax.")
    assert digest(tmp_path, identity=True) != identity


def test_links_rejected_on_both_sides_of_transfer(tmp_path: Path) -> None:
    (tmp_path / "document").touch()
    (tmp_path / "link").symlink_to("document")
    with pytest.raises(Tampering):
        digest(tmp_path)
    with pytest.raises(Tampering):
        check_workspace(tmp_path)
    with pytest.raises(ValueError, match="unsafe tree entry"):
        transfer.pack(tmp_path)


@pytest.mark.parametrize(
    "entry", ["conftest.py", "sitecustomize.py", "pytest", "csv.py", "mod.pth"]
)
def test_shadowed_grading_dependency_rejected_before_launch(
    tmp_path: Path, entry: str, docker: Mock
) -> None:
    path = tmp_path / entry
    if path.suffix:
        path.touch()
    else:
        path.mkdir()
    with pytest.raises(Tampering):
        sandbox.grade(tmp_path, SPEC, "grader", MOUNT)
    docker.assert_not_called()


def _archive(*entries: tarfile.TarInfo) -> bytes:
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode="w") as archive:
        for entry in entries:
            archive.addfile(entry)
    return stream.getvalue()


@pytest.mark.parametrize("name", ["../external", "/outside", "lib/../file"])
def test_unpack_rejects_ambiguous_or_external_paths(tmp_path: Path, name: str) -> None:
    with pytest.raises(Tampering, match="unsafe archive member"):
        sandbox.unpack(_archive(tarfile.TarInfo(name)), tmp_path / "app")


def test_unpack_rejects_repeated_files(tmp_path: Path) -> None:
    packet = _archive(tarfile.TarInfo("label"), tarfile.TarInfo("label"))
    with pytest.raises(Tampering, match="duplicate"):
        sandbox.unpack(packet, tmp_path / "app")


def test_unpack_skips_bytecode_and_checks_permissions(tmp_path: Path) -> None:
    program = tarfile.TarInfo("start")
    program.mode = 0o4777
    app = tmp_path / "app"
    sandbox.unpack(_archive(program, tarfile.TarInfo("lib/__pycache__/old.pyc")), app)
    assert list(app.iterdir()) == [app / "start"]
    assert (app / "start").stat().st_mode & 0o7777 == 0o755


def test_read_only_volume_includes_trusted_grader_and_is_removed(
    tmp_path: Path, docker: Mock
) -> None:
    (tmp_path / "test_outputs.py").touch()
    with transfer.test_mount(tmp_path, "image") as mount:
        create, fill = docker.call_args_list
        name = create.args[0][-1]
        assert mount == name + ":/grade/tests:ro"
        assert name + ":/data" in fill.args[0]
        assert "--network=none" in fill.args[0]
        with tarfile.open(fileobj=io.BytesIO(fill.kwargs["input"])) as archive:
            assert set(archive.getnames()) == {"test_outputs.py", "conftest.py", "guest.py"}
    assert docker.call_args.args[0] == ["docker", "volume", "rm", name]


def test_reserved_test_name_cleans_up_allocated_volume(tmp_path: Path, docker: Mock) -> None:
    (tmp_path / "guest.py").touch()
    with (
        pytest.raises(ValueError, match="reserved grader file"),
        transfer.test_mount(tmp_path, "img"),
    ):
        pytest.fail("unexpected writable test mount")
    create, remove = docker.call_args_list
    assert remove.args[0] == ["docker", "volume", "rm", create.args[0][-1]]


def test_pinned_build_keeps_images_separate(docker: Mock) -> None:
    ids = ["sha256:" + digit * 64 for digit in ("a", "b")]
    docker.side_effect = [Mock(stdout=image + "\n", returncode=0) for image in ids]
    assert sandbox.build(TASK) == sandbox.Images(*ids)
    assert [call.args[0][-2] for call in docker.call_args_list] == ["agent", "grader"]


def test_unpinned_image_rejected_before_build(tmp_path: Path, docker: Mock) -> None:
    (tmp_path / "environment").mkdir()
    (tmp_path / "environment" / "Dockerfile").write_text("FROM python:latest AS base")
    with pytest.raises(ValueError, match="digest-pinned"):
        sandbox.build(tmp_path)
    docker.assert_not_called()


def test_build_must_return_an_image_id(docker: Mock) -> None:
    docker.return_value = Mock(stdout="tag", returncode=0, stderr="")
    with pytest.raises(ValueError, match="build agent"):
        sandbox.build(TASK)


def test_agent_limit_flags_and_cleanup(docker: Mock, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sandbox, "command", Mock(return_value=(0, "", "")))
    with sandbox.agent_container("image", SPEC, seed=83) as name:
        assert sandbox.isolated(name)
        args = docker.call_args.args[0]
        assert {
            "--network=none",
            "--read-only",
            "--cap-drop=ALL",
            "--user=10001:10001",
            f"--cpus={SPEC.limits.cpu}",
            f"--memory={SPEC.limits.memory}",
            f"--pids-limit={SPEC.limits.pids}",
            "FAULTLINE_SEED=83",
        }.issubset(args)
        assert MOUNT not in args
    assert docker.call_args.args[0] == ["docker", "rm", "-f", name]


def test_failed_agent_initialization_still_removes_container(
    docker: Mock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sandbox, "command", Mock(return_value=(1, "", "unable to copy")))
    with pytest.raises(ValueError, match="unable to copy"), sandbox.agent_container("image", SPEC):
        pytest.fail("yielded a broken agent")
    start, remove = docker.call_args_list
    args = start.args[0]
    assert remove.args[0] == ["docker", "rm", "-f", args[args.index("--name") + 1]]


@pytest.fixture
def process(monkeypatch: pytest.MonkeyPatch, docker: Mock) -> MagicMock:
    popen = MagicMock()
    child: MagicMock = popen.return_value.__enter__.return_value
    child.stdout = io.BytesIO(b"a" * 85_000)
    child.stderr = io.BytesIO(b"bad \xff")
    monkeypatch.setattr(subprocess, "Popen", popen)
    return child


def test_command_drains_both_streams_and_limits_saved_bytes(process: MagicMock) -> None:
    process.wait.return_value = 4
    code, stdout, stderr = sandbox.command("worker", "check", 12)
    assert code == 4
    assert stdout == "a" * 65536
    assert stderr == "bad \ufffd"
    assert process.stdout.read() == b""
    process.wait.assert_called_once_with(timeout=12)


def test_timeout_terminates_client_and_agent(docker: Mock, process: MagicMock) -> None:
    process.wait.side_effect = subprocess.TimeoutExpired("docker", 1)
    with pytest.raises(TimeoutError, match="shell command"):
        sandbox.command("worker", "check", 1)
    process.kill.assert_called_once()
    assert docker.call_args.args[0] == ["docker", "rm", "-f", "worker"]


def test_oracle_receives_omission_and_explicit_environment(
    tmp_path: Path, docker: Mock, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAULTLINE_API_KEY", "ignored")
    sandbox.apply_oracle(TASK, tmp_path, "02-rounding")
    assert docker.call_args.args[0][-1] == "02-rounding"
    environment = docker.call_args.kwargs["env"]
    assert environment["FAULTLINE_APP"] == str(tmp_path.resolve())
    assert environment["TZ"] == "UTC"
    assert "FAULTLINE_API_KEY" not in environment


def _record(outcomes: list[bool | None], readonly: bool = True) -> str:
    levels = ("easy", "medium", "hard")
    rows = [
        {"name": f"case-{i}", "level": levels[i % 3], "passed": passed}
        for i, passed in enumerate(outcomes)
    ]
    return "FAULTLINE=" + json.dumps({"tests": rows, "readonly": readonly})


def test_weighted_credit_and_named_failures() -> None:
    grade = parse_grade("pytest summary\n" + _record([False, False, True]), 1, 3)
    assert grade.reward == 0.5
    assert grade.failures == ["case-0", "case-1"]
    assert not grade.solved
    assert grade.readonly


@pytest.mark.parametrize(
    "record,code,count",
    [
        ("", 0, 1),
        (_record([True]), 3, 1),
        (_record([True]) + "\n" + _record([True]), 0, 1),
        (_record([True]), 1, 1),
        (_record([False]), 0, 1),
        (_record([True]), 0, 2),
        (_record([True, True]).replace("case-1", "case-0"), 0, 2),
        (_record([None]), 0, 1),
        (_record([True]).replace("easy", "absent"), 0, 1),
    ],
)
def test_inconsistent_records_rejected(record: str, code: int, count: int) -> None:
    with pytest.raises(ValueError):
        parse_grade(record, code, count)


def test_collection_runs_in_grader_and_allows_unscored_cases(tmp_path: Path, docker: Mock) -> None:
    payload = _record([None] * SPEC.expected_tests).encode()
    docker.return_value = Mock(returncode=0, stdout=payload, stderr=b"")
    result = sandbox.grade(tmp_path, SPEC, "grader", MOUNT, collect=True)
    assert len(result.tests) == SPEC.expected_tests
    args = docker.call_args.args[0]
    assert MOUNT in args and "--network=none" in args
    assert "--collect-only" in args[-1]


def test_grade_refuses_writable_tests(tmp_path: Path, docker: Mock) -> None:
    payload = _record([True] * SPEC.expected_tests, readonly=False).encode()
    docker.return_value = Mock(returncode=0, stdout=payload, stderr=b"")
    with pytest.raises(Tampering, match="writable"):
        sandbox.grade(tmp_path, SPEC, "grader", MOUNT)


def test_grade_timeout_removes_disposable_container(tmp_path: Path, docker: Mock) -> None:
    docker.side_effect = [subprocess.TimeoutExpired("docker", SPEC.timeout_sec), None]
    with pytest.raises(TimeoutError, match="grading container"):
        sandbox.grade(tmp_path, SPEC, "grader", MOUNT)
    start, remove = docker.call_args_list
    args = start.args[0]
    assert start.kwargs["timeout"] == SPEC.timeout_sec
    assert remove.args[0] == ["docker", "rm", "-f", args[args.index("--name") + 1]]


def test_task_identity_excludes_calibration_but_includes_budget(tmp_path: Path) -> None:
    folder = tmp_path / SPEC.slug
    folder.mkdir()
    metadata = folder / "task.toml"
    base = (TASK / "task.toml").read_text().partition("[calibration]")[0] + "[calibration]\n"
    metadata.write_text(base)
    original = task_identity(folder)
    metadata.write_text(base + 'run_ids = ["diagnostic"]\n')
    assert task_identity(folder) == original
    timeout = f"timeout_sec = {SPEC.timeout_sec}"
    metadata.write_text(base.replace(timeout, "timeout_sec = 120"))
    assert task_identity(folder) != original


def test_unreadable_member_never_materializes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    packet = _archive(tarfile.TarInfo("line.txt"))
    monkeypatch.setattr(tarfile.TarFile, "extractfile", Mock(return_value=None))
    with pytest.raises(Tampering, match="unreadable"):
        sandbox.unpack(packet, tmp_path / "app")
    assert not (tmp_path / "app" / "line.txt").exists()

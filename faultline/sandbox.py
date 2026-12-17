"""Run a disposable agent, freeze its workspace and grade in another container."""

import io
import os
import re
import subprocess
import tarfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from threading import Thread
from uuid import uuid4

from .grading import Grade, parse_grade
from .integrity import Tampering, check_workspace
from .spec import TaskSpec
from .transfer import pack

BASE = re.compile(r"^FROM [\w./:-]+@sha256:[a-f0-9]{64} AS base$", re.MULTILINE)
COMMON = [
    "--network=none",
    "--read-only",
    "--cap-drop=ALL",
    "--security-opt=no-new-privileges",
    "--tmpfs=/tmp:size=32m,nosuid,nodev",
    "--ulimit=nofile=256:256",
]


@dataclass(frozen=True)
class Images:
    agent: str
    grader: str


def build(folder: Path) -> Images:
    env = folder / "environment"
    dockerfile = (env / "Dockerfile").read_text()
    stages = [line for line in dockerfile.splitlines() if line.upper().startswith("FROM ")]
    if (
        not stages
        or not BASE.fullmatch(stages[0])
        or stages[1:] != ["FROM base AS grader", "FROM base AS agent"]
    ):
        raise ValueError("use a digest-pinned base and the two standard stages")
    ids = []
    for target in ["agent", "grader"]:
        result = subprocess.run(
            ["docker", "build", "-q", "--target", target, str(env)],
            capture_output=True,
            text=True,
            timeout=300,
        )
        image = result.stdout.strip()
        if result.returncode or not re.fullmatch(r"sha256:[0-9a-f]{64}", image):
            raise ValueError(f"build {target}: {result.stderr[-600:]}")
        ids.append(image)
    return Images(*ids)


def flags(spec: TaskSpec) -> list[str]:
    lim = spec.limits
    return [
        *COMMON,
        f"--cpus={lim.cpu}",
        f"--memory={lim.memory}",
        f"--memory-swap={lim.memory}",
        f"--pids-limit={lim.pids}",
    ]


def remove(name: str) -> None:
    subprocess.run(["docker", "rm", "-f", name], capture_output=True, timeout=20, check=False)


def command(name: str, cmd: str, timeout: float) -> tuple[int, str, str]:
    """Drain both pipes continuously, retaining a bounded prefix on each channel."""
    output = [bytearray(), bytearray()]

    def drain(index: int, stream: io.BufferedIOBase) -> None:
        while chunk := stream.read(16384):
            output[index].extend(chunk[: 65536 - len(output[index])])

    with subprocess.Popen(
        ["docker", "exec", name, "sh", "-c", cmd],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        stdin=subprocess.DEVNULL,
    ) as process:
        threads = [
            Thread(target=drain, args=(i, s), daemon=True)
            for i, s in enumerate((process.stdout, process.stderr))
        ]
        for reader in threads:
            reader.start()
        try:
            code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            process.kill()
            remove(name)
            raise TimeoutError("shell command timed out") from exc
        finally:
            for reader in threads:
                reader.join()
    return code, output[0].decode(errors="replace"), output[1].decode(errors="replace")


@contextmanager
def agent_container(image: str, spec: TaskSpec, seed: int = 42) -> Iterator[str]:
    name = "faultline-agent-" + uuid4().hex
    try:
        subprocess.run(
            [
                "docker",
                "run",
                "-d",
                "--rm",
                "--name",
                name,
                *flags(spec),
                "--mount",
                "type=volume,target=/app,volume-nocopy,volume-opt=type=tmpfs,volume-opt=device=tmpfs,"
                '"volume-opt=o=size=16m,uid=10001,gid=10001,mode=755,nosuid,nodev,nr_inodes=2048"',
                "-e",
                f"FAULTLINE_SEED={seed}",
                "--user=10001:10001",
                image,
                "sleep",
                "infinity",
            ],
            capture_output=True,
            check=True,
            timeout=30,
        )
        rc, _, err = command(name, "cp -R /seed/. /app/ && test -w /app", 15)
        if rc:
            raise ValueError(f"agent initialization: {err}")
        yield name
    finally:
        remove(name)


def isolated(name: str) -> bool:
    probe = """test "$(id -u)" = 10001 && test -w /app && test ! -w / &&
        test -z "$(find /app /seed /opt -name tests -o -name solution -o -name solve.sh -o -name test_outputs.py)" &&
        test ! -e /tests && test ! -e /solution && test ! -e /grade &&
        test -z "$(tail -n +2 /proc/net/route)"
    """
    return command(name, probe, 10)[0] == 0


def unpack(data: bytes, app: Path) -> None:
    """Never extract metadata, links, device nodes or paths outside the new tree."""
    app.mkdir()
    total = 0
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:") as archive:
        for index, entry in enumerate(archive):
            path = Path(entry.name)
            if (
                index >= 2048
                or path.is_absolute()
                or ".." in path.parts
                or not (entry.isfile() or entry.isdir())
            ):
                raise Tampering(f"unsafe archive member: {entry.name!r}")
            if "__pycache__" in path.parts:
                continue
            dest = app / path
            if entry.isdir():
                dest.mkdir(parents=True, exist_ok=True)
                continue
            total += entry.size
            if total > 16 * 1024 * 1024 or dest.exists():
                raise Tampering("oversized or duplicate archive member")
            dest.parent.mkdir(parents=True, exist_ok=True)
            source = archive.extractfile(entry)
            if source is None:
                raise Tampering("unreadable workspace file")
            dest.write_bytes(source.read())
            dest.chmod(0o755 if entry.mode & 0o111 else 0o644)
    check_workspace(app)


def snapshot(name: str, app: Path) -> None:
    """Freeze the agent before copying. The caller removes it before any grading."""
    subprocess.run(["docker", "pause", name], check=True, timeout=15, capture_output=True)
    data = subprocess.run(
        ["docker", "cp", name + ":/app/.", "-"], capture_output=True, check=True, timeout=30
    ).stdout
    unpack(data, app)


def verify_transfer(name: str, app: Path) -> None:
    """A visible edit must survive the same export used to score actual agents."""
    marker = ".faultline-" + uuid4().hex
    rc, _, _ = command(name, f"printf %s {marker} > {marker}", 10)
    snapshot(name, app)
    witness = app / marker
    if rc or not witness.is_file() or witness.read_text() != marker:
        raise Tampering("live workspace edit missing from snapshot")
    witness.unlink()


def apply_oracle(folder: Path, app: Path, omit: str = "") -> None:
    """Trusted repository script. Only call on clean, verifier-owned snapshots."""
    subprocess.run(
        ["sh", str(folder / "solution/solve.sh"), omit],
        env={
            "PATH": os.environ["PATH"],
            "FAULTLINE_APP": str(app.resolve()),
            "LC_ALL": "C",
            "TZ": "UTC",
        },
        check=True,
        capture_output=True,
        timeout=15,
    )


def grade(app: Path, spec: TaskSpec, image: str, mount: str, *, collect: bool = False) -> Grade:
    check_workspace(app)
    name = "faultline-grade-" + uuid4().hex
    args = [
        "docker",
        "run",
        "--rm",
        "--name",
        name,
        "-i",
        *flags(spec),
        "--cap-add=SETUID",
        "--cap-add=SETGID",
        "--cap-add=FOWNER",
        "--cap-add=DAC_OVERRIDE",
        "--tmpfs=/app:size=24m,mode=755",
        "-v",
        mount,
        image,
        "sh",
        "-ec",
        "tar -xf - -C /app; exec sh /grade/tests/run_tests.sh"
        + (" --collect-only" if collect else ""),
    ]
    try:
        result = subprocess.run(
            args, input=pack(app), capture_output=True, timeout=spec.timeout_sec
        )
    except subprocess.TimeoutExpired as exc:
        remove(name)
        raise TimeoutError("grading container timed out") from exc
    record = parse_grade(
        (result.stdout + result.stderr).decode(errors="replace"),
        result.returncode,
        spec.expected_tests,
        collect,
    )
    if not record.readonly:
        raise Tampering("tests volume is writable")
    return record

"""Transport task files using Docker volumes and streams, without host bind mounts."""

import io
import shutil
import subprocess
import tarfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4


def pack(folder: Path) -> bytes:
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w") as archive:
        for path in sorted(folder.rglob("*")):
            if "__pycache__" in path.parts or path.name == ".DS_Store":
                continue
            if path.is_symlink() or not (path.is_file() or path.is_dir()):
                raise ValueError(f"unsafe tree entry: {path}")
            item = archive.gettarinfo(str(path), str(path.relative_to(folder)))
            item.uid = item.gid = 0
            item.uname = item.gname = ""
            item.mode = 0o755 if path.is_dir() or item.mode & 0o111 else 0o644
            if path.is_file():
                with path.open("rb") as stream:
                    archive.addfile(item, stream)
            else:
                archive.addfile(item)
    return data.getvalue()


@contextmanager
def test_mount(tests: Path, image: str) -> Iterator[str]:
    name = "faultline-" + uuid4().hex
    subprocess.run(
        ["docker", "volume", "create", name], check=True, capture_output=True, timeout=20
    )
    try:
        subprocess.run(
            [
                "docker",
                "run",
                "--rm",
                "-i",
                "--network=none",
                "--read-only",
                "-v",
                name + ":/data",
                image,
                "tar",
                "-xf",
                "-",
                "-C",
                "/data",
            ],
            input=pack_tests(tests),
            check=True,
            timeout=30,
        )
        yield name + ":/grade/tests:ro"
    finally:
        subprocess.run(
            ["docker", "volume", "rm", name], check=True, capture_output=True, timeout=20
        )


def pack_tests(tests: Path) -> bytes:
    with TemporaryDirectory() as tmp:
        combined = Path(tmp) / "tests"
        shutil.copytree(tests, combined, symlinks=True)
        for name in ("guest.py", "conftest.py"):
            if (combined / name).exists():
                raise ValueError(f"reserved grader file: {name}")
            shutil.copyfile(Path(__file__).parent / "grader" / name, combined / name)
        return pack(combined)

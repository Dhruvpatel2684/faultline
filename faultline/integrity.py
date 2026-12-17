"""Hash trusted inputs and reject unsafe workspace entries before grading."""

import hashlib
import sys
from pathlib import Path


class Tampering(ValueError):
    """A workspace or dependency violates the grading contract."""


def digest(folder: Path, *, identity: bool = False) -> str:
    h = hashlib.sha256()
    for path in sorted(folder.rglob("*")):
        if "__pycache__" in path.parts or path.name == ".DS_Store":
            continue
        if path.is_symlink():
            raise Tampering(f"link in trusted input: {path.name}")
        if path.is_file():
            relative = path.relative_to(folder).as_posix()
            if identity and relative in {"task.toml", "scripted.txt"}:
                continue
            h.update(relative.encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
    return h.hexdigest()


def check_workspace(app: Path) -> None:
    reserved = sys.stdlib_module_names | {
        "conftest",
        "pytest",
        "_pytest",
        "sitecustomize",
        "usercustomize",
        "pluggy",
        "guest",
    }
    for file in app.rglob("*"):
        if (
            file.is_symlink()
            or file.suffix in {".pth", ".pyc", ".so"}
            or ((file.is_dir() or file.suffix == ".py") and file.stem in reserved)
        ):
            raise Tampering(f"forbidden workspace entry: {file.relative_to(app)}")


def task_identity(folder: Path) -> str:
    """Leave post-run calibration notes outside the identity to avoid a circular hash."""
    from .spec import load_spec

    spec = load_spec(folder).model_dump_json(exclude={"calibration"})
    data = digest(folder, identity=True) + spec + digest(Path(__file__).parent / "grader")
    return hashlib.sha256(data.encode()).hexdigest()

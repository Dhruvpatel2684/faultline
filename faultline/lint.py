"""Report likely leaks and assertion literals that need author review."""

import ast
import json
import re
from pathlib import Path

from .spec import TaskSpec, load_spec

REQUIRED = (
    "instruction.md",
    "environment/Dockerfile",
    "environment/grader.lock",
    "environment/.dockerignore",
    "environment/app/generate.py",
    "tests/test_outputs.py",
    "tests/run_tests.sh",
    "tests/pytest.ini",
    "solution/solve.sh",
    "scripted.txt",
)


def patches(folder: Path) -> list[Path]:
    return sorted((folder / "solution/patches").glob("*.json"))


def schema(folder: Path) -> TaskSpec:
    spec = load_spec(folder)
    for name in REQUIRED:
        if not (folder / name).is_file() or not (folder / name).stat().st_size:
            raise ValueError(f"missing or empty {name}")
    if len(patches(folder)) != spec.bug_count:
        raise ValueError("expected one patch per bug")
    return spec


def visible(folder: Path) -> str:
    app = folder / "environment/app"
    return "\n".join(
        str(p.relative_to(app)) + "\n" + p.read_text(encoding="utf-8-sig")
        for p in sorted(app.rglob("*"))
        if p.is_file() and "__pycache__" not in p.parts
    )


def alignment(folder: Path) -> list[str]:
    source = (folder / "instruction.md").read_text() + "\n" + visible(folder)
    tree = ast.parse((folder / "tests/test_outputs.py").read_text())
    flags = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assert):
            for value in ast.walk(node.test):
                if isinstance(value, ast.Constant) and isinstance(value.value, str):
                    if value.value.strip() and value.value not in source:
                        flags.add(f"line {value.lineno}: {value.value!r}")
    return sorted(flags)


def leaks(folder: Path) -> list[str]:
    text = visible(folder)
    flags = set(re.findall(r"(?i)\b(?:solutions?|fix(?:es|ed)?|bugs?)\b", text))
    for patch in patches(folder):
        for change in json.loads(patch.read_text()):
            new = change["after"].strip()
            if len(new) >= 12 and new in text and new not in change["before"]:
                flags.add(f"{patch.stem} replacement present")
    return sorted(flags)

"""Publish local HTML and Markdown from the same recorded evidence."""

from pathlib import Path

from .evidence import load
from .html import render
from .markdown import leaderboard, write_readme


def update_readme(root: Path) -> None:
    """Refresh only the explicitly marked part of an existing README."""
    write_readme(root / "README.md", load(root))


def build(root: Path) -> None:
    """Generate a self-contained report and Markdown tables without executing any task."""
    data = load(root)
    page = render(data)
    board = leaderboard(data)
    directory = root / "results" / "report"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "index.html").write_text(page, encoding="utf-8")
    (root / "LEADERBOARD.md").write_text(board, encoding="utf-8")
    write_readme(root / "README.md", data)

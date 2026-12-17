"""Command line workflows for a Faultline checkout."""

import argparse
import os
import subprocess
import webbrowser
from pathlib import Path

from .report.build import build
from .runner import AGENTS, Options, run_suite
from .scaffold import scaffold
from .spec import load_spec
from .validate import validate


def select(value: str) -> list[Path]:
    available = {
        p.name: p
        for p in sorted(Path("tasks").iterdir())
        if p.is_dir() and not p.name.startswith(".")
    }
    names = list(available) if value == "all" else value.split(",")
    if not names or len(names) != len(set(names)) or any(n not in available for n in names):
        raise ValueError("select existing task slugs once each, or use all")
    return [available[n] for n in names]


def demo() -> int:
    tasks = select("ledger-rounding-drift,csv-ingest-quoting")
    validation = Path("results/demo-validation.json")
    if not validate(tasks, validation):
        return 1
    for agent in ("nop", "oracle"):
        run_suite(tasks, Options(agent, attempts=1, demo=True), validation=validation)
    build(Path.cwd())
    page = Path("results/report/index.html").resolve()
    print(page.as_uri())
    if not (os.getenv("CI") or os.getenv("FAULTLINE_NO_OPEN")):
        webbrowser.open(page.as_uri())
    return 0


def parser() -> argparse.ArgumentParser:
    cli = argparse.ArgumentParser(prog="faultline", description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="list available tasks")
    check = sub.add_parser("validate", help="run the quality gates")
    group = check.add_mutually_exclusive_group(required=True)
    group.add_argument("slug", nargs="?")
    group.add_argument("--all", action="store_true")
    check.add_argument("--workers", type=int, default=4)
    run = sub.add_parser("run", help="evaluate an agent on validated tasks")
    run.add_argument("--agent", choices=AGENTS, required=True)
    run.add_argument("--tasks", default="all", help="all or comma-separated task slugs")
    run.add_argument("--attempts", type=int, default=3)
    run.add_argument("--seed", type=int, default=42)
    run.add_argument("--workers", type=int, default=2)
    run.add_argument("--max-steps", type=int, default=30)
    run.add_argument("--max-tokens", type=int, default=16000)
    run.add_argument("--max-cost-usd", type=float, default=1.0)
    run.add_argument("--transcript", type=Path, help="one command per line for one scripted task")
    run.add_argument(
        "--judge", action="store_true", help="send unresolved cases to the configured model"
    )
    sub.add_parser("report", help="render existing evidence")
    sub.add_parser("demo", help="run two tasks and open the report")
    sub.add_parser("new-task", help="create a draft task").add_argument("slug")
    return cli


def main() -> int:
    cli = parser()
    args = cli.parse_args()
    try:
        if args.command == "list":
            for folder in select("all"):
                if not (folder / "task.toml").is_file():
                    print(folder.name, "missing task.toml")
                    continue
                task = load_spec(folder)
                print(f"{task.slug:30} {task.difficulty:7} {task.domain}")
        elif args.command == "validate":
            if not 1 <= args.workers <= 32:
                raise ValueError("use 1..32 workers")
            folders = select("all" if args.all else args.slug)
            path = Path(
                "results/validation.json"
                if args.all
                else f"results/validation-{folders[0].name}.json"
            )
            return int(not validate(folders, path, args.workers))
        elif args.command == "run":
            settings = vars(args).copy()
            settings.pop("command")
            folders = select(settings.pop("tasks"))
            single = Path(f"results/validation-{folders[0].name}.json")
            full = Path("results/validation.json")
            use_single = (
                len(folders) == 1
                and single.is_file()
                and (not full.is_file() or single.stat().st_mtime_ns > full.stat().st_mtime_ns)
            )
            run_suite(folders, Options(**settings), validation=single if use_single else None)
        elif args.command == "demo":
            return demo()
        elif args.command == "new-task":
            print(scaffold(Path("tasks"), args.slug))
        else:
            build(Path.cwd())
            print("Wrote results/report/index.html and LEADERBOARD.md")
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as exc:
        cli.error(str(exc))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

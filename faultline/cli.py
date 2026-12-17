"""Command line for working with a Faultline checkout."""

import argparse
from pathlib import Path

from .spec import load_spec


def main() -> int:
    parser = argparse.ArgumentParser(prog="faultline")
    parser.add_argument(
        "command", choices=["list", "validate", "run", "report", "new-task", "demo"]
    )
    args, rest = parser.parse_known_args()
    if args.command == "validate":
        from .validate import validate

        if len(rest) != 1:
            parser.error("select a task or --all")
        folders = sorted(
            p
            for p in Path("tasks").iterdir()
            if p.is_dir() and (rest[0] == "--all" or rest[0] == p.name)
        )
        if not folders:
            parser.error("unknown task")
        return int(not validate(folders, Path("results/validation.json"), 4))
    if args.command != "list":
        parser.error(f"{args.command} is reserved for a later phase")
    if rest:
        parser.error("list takes no arguments")
    for folder in sorted(Path("tasks").iterdir()):
        if folder.is_dir():
            if not (folder / "task.toml").is_file():
                print(folder.name, "missing task.toml")
                continue
            task = load_spec(folder)
            print(task.slug, task.difficulty, task.domain, sep="\t")
    return 0

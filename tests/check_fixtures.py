"""Regenerate trusted task data in scratch space and compare every source byte."""

import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from faultline.integrity import digest


def main() -> None:
    for src in sorted(Path("tasks").glob("*/environment/app")):
        with TemporaryDirectory() as tmp:
            app = shutil.copytree(src, Path(tmp) / "app")
            subprocess.run(
                [sys.executable, "-I", "-B", "generate.py"], cwd=app, check=True, timeout=15
            )
            if digest(app) != digest(src):
                raise ValueError(f"regeneration changed {src}")
            print(f"PASS {src.parents[1].name}")


if __name__ == "__main__":
    main()

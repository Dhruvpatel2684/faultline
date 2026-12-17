"""Exercise only the trusted ledger sources at the first checkpoint."""

import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from faultline.transfer import pack, test_mount

TASK = Path("tasks/ledger-rounding-drift").resolve()
FLAGS = [
    "--rm",
    "--network=none",
    "--read-only",
    "--cpus=1",
    "--memory=256m",
    "--pids-limit=64",
    "--security-opt=no-new-privileges",
    "--tmpfs=/tmp:size=16m",
]


def main() -> None:
    for stage in ("agent", "grader"):
        subprocess.run(
            [
                "docker",
                "build",
                "-q",
                "--target",
                stage,
                "-t",
                f"faultline-smoke:{stage}",
                str(TASK / "environment"),
            ],
            check=True,
        )
    subprocess.run(
        [
            "docker",
            "run",
            *FLAGS,
            "faultline-smoke:agent",
            "sh",
            "-ec",
            "id; python -I post.py < sample.json",
        ],
        check=True,
    )
    with (
        TemporaryDirectory() as temp,
        test_mount(TASK / "tests", "faultline-smoke:grader") as mount,
    ):
        app = Path(temp).resolve() / "app"
        shutil.copytree(TASK / "environment/app", app)
        for name, expected in [("nop", 1), ("oracle", 0)]:
            if name == "oracle":
                subprocess.run(
                    ["sh", str(TASK / "solution/solve.sh")],
                    env={**os.environ, "FAULTLINE_APP": str(app)},
                    check=True,
                )
            print(name, flush=True)
            status = subprocess.run(
                [
                    "docker",
                    "run",
                    *FLAGS,
                    "-i",
                    "--tmpfs=/app:size=16m,mode=755",
                    "-v",
                    mount,
                    "faultline-smoke:grader",
                    "sh",
                    "-ec",
                    "tar -xf - -C /app; exec sh /grade/tests/run_tests.sh",
                ],
                input=pack(app),
                timeout=45,
                check=False,
            )
            if status.returncode != expected:
                raise SystemExit(f"{name} returned {status.returncode}, expected {expected}")


if __name__ == "__main__":
    main()

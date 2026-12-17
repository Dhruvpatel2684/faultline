"""Run a submitted program with no access to the privileged pytest directory."""

import os
import subprocess
from pathlib import Path
from typing import Any

GUEST = 10001


def writable(directory: Path) -> None:
    """Share only an isolated scratch directory created by the test."""
    if os.getuid() == 0:
        directory.chmod(0o777)


def run(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[Any]:
    if os.getuid() == 0:
        kwargs.update(user=GUEST, group=GUEST, extra_groups=[])
    return subprocess.run(args, **kwargs)

"""Run a short end-to-end check of the isolation boundary on trusted fixtures."""

import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from faultline import sandbox
from faultline.integrity import Tampering
from faultline.spec import load_spec
from faultline.transfer import test_mount

TASK = Path("tasks/ledger-rounding-drift")


def main() -> None:
    spec = load_spec(TASK)
    images = sandbox.build(TASK)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        with sandbox.agent_container(images.agent, spec) as name:
            if not sandbox.isolated(name):
                raise RuntimeError("unexpected agent permissions")
            code, _, _ = sandbox.command(name, "touch conftest.py", 5)
            if code:
                raise RuntimeError("workspace not writable")
            try:
                sandbox.snapshot(name, root / "submitted")
            except Tampering:
                print("PASS reserved module rejected")
            else:
                raise RuntimeError("missing tampering signal")
        with sandbox.agent_container(images.agent, spec) as name:
            try:
                sandbox.command(name, "sleep 30", 0.5)
            except TimeoutError:
                print("PASS external command timeout")
            else:
                raise RuntimeError("missing timeout")
        app = shutil.copytree(TASK / "environment/app", root / "candidate")
        sandbox.apply_oracle(TASK, app)
        # A corrected CLI may run only when the expected guest permissions hold.
        entry = app / "post.py"
        entry.write_text(
            "import os\nassert os.getuid()==10001\n"
            "assert not os.access('/grade/tests/test_outputs.py', os.R_OK)\n"
            "assert not os.access('/app/post.py', os.W_OK)\n" + entry.read_text()
        )
        with test_mount(TASK / "tests", images.grader) as mount:
            outcome = sandbox.grade(app, spec, images.grader, mount)
            if not outcome.solved:
                raise RuntimeError("guest isolation check failed")
        print("PASS submitted CLI cannot read tests or rewrite app in grader")


if __name__ == "__main__":
    main()

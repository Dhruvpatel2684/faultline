"""Run a local tile workload through the worker's admission controller."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from bucket import admit  # noqa: E402
from workload import Workload  # noqa: E402


def main() -> int:
    """Read a proposed workload and write one decision per tile."""
    try:
        workload = Workload.from_dict(json.load(sys.stdin))
    except (ValueError, TypeError, KeyError) as exc:
        print(f"Invalid workload: {exc}", file=sys.stderr)
        return 2

    response = {"decisions": list(admit(workload))}
    print(json.dumps(response, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

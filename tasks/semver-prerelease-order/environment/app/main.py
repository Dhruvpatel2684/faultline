"""Resolve one offline plugin installation request from standard input."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from resolver import resolve  # noqa: E402


def main() -> int:
    """Write the chosen release and ordered fallback list as one JSON document."""
    try:
        request = json.load(sys.stdin)
        answer = resolve(request["requirement"], request["available"])
    except (TypeError, KeyError, ValueError) as exc:
        print(f"Invalid catalog request: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(answer, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

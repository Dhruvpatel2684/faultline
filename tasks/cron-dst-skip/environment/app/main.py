"""Print a greenhouse controller's planned valve openings for one UTC window."""

import json
import sys
from pathlib import Path
from zoneinfo import ZoneInfoNotFoundError

sys.path.insert(0, str(Path(__file__).resolve().parent))

from timetable import Request, upcoming  # noqa: E402


def main() -> int:
    """Read a preview request on stdin, then produce the controller's wire format."""
    try:
        request = Request.from_dict(json.load(sys.stdin))
    except (KeyError, ValueError, TypeError, ZoneInfoNotFoundError) as exc:
        print(f"Invalid preview: {exc}", file=sys.stderr)
        return 2

    body = {"job": request.job, "fires": upcoming(request)}
    print(json.dumps(body, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

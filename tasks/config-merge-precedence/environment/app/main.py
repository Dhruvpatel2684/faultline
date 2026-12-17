"""Preview a kiln card using this studio's print preferences."""

import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from preferences import InvalidSetting, resolve  # noqa: E402


def main() -> int:
    """Return the resolved settings for one print job."""
    defaults = json.loads((HERE / "defaults.json").read_text(encoding="utf-8"))
    layers = json.load(sys.stdin)
    try:
        settings = resolve(defaults, layers, os.environ)
    except InvalidSetting as error:
        print(json.dumps({"invalid": error.name}), file=sys.stderr)
        return 2
    print(json.dumps(settings, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

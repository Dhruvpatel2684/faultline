"""Rebuild the nursery's example schedule for the autumn clock change."""

import json
from pathlib import Path
from random import Random


def main() -> None:
    rng = Random(614)
    example = {
        "job": f"nursery-zone-{rng.randrange(1, 40)}",
        "time_zone": "America/Toronto",
        "schedule": f"{rng.randrange(0, 30, 5)},45 1 * * 0",
        "after": "2024-11-02T12:00Z",
        "until": "2024-11-03T12:00Z",
    }
    target = Path(__file__).with_name("nursery.json")
    target.write_text(json.dumps(example, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

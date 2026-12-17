"""Regenerate the preview workload for a city map refresh."""

import json
from pathlib import Path
from random import Random


def main() -> None:
    rng = Random(652)
    opened_at = 1_716_000_000_000
    jobs = [
        {
            "tile": f"district-{index}",
            "cost": rng.randint(1, 4),
            "elapsed_ms": t,
            "utc_ms": opened_at + t,
        }
        for index, t in enumerate((0, 0, 250, 500, 500, 6500))
    ]
    example = {"capacity": 5, "tokens_per_second": 2, "opened_at_ms": opened_at, "jobs": jobs}
    target = Path(__file__).with_name("city.json")
    target.write_text(json.dumps(example, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

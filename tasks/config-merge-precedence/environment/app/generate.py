"""Write the bundled card defaults and a deterministic print request."""

import json
from pathlib import Path
from random import Random


def write(name: str, settings: dict[str, object]) -> None:
    document = json.dumps(settings, indent=2, sort_keys=True)
    Path(__file__).with_name(name).write_text(document + "\n", encoding="utf-8")


def generate() -> None:
    """Prepare the standard template and a sample from a visiting potter."""
    rng = Random(704)
    columns = ["clay", "glaze", "shelf", "potter"]
    write(
        "defaults.json",
        {
            "layout": {
                "copies": 1,
                "landscape": False,
                "columns": ["clay", "glaze"],
            },
            "legend": {
                "enabled": True,
                "title": "Kiln card",
                "swatches": ["stoneware"],
            },
        },
    )
    write(
        "job.json",
        {
            "studio": {
                "layout": {"copies": rng.randint(2, 5), "landscape": True},
                "legend": {"title": "Open studio"},
            },
            "recipe": {
                "layout": {"copies": 8, "columns": rng.sample(columns, 3)},
                "legend": {"swatches": []},
            },
        },
    )


if __name__ == "__main__":
    generate()

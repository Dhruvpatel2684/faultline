"""Regenerate the fixture exported by the audio plugin mirror."""

import json
from pathlib import Path
from random import Random


def main() -> None:
    versions = [
        "0.5.3",
        "0.5.4-preview.1",
        "0.5.4-preview.9+studio",
        "0.5.4-preview.10",
        "0.5.5+boston",
        "0.5.5+zurich",
        "0.6.0",
    ]
    Random(891).shuffle(versions)
    request = {"requirement": "^0.5.4-preview.1", "available": versions}
    fixture = Path(__file__).with_name("mirror.json")
    fixture.write_text(json.dumps(request, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

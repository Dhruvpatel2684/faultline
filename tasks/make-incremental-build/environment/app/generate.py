"""Recreate the rehearsal sheets and projector offset in this directory."""

import argparse
import json
from pathlib import Path
from random import Random

ROOT = Path(__file__).resolve().parent
DIALOGUE = {
    "arrival": [
        "That bell means the boat is close.",
        "I can't see a thing.",
        "Watch for the lantern.",
    ],
    "interval": [
        "We still have time.",
        "Did you bring the tickets?",
        "Check my coat pocket.",
    ],
}


def rehearsal_files() -> dict[Path, str]:
    """Stagger cue lengths so each scene has its own rhythm."""
    rng = Random(812)
    folder = ROOT / "scenes"
    files: dict[Path, str] = {}
    for name, lines in DIALOGUE.items():
        start = 1250
        cues: list[dict[str, int | str]] = []
        for line in lines:
            end = start + rng.randrange(2200, 3600, 100)
            cues.append({"start_ms": start, "end_ms": end, "text": line})
            start = end + rng.randrange(250, 900, 50)
        data = json.dumps(cues, indent=2) + "\n"
        files[folder / f"{name}.json"] = data
    settings = json.dumps({"offset_ms": 250}, indent=2) + "\n"
    files[ROOT / "timing.json"] = settings
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="check the sheets without writing")
    args = parser.parse_args()
    for path, text in rehearsal_files().items():
        if args.check:
            if not path.is_file() or path.read_bytes() != text.encode("utf-8"):
                parser.error(f"rehearsal sheet differs from original: {path}")
        else:
            path.parent.mkdir(exist_ok=True)
            path.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()

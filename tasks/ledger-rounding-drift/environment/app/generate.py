"""Recreate sample.json from the print shop's small stock catalogue."""

import json
import random
from pathlib import Path

CATALOGUE = {
    "INK": "0.095",
    "PAPER": "1.005",
    "FOIL": "-1.23456",
    "LABEL": "0.003",
}


def sample() -> dict[str, object]:
    rng = random.Random(917)
    lines = [
        {"sku": sku, "quantity": rng.randint(1, 80), "unit_price": price}
        for sku, price in CATALOGUE.items()
    ]
    return {"invoice": "INV-100", "lines": lines}


if __name__ == "__main__":
    output = Path(__file__).with_name("sample.json")
    output.write_text(json.dumps(sample(), indent=2) + "\n", encoding="utf-8")

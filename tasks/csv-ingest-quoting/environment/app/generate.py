"""Write a repeatable supplier delivery for the receiving desk."""

import csv
from pathlib import Path
from random import Random

CULTIVARS = ("Rosa 'Alba'", "Calluna, Sunset", "Viola 'Été'", "Paeonia")
INSTRUCTIONS = (
    "inspect\nbefore shelving",
    'store in bay "B", north side',
    "",
    "  collect tag at exit",
)


def generate(destination: Path) -> None:
    rng = Random(2718)
    with destination.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["Tray ID", "Cultivar", "Stems", "Note"])
        for cultivar, note in zip(CULTIVARS, INSTRUCTIONS, strict=True):
            label = f"{rng.randrange(10_000):06d}"
            writer.writerow([label, cultivar, rng.randint(5, 80), note])


if __name__ == "__main__":
    generate(Path(__file__).with_name("shipment.csv"))

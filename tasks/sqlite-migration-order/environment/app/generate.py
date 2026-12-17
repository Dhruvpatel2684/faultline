"""Prepare a repeatable catalog upgrade for the traveling exhibit."""

from pathlib import Path
from random import Random


def generate(directory: Path) -> None:
    """Write a table, initial exhibit entries and a later schema extension."""
    rng = Random(5179)
    directory.mkdir(exist_ok=True)
    schema = """CREATE TABLE loans (
    accession INTEGER PRIMARY KEY,
    object_name TEXT NOT NULL
);
"""
    names = ("Ink drawing", "Blue bowl", "Birch panel")
    exhibits = [
        f"INSERT INTO loans VALUES ({number}, '{name}');"
        for number, name in zip(rng.sample(range(100, 999), len(names)), names, strict=True)
    ]
    shipment = """ALTER TABLE loans ADD COLUMN crate INTEGER;
UPDATE loans SET crate = 1 WHERE object_name = 'Blue bowl';
"""
    (directory / "1_loans.sql").write_text(schema, encoding="utf-8")
    (directory / "2_objects.sql").write_text("\n".join(exhibits) + "\n", encoding="utf-8")
    (directory / "10_crates.sql").write_text(shipment, encoding="utf-8")


if __name__ == "__main__":
    generate(Path(__file__).with_name("migrations"))

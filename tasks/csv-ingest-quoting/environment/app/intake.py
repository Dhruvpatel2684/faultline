"""Read the CSV export used by greenhouse suppliers."""

import csv
import re
from collections.abc import Iterator
from typing import TypedDict

COLUMNS = ("tray_id", "cultivar", "stems", "note")
LABEL = re.compile(r"[0-9]{1,12}")
COUNT = re.compile(r"[0-9]{1,6}")


class Tray(TypedDict):
    """One scanned tray as it appears on the desk's receipt."""

    tray_id: str
    cultivar: str
    stems: int
    note: str


class Shipment(TypedDict):
    """The entire delivery in unloading order."""

    trays: list[Tray]


class ShipmentError(Exception):
    """Tell receiving staff which shipment record requires attention."""

    def __init__(self, error: str, record: int) -> None:
        self.error = error
        self.record = record
        super().__init__(f"{error} in record {record}")

    def details(self) -> dict[str, str | int]:
        return {"error": self.error, "record": self.record}


def records(payload: bytes) -> Iterator[list[str]]:
    """Yield the fields of each supplier record, skipping empty records."""
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError as error:
        raise ShipmentError("encoding", 0) from error

    reader = csv.reader(text.splitlines(), strict=True)
    number = 0
    try:
        for row in reader:
            if row:
                number += 1
                yield row
    except csv.Error as error:
        raise ShipmentError("csv", number + 1) from error


def normalize_header(row: list[str]) -> list[str]:
    """Handle variations in supplier column order and spelling."""
    names = ["_".join(cell.lower().split()) for cell in row]
    if sorted(names) != sorted(COLUMNS):
        raise ShipmentError("header", 1)
    return names


def parse_tray(fields: dict[str, str], number: int) -> Tray:
    """Validate one tray's identity, cultivar and received quantity."""
    label = fields["tray_id"].strip()
    cultivar = fields["cultivar"].strip()
    count = fields["stems"].strip()

    if not LABEL.fullmatch(label):
        raise ShipmentError("tray_id", number)
    if not cultivar:
        raise ShipmentError("cultivar", number)
    if not COUNT.fullmatch(count) or int(count) == 0:
        raise ShipmentError("stems", number)

    return {
        "tray_id": str(int(label)),
        "cultivar": cultivar,
        "stems": int(count),
        "note": fields["note"],
    }


def read_shipment(payload: bytes) -> Shipment:
    """Build a slip, refusing to book the same tray twice."""
    rows = records(payload)
    columns = normalize_header(next(rows, []))
    trays: list[Tray] = []
    seen: set[str] = set()
    for number, row in enumerate(rows, start=2):
        if len(row) != len(columns):
            raise ShipmentError("width", number)
        fields = dict(zip(columns, row, strict=True))
        tray = parse_tray(fields, number)
        label = tray["tray_id"]
        if label in seen:
            raise ShipmentError("duplicate", number)
        seen.add(label)
        trays.append(tray)

    return {"trays": trays}

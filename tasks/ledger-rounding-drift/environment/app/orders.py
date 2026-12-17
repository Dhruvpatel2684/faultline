"""Read the bindery order format and preserve the submitted line order."""

import re
from dataclasses import dataclass
from decimal import Decimal

PRICE = re.compile(r"[+-]?[0-9]{1,9}(?:\.[0-9]{1,6})?")


@dataclass(frozen=True)
class Line:
    sku: str
    quantity: int
    unit_price: Decimal

    @property
    def extension(self) -> Decimal:
        """Signed value of the stock on this line."""
        return self.unit_price * self.quantity


@dataclass(frozen=True)
class Invoice:
    identifier: str
    lines: tuple[Line, ...]


def identifier(value: object, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f"missing {label}")
    return value


def parse_line(record: object, number: int) -> Line:
    if not isinstance(record, dict):
        raise ValueError(f"line {number} must be an object")
    sku = identifier(record.get("sku"), f"sku on line {number}")
    quantity = record.get("quantity")
    price = record.get("unit_price")
    if type(quantity) is not int or not 1 <= quantity <= 10_000:
        raise ValueError(f"quantity outside order bounds on line {number}")
    if not isinstance(price, str) or PRICE.fullmatch(price) is None:
        raise ValueError(f"invalid stock price on line {number}")
    return Line(sku, quantity, Decimal(price))


def parse_invoice(record: object) -> Invoice:
    if not isinstance(record, dict):
        raise ValueError("expected an invoice object")
    code = identifier(record.get("invoice"), "invoice code")
    items = record.get("lines")
    if not isinstance(items, list) or not 1 <= len(items) <= 200:
        raise ValueError("expected between 1 and 200 invoice lines")
    lines = tuple(parse_line(item, index) for index, item in enumerate(items, start=1))
    return Invoice(code, lines)

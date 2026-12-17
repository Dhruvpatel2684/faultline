"""Produce the sales journal and balancing customer account entry."""

import decimal
from dataclasses import dataclass
from decimal import Decimal

from orders import Invoice, Line

CENT = Decimal("0.01")
ZERO = Decimal("0.00")


def currency(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=decimal.ROUND_HALF_EVEN)


def as_amount(value: Decimal) -> str:
    if value == ZERO:
        return "0.00"
    return format(value, ".2f")


@dataclass(frozen=True)
class Posting:
    account: str
    sku: str | None
    signed_credit: Decimal

    def fields(self) -> dict[str, str | None]:
        return {
            "account": self.account,
            "sku": self.sku,
            "debit": as_amount(max(ZERO, -self.signed_credit)),
            "credit": as_amount(max(ZERO, self.signed_credit)),
        }


def sale(line: Line) -> Posting:
    amount = currency(line.unit_price) * line.quantity
    return Posting("sales", line.sku, amount)


def journal(invoice: Invoice) -> dict[str, object]:
    entries = [sale(item) for item in invoice.lines]
    total = currency(sum((item.extension for item in invoice.lines), ZERO))
    entries.append(Posting("receivable", None, -total))
    return {
        "invoice": invoice.identifier,
        "postings": [entry.fields() for entry in entries],
    }

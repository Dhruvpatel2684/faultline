"""Check the posting CLI against hand-calculated, signed line amounts in cents."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

APP = Path(os.environ.get("FAULTLINE_APP", "/app")).resolve()

# SKU, quantity, exact unit price, expected sales credit in cents (negative for a refund).
Line = tuple[str, int, str, int]


def _amount(cents: int) -> str:
    whole, fraction = divmod(cents, 100)
    return f"{whole}.{fraction:02d}"


def _posting(account: str, sku: str | None, credit: int) -> dict[str, str | None]:
    return {
        "account": account,
        "sku": sku,
        "debit": _amount(max(-credit, 0)),
        "credit": _amount(max(credit, 0)),
    }


def _check_invoice(invoice: str, *lines: Line) -> None:
    request = {
        "invoice": invoice,
        "lines": [
            {"sku": sku, "quantity": quantity, "unit_price": price}
            for sku, quantity, price, _ in lines
        ],
    }
    postings = [_posting("sales", sku, cents) for sku, _, _, cents in lines]
    balance = sum(cents for _, _, _, cents in lines)
    postings.append(_posting("receivable", None, -balance))

    result = subprocess.run(
        [sys.executable, "-I", str(APP / "post.py")],
        cwd=APP,
        input=json.dumps(request),
        encoding="utf-8",
        capture_output=True,
        check=False,
        timeout=5,
    )
    assert result.returncode == 0, result.stderr
    assert not result.stderr
    assert json.loads(result.stdout) == {"invoice": invoice, "postings": postings}


@pytest.mark.easy
def test_fractional_unit_cost_across_three_sheets() -> None:
    _check_invoice("INV-41", ("PAPER", 3, "1.004", 301))


@pytest.mark.easy
def test_half_cent_on_a_sale() -> None:
    _check_invoice("INV-42", ("LABEL", 1, "2.345", 235))


@pytest.mark.easy
def test_two_discarded_fractions_do_not_create_a_penny() -> None:
    _check_invoice("INV-43", ("FOIL", 1, "1.004", 100), ("INK", 1, "2.004", 200))


@pytest.mark.medium
def test_bundle_return_exceeds_the_new_charge() -> None:
    _check_invoice("INV-44", ("INK", 1, "0.05", 5), ("FOIL", 4, "-0.016", -6))


@pytest.mark.medium
def test_half_cent_refund_against_an_integer_price() -> None:
    _check_invoice("INV-45", ("PAPER", 1, "1", 100), ("PAPER", 1, "-1.025", -103))


@pytest.mark.medium
def test_split_returns_leave_zero_receivable() -> None:
    _check_invoice(
        "INV-46",
        ("INK", 1, "0.02", 2),
        ("INK", 1, "-0.006", -1),
        ("INK", 1, "-0.006", -1),
    )


@pytest.mark.medium
def test_positive_and_negative_ties_created_by_quantity() -> None:
    _check_invoice("INV-47", ("LABEL", 5, "0.001", 1), ("FOIL", 15, "-0.001", -2))


@pytest.mark.hard
def test_large_offsets_preserve_the_last_cent() -> None:
    # The first extension ends in .014999, immediately below a half-cent boundary.
    _check_invoice(
        "INV-48",
        ("PAPER", 9999, "999999999.995001", 999_899_999_995_001),
        ("PAPER", 10000, "-999900000.000000", -999_900_000_000_000),
    )


@pytest.mark.hard
def test_full_invoice_of_alternating_sales_and_returns() -> None:
    # Each pair offsets exactly on the books, leaving a raw difference of 0.009998.
    pair = [("FOIL", 1, "0.014999", 1), ("LABEL", 1, "-0.005001", -1)]
    _check_invoice("INV-49", *(pair * 100))


@pytest.mark.hard
def test_mixed_adjustments_keep_zero_lines_in_order() -> None:
    _check_invoice(
        "INV-50",
        ("INK", 3, "8.00125", 2400),
        ("PAPER", 1, "-0.004999", 0),
        ("INK", 4, "-8.00125", -3201),
        ("LABEL", 10000, "0.000123", 123),
        ("FOIL", 1, "0.000001", 0),
    )

"""Exercise the receiving CLI with supplier-format bytes on standard input."""

import json
import os
import sys
from pathlib import Path

import guest
import pytest

APP = Path(os.environ.get("FAULTLINE_APP", "/app")).resolve()
HEAD = "Tray ID,Cultivar,Stems,Note\n"
BOM = "\ufeff"


def _import(text: str, expected: object, *, status: int = 0) -> None:
    result = guest.run(
        [sys.executable, "-I", str(APP / "main.py")],
        cwd=APP,
        input=text.encode("utf-8"),
        capture_output=True,
        check=False,
        timeout=5,
    )
    assert result.returncode == status, result.stderr
    document, other = (
        (result.stdout, result.stderr) if status == 0 else (result.stderr, result.stdout)
    )
    assert not other
    assert json.dumps(json.loads(document), sort_keys=True) == json.dumps(expected, sort_keys=True)


def _tray(label: str, cultivar: str, stems: int, note: str) -> dict[str, str | int]:
    return {"tray_id": label, "cultivar": cultivar, "stems": stems, "note": note}


@pytest.mark.easy
def test_spreadsheet_signature() -> None:
    _import(BOM + HEAD + "5,Sage,4,\n", {"trays": [_tray("5", "Sage", 4, "")]})


@pytest.mark.easy
def test_handling_note_wraps() -> None:
    _import(HEAD + '7,Lily,5,"dark\nshelf"\n', {"trays": [_tray("7", "Lily", 5, "dark\nshelf")]})


@pytest.mark.easy
def test_identifier_and_quantity_have_different_types() -> None:
    _import(HEAD + " 007 , Viola , 004 ,\n", {"trays": [_tray("007", "Viola", 4, "")]})


@pytest.mark.medium
def test_signature_and_reordered_header() -> None:
    _import(
        BOM + '  TrAY  ID , NOTE,stems ,CULTIVAR\r\n85,"bay B, left",17,Été\r\n',
        {"trays": [_tray("85", "Été", 17, "bay B, left")]},
    )


@pytest.mark.medium
def test_crlf_in_quoted_note_and_escaped_quote() -> None:
    _import(
        'note,cultivar,stems,tray_id\r\n"  top\r\n""B""  ","Iris, blue",3,1\r\n',
        {"trays": [_tray("1", "Iris, blue", 3, '  top\r\n"B"  ')]},
    )


@pytest.mark.medium
def test_neighboring_label_series_do_not_collide() -> None:
    _import(
        HEAD + "0000,Aster,1,\n0,Dahlia,1,\n",
        {"trays": [_tray("0000", "Aster", 1, ""), _tray("0", "Dahlia", 1, "")]},
    )


@pytest.mark.medium
def test_error_after_signature_and_wrapped_note() -> None:
    _import(
        BOM + HEAD + '72,Orchid,7,"a\nb"\n\n4,Basil,000,\n',
        {"error": "stems", "record": 3},
        status=2,
    )


@pytest.mark.hard
def test_duplicate_after_similar_label() -> None:
    _import(
        HEAD + '7,Rose,2,"first\nsecond"\n\n07,Rose,3,\n 7 ,Rose,4,\n',
        {"error": "duplicate", "record": 4},
        status=2,
    )


@pytest.mark.hard
def test_internal_empty_line_and_bom_are_payload() -> None:
    _import(
        BOM + HEAD + '000000000021,Lily,3,"A\n\n\ufeffB"\n\n22,Mint,8, plain ',
        {
            "trays": [
                _tray("000000000021", "Lily", 3, "A\n\n\ufeffB"),
                _tray("22", "Mint", 8, " plain "),
            ]
        },
    )


@pytest.mark.hard
def test_crlf_and_lf_notes_in_one_delivery() -> None:
    _import(
        'cultivar,stems,note,tray_id\r\n"""A"", white",02,"1\r\n2",3\r\nYarrow,6,"3\n4",8',
        {"trays": [_tray("3", '"A", white', 2, "1\r\n2"), _tray("8", "Yarrow", 6, "3\n4")]},
    )

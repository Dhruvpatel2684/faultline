"""Check venue upgrades across independent processes and SQLite connections."""

import json
import os
import sqlite3
import sys
import tempfile
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

import guest
import pytest

APP = Path(os.environ.get("FAULTLINE_APP", "/app")).resolve()
CATALOG = "CREATE TABLE loans (item INTEGER PRIMARY KEY);"
HISTORY = "SELECT version, filename FROM schema_versions ORDER BY version"
ITEMS = "SELECT item FROM loans ORDER BY item"


@pytest.fixture
def venue() -> Iterator[Path]:
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory)
        (path / "migrations").mkdir()
        guest.writable(path)
        yield path


def _file(venue: Path, name: str, script: str) -> None:
    (venue / "migrations" / name).write_text(script, encoding="utf-8")


def _run(venue: Path, expected: list[int] | int) -> None:
    """A list represents successful installs, an integer represents a SQL error."""
    result = guest.run(
        [
            sys.executable,
            "-I",
            str(APP / "main.py"),
            str(venue / "loans.sqlite"),
            str(venue / "migrations"),
        ],
        cwd=APP,
        capture_output=True,
        check=False,
        timeout=5,
    )
    if isinstance(expected, list):
        assert result.returncode == 0, result.stderr
        assert not result.stderr
        assert json.loads(result.stdout) == {"applied": expected}
    else:
        assert result.returncode == 2, result.stdout
        assert not result.stdout
        assert json.loads(result.stderr) == {"failed": expected}


def _check(venue: Path, sql: str, expected: list[tuple[object, ...]]) -> None:
    with closing(sqlite3.connect(venue / "loans.sqlite")) as db:
        assert db.execute(sql).fetchall() == expected


@pytest.mark.easy
def test_dependency_crosses_decimal_boundary(venue: Path) -> None:
    _file(venue, "2_loans.sql", CATALOG)
    _file(venue, "10_objects.sql", "INSERT INTO loans VALUES (91);")
    _run(venue, [2, 10])
    _check(venue, ITEMS, [(91,)])


@pytest.mark.easy
def test_curator_renames_installed_file(venue: Path) -> None:
    _file(venue, "1_new.sql", CATALOG)
    _run(venue, [1])
    source = venue / "migrations" / "1_new.sql"
    source.rename(source.with_name("1_loans.sql"))
    _run(venue, [])
    _check(venue, HISTORY, [(1, "1_new.sql")])


@pytest.mark.easy
def test_first_script_does_not_leave_table_on_failure(venue: Path) -> None:
    _file(venue, "1_loans.sql", CATALOG + "\nINSERT INTO missing VALUES (4);")
    _run(venue, 1)
    _check(venue, HISTORY, [])
    _check(venue, "SELECT name FROM sqlite_master WHERE name='loans'", [])


@pytest.mark.medium
def test_numeric_history_across_gaps_and_ignored_files(venue: Path) -> None:
    _file(venue, "3_first.sql", "CREATE TABLE moves (sequence INTEGER PRIMARY KEY, code INTEGER);")
    _file(venue, "40_last.sql", "INSERT INTO moves(code) VALUES (90);")
    _file(venue, "8_middle.sql", "INSERT INTO moves(code) VALUES (30);")
    _file(venue, "5_draft.sql.bak", "DROP TABLE moves;")
    _run(venue, [3, 8, 40])
    _run(venue, [])
    _check(venue, "SELECT code FROM moves ORDER BY sequence", [(30,), (90,)])


@pytest.mark.medium
def test_padded_version_keeps_original_history(venue: Path) -> None:
    _file(venue, "004_loans.sql", CATALOG)
    _run(venue, [4])
    (venue / "migrations" / "004_loans.sql").unlink()
    _file(venue, "4_loans.sql", "DROP TABLE loans;")
    _file(venue, "5_art.sql", "INSERT INTO loans VALUES (31);")
    _run(venue, [5])
    _check(venue, HISTORY, [(4, "004_loans.sql"), (5, "5_art.sql")])
    _check(venue, ITEMS, [(31,)])


@pytest.mark.medium
def test_keep_earlier_work_when_insert_fails(venue: Path) -> None:
    _file(venue, "1_loans.sql", CATALOG + "\nINSERT INTO loans VALUES (1);")
    _file(venue, "2_batch.sql", "INSERT INTO loans VALUES (5);\nINSERT INTO loans VALUES (1);")
    _file(venue, "3_final.sql", "INSERT INTO loans VALUES (12);")
    _run(venue, 2)
    _check(venue, ITEMS, [(1,)])
    _check(venue, HISTORY, [(1, "1_loans.sql")])


@pytest.mark.medium
def test_selected_script_runs_after_column_is_added(venue: Path) -> None:
    _file(venue, "1_loans.sql", CATALOG + "\nINSERT INTO loans VALUES (52);")
    _file(venue, "0020_note.sql", "UPDATE loans SET note='retour; été' WHERE item=52;")
    _file(venue, "3_schema.sql", "ALTER TABLE loans ADD COLUMN note TEXT;")
    _run(venue, [1, 3, 20])
    _check(venue, "SELECT item, note FROM loans", [(52, "retour; été")])


@pytest.mark.hard
def test_operator_retries_after_partial_schema_change(venue: Path) -> None:
    _file(venue, "1_loans.sql", CATALOG + "\nINSERT INTO loans VALUES (2);")
    expansion = "ALTER TABLE loans ADD COLUMN crate INTEGER;\nUPDATE loans SET crate = 8;"
    _file(venue, "2_crates.sql", expansion + "\nINSERT INTO missing VALUES (1);")
    _run(venue, 2)
    _check(venue, "SELECT * FROM loans", [(2,)])
    _file(venue, "2_crates.sql", expansion)
    _run(venue, [2])
    _run(venue, [])
    _check(venue, "SELECT item, crate FROM loans", [(2, 8)])


@pytest.mark.hard
def test_trigger_changes_and_history_share_one_transaction(venue: Path) -> None:
    _file(
        venue,
        "1_register.sql",
        CATALOG
        + """
        CREATE TABLE labels (caption TEXT);
        CREATE TRIGGER arrivals AFTER INSERT ON loans BEGIN
            INSERT INTO labels VALUES ('room; east');
            INSERT INTO labels VALUES ('room; west');
        END;
        """,
    )
    _file(
        venue,
        "2_load.sql",
        "-- two items\nINSERT INTO loans VALUES (3);\nINSERT INTO loans VALUES (3);",
    )
    _run(venue, 2)
    _check(venue, "SELECT caption FROM labels", [])
    _check(venue, HISTORY, [(1, "1_register.sql")])
    _file(venue, "2_load.sql", "INSERT INTO loans VALUES (3);")
    _run(venue, [2])
    _check(venue, "SELECT caption FROM labels ORDER BY rowid", [("room; east",), ("room; west",)])


@pytest.mark.hard
def test_renumbered_display_names_and_pending_lower_version(venue: Path) -> None:
    _file(venue, "1_loans.sql", CATALOG)
    _file(venue, "9_items.sql", "INSERT INTO loans VALUES (60);")
    _run(venue, [1, 9])
    (venue / "migrations" / "9_items.sql").unlink()
    _file(venue, "09_collection.sql", "DELETE FROM loans;")
    _file(venue, "2_update.sql", "UPDATE loans SET item=item+1;")
    _file(venue, "12_double.sql", "UPDATE loans SET item=item*2;")
    _run(venue, [2, 12])
    _check(venue, ITEMS, [(122,)])
    _check(
        venue,
        HISTORY,
        [(1, "1_loans.sql"), (2, "2_update.sql"), (9, "9_items.sql"), (12, "12_double.sql")],
    )

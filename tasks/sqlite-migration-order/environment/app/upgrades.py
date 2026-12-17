"""Discover numbered SQL scripts and apply changes to a collection database."""

import re
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

MIGRATION_NAME = re.compile(r"([0-9]+)_[a-z][a-z0-9_]*\.sql")
CREATE_HISTORY = """
CREATE TABLE IF NOT EXISTS schema_versions (
    version INTEGER PRIMARY KEY,
    filename TEXT NOT NULL
)
"""


@dataclass(frozen=True)
class Migration:
    """One versioned change submitted by a curator's office."""

    version: int
    path: Path

    def read(self) -> str:
        return self.path.read_text(encoding="utf-8")


class UpgradeError(Exception):
    """A migration that could not be completed at this venue."""

    def __init__(self, version: int) -> None:
        self.version = version
        super().__init__(f"Migration {version} did not complete")


def discover(directory: Path) -> list[Migration]:
    """Read only conventionally named SQL files from the distribution."""
    migrations: list[Migration] = []
    for path in directory.iterdir():
        match = MIGRATION_NAME.fullmatch(path.name)
        if match is not None and int(match.group(1)) > 0 and path.is_file():
            migrations.append(Migration(int(match.group(1)), path))
    return sorted(migrations, key=lambda entry: entry.path.name)


def connect(database: Path) -> sqlite3.Connection:
    """Open a venue database and prepare its migration history."""
    db = sqlite3.connect(database)
    db.execute("PRAGMA foreign_keys = ON")
    db.execute(CREATE_HISTORY)
    db.commit()
    return db


def installed(db: sqlite3.Connection, migration: Migration) -> bool:
    """Check the venue's records before applying the change."""
    result = db.execute(
        "SELECT 1 FROM schema_versions WHERE filename = ?",
        (migration.path.name,),
    )
    return result.fetchone() is not None


def install(db: sqlite3.Connection, migration: Migration) -> None:
    """Apply one script and record its source in the local inventory."""
    sql = migration.read()
    with db:
        db.executescript(sql)
        db.execute(
            "INSERT INTO schema_versions (version, filename) VALUES (?, ?)",
            (migration.version, migration.path.name),
        )


def upgrade(db: sqlite3.Connection, migrations: Iterable[Migration]) -> list[int]:
    """Return versions newly installed during this visit."""
    applied: list[int] = []
    for migration in migrations:
        if installed(db, migration):
            continue
        try:
            install(db, migration)
        except sqlite3.Error as error:
            raise UpgradeError(migration.version) from error
        applied.append(migration.version)
    return applied

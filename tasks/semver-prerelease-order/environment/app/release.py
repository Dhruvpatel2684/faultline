"""Version records shared between catalog filtering and install planning."""

import re
from dataclasses import dataclass
from typing import TypeAlias

Core: TypeAlias = tuple[int, int, int]
VersionKey: TypeAlias = tuple[Core, bool, tuple[str, ...]]

INTEGER = r"(?:0|[1-9][0-9]*)"
LABELS = r"[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*"
VERSION = re.compile(
    rf"({INTEGER})\.({INTEGER})\.({INTEGER})"
    rf"(?:-({LABELS}))?"
    rf"(?:\+({LABELS}))?"
)


@dataclass(frozen=True)
class Release:
    """A catalog record retaining the exact spelling required by the mirror."""

    raw: str
    core: Core
    preview: tuple[str, ...]
    build: str

    @classmethod
    def parse(cls, raw: str) -> "Release":
        match = VERSION.fullmatch(raw)
        if match is None:
            raise ValueError(f"unrecognized version {raw!r}")
        major, minor, patch, channel, build = match.groups()
        preview = tuple(channel.split(".")) if channel else ()
        for part in preview:
            if part.isdecimal() and len(part) > 1 and part.startswith("0"):
                raise ValueError(f"unexpected leading zero in {raw!r}")
        return cls(
            raw=raw,
            core=(int(major), int(minor), int(patch)),
            preview=preview,
            build=build or "",
        )

    def precedence(self) -> VersionKey:
        """Return the comparable key used by range constraints."""
        return self.core, not self.preview, self.preview

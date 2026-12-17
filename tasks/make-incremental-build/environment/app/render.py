"""Compile theatre cues to WebVTT and render the reviewed track for a browser."""

import argparse
import html
import json
from dataclasses import dataclass
from pathlib import Path


def timestamp(milliseconds: int) -> str:
    """Represent a position on the show timeline, independent of wall time."""
    seconds, fraction = divmod(milliseconds, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}.{fraction:03}"


@dataclass(frozen=True)
class Cue:
    start_ms: int
    end_ms: int
    text: str

    def __post_init__(self) -> None:
        if not 0 <= self.start_ms < self.end_ms:
            raise ValueError("invalid cue interval")
        if not self.text.strip() or "\n\n" in self.text:
            raise ValueError("invalid caption text")

    def block(self, number: int, offset_ms: int) -> str:
        start = timestamp(self.start_ms + offset_ms)
        end = timestamp(self.end_ms + offset_ms)
        return f"{number}\n{start} --> {end}\n{self.text}\n"


def compile_track(scene: Path, timing: Path) -> str:
    """Preserve the file order and apply the projector delay to both endpoints."""
    records = json.loads(scene.read_text(encoding="utf-8"))
    settings = json.loads(timing.read_text(encoding="utf-8"))
    offset = settings["offset_ms"]
    if not isinstance(offset, int) or offset < 0:
        raise ValueError("expected a nonnegative delay in milliseconds")
    blocks = ["WEBVTT\n"]
    last_end = 0
    for number, record in enumerate(records, start=1):
        cue = Cue(**record)
        if cue.start_ms < last_end:
            raise ValueError(f"cue {number} overlaps its predecessor")
        blocks.append(cue.block(number, offset))
        last_end = cue.end_ms
    return "\n".join(blocks)


def preview(track: Path, screen: Path) -> str:
    """Show the current contents of the track, including backstage edits."""
    page = screen.read_text(encoding="utf-8")
    text = track.read_text(encoding="utf-8")
    return page.replace("{captions}", html.escape(text))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    compiler = commands.add_parser("captions", help="write a WebVTT file")
    compiler.add_argument("scene", type=Path)
    compiler.add_argument("timing", type=Path)
    compiler.add_argument("output", type=Path)
    viewer = commands.add_parser("preview", help="print a track inside the house template")
    viewer.add_argument("track", type=Path)
    viewer.add_argument("screen", type=Path)
    viewer.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.operation == "captions":
        result = compile_track(args.scene, args.timing)
    else:
        result = preview(args.track, args.screen)
    args.output.write_text(result, encoding="utf-8")


if __name__ == "__main__":
    main()

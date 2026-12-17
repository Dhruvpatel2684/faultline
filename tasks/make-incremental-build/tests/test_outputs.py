"""Exercise the Make targets on private rehearsal copies with synthetic mtimes."""

import html
import json
import os
import shutil
import tempfile
from collections.abc import Iterator
from pathlib import Path

import guest
import pytest

APP = Path(os.environ.get("FAULTLINE_APP", "/app")).resolve()
SCENES = ("arrival", "interval")
BASE = 1_600_000_000
BUILT = BASE + 100
EDITED = BASE + 200


def _stamp(path: Path, when: int) -> None:
    os.utime(path, (when, when))


def _write(path: Path, text: str, when: int = EDITED) -> None:
    path.write_text(text, encoding="utf-8")
    _stamp(path, when)


def _scene(root: Path, name: str, text: str) -> None:
    data = [{"start_ms": 1000, "end_ms": 2000, "text": text}]
    _write(root / "scenes" / f"{name}.json", json.dumps(data))


def _track(text: str, delay: int = 0) -> str:
    return f"WEBVTT\n\n1\n00:00:01.{delay:03} --> 00:00:02.{delay:03}\n{text}\n"


def _check(root: Path, name: str, track: str) -> None:
    page = (root / "screen.html").read_text(encoding="utf-8")
    expected = page.replace("{captions}", html.escape(track))
    assert (root / "dist" / f"{name}.vtt").read_bytes() == track.encode()
    assert (root / "dist" / f"{name}.html").read_bytes() == expected.encode()


def _make(root: Path, *goals: str) -> None:
    result = guest.run(
        ["make", *goals],
        cwd=root,
        capture_output=True,
        encoding="utf-8",
        check=False,
        timeout=10,
    )
    assert result.returncode == 0, result.stderr


def _times(root: Path) -> dict[str, int]:
    return {
        file.name: file.stat().st_mtime_ns for file in (root / "dist").iterdir() if file.is_file()
    }


@pytest.fixture
def stage() -> Iterator[Path]:
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder) / "show"
        shutil.copytree(APP, root, ignore=shutil.ignore_patterns("dist", "__pycache__"))
        for name in SCENES:
            _scene(root, name, name)
        _write(root / "timing.json", '{"offset_ms": 0}')
        for file in root.rglob("*"):
            _stamp(file, BASE)
        guest.writable(Path(folder))
        guest.writable(root)
        _make(root, "all")
        for name in SCENES:
            _check(root, name, _track(name))
        for product in (root / "dist").iterdir():
            _stamp(product, BUILT)
        yield root


@pytest.mark.easy
def test_projector_delay_on_single_caption_target(stage: Path) -> None:
    _write(stage / "timing.json", '{"offset_ms": 275}')
    _make(stage, "dist/arrival.vtt")
    assert (stage / "dist/arrival.vtt").read_bytes() == _track("arrival", 275).encode()


@pytest.mark.easy
def test_direct_caption_edit_reaches_screen(stage: Path) -> None:
    revised = _track("Watch the door")
    _write(stage / "dist/interval.vtt", revised)
    _make(stage, "dist/interval.html")
    _check(stage, "interval", revised)


@pytest.mark.easy
def test_other_scene_does_not_age_this_track(stage: Path) -> None:
    _scene(stage, "interval", "Hold the bell")
    before = _times(stage)
    _make(stage, "dist/arrival.vtt")
    assert _times(stage) == before


@pytest.mark.medium
def test_delay_change_updates_both_screens(stage: Path) -> None:
    _write(stage / "timing.json", '{"offset_ms": 625}')
    _make(stage, "all")
    for name in SCENES:
        _check(stage, name, _track(name, 625))


@pytest.mark.medium
def test_reviewed_text_is_escaped_in_parallel_build(stage: Path) -> None:
    track = _track('Act <II> & "the bell"')
    _write(stage / "dist/arrival.vtt", track)
    before = _times(stage)
    _make(stage, "-j2", "all")
    _check(stage, "arrival", track)
    after = _times(stage)
    for file in ("arrival.vtt", "interval.vtt", "interval.html"):
        assert after[file] == before[file]


@pytest.mark.medium
def test_only_the_revised_scene_is_recompiled(stage: Path) -> None:
    _scene(stage, "arrival", "First call")
    before = _times(stage)
    _make(stage, "dist/arrival.vtt", "dist/interval.vtt")
    assert (stage / "dist/arrival.vtt").read_bytes() == _track("First call").encode()
    assert _times(stage)["interval.vtt"] == before["interval.vtt"]


@pytest.mark.medium
def test_rehearsal_edits_survive_an_unrelated_recompile(stage: Path) -> None:
    reviewed = _track("No one moves")
    _write(stage / "dist/interval.vtt", reviewed, BUILT + 10)
    _scene(stage, "arrival", "New entrance")
    _make(stage, "all")
    _check(stage, "interval", reviewed)
    _check(stage, "arrival", _track("New entrance"))


@pytest.mark.hard
def test_template_refresh_does_not_discard_reviewed_text(stage: Path) -> None:
    reviewed = _track("Listen")
    _write(stage / "dist/arrival.vtt", reviewed, BUILT + 10)
    _scene(stage, "interval", "Last call")
    _write(stage / "screen.html", "<article>{captions}</article>\n")
    _make(stage, "-j2", "all")
    _check(stage, "arrival", reviewed)
    _check(stage, "interval", _track("Last call"))


@pytest.mark.hard
def test_missing_screen_recovers_with_new_projector_settings(stage: Path) -> None:
    (stage / "dist/arrival.html").unlink()
    _write(stage / "timing.json", '{"offset_ms": 805}')
    _make(stage, "-j2", "all")
    for name in SCENES:
        _check(stage, name, _track(name, 805))
    before = _times(stage)
    _make(stage, "-j2", "all")
    assert _times(stage) == before


@pytest.mark.hard
def test_requested_screen_rebuilds_its_own_chain_only(stage: Path) -> None:
    _scene(stage, "interval", "Change places")
    _write(stage / "timing.json", '{"offset_ms": 400}')
    before = _times(stage)
    _make(stage, "dist/interval.html")
    _check(stage, "interval", _track("Change places", 400))
    after = _times(stage)
    for file in ("arrival.vtt", "arrival.html"):
        assert after[file] == before[file]

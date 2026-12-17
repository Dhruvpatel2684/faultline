"""Exercise the static report on synthetic evidence isolated in pytest's temporary directory."""

import json
from pathlib import Path
from typing import Any

import pytest

from faultline.report.build import build, update_readme
from faultline.report.markdown import BEGIN, END

REPORT = Path("results/report/index.html")
RUNS = Path("results/runs")
TASKS = ["book", "poster"]


def write(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def make_suite(root: Path) -> None:
    for name in TASKS:
        folder = root / "tasks" / name
        folder.mkdir(parents=True)
        (folder / "task.toml").write_text(
            f"""slug = "{name}"
title = "Printing"
domain = "Books & journals"
difficulty = "easy"
bug_count = 3
timeout_sec = 60
expected_tests = 9
tags = ["print"]
author = "Test"
version = "1.0.0"
created = 2026-12-17
[limits]
cpu = 1.0
memory = "128m"
pids = 40
[calibration]
""",
            encoding="utf-8",
        )


def summary(name: str, **changes: Any) -> dict[str, Any]:
    metrics = {
        "tasks": 2,
        "attempts": 4,
        "mean_reward": 0.625,
        "pass_at_1": 0.5,
        "pass_at_k": 0.5,
        "k": 2,
        "ci95": [0.25, 1.0],
        "rates": {"timeout": 0, "crash": 0, "tampering": 0},
        "medians": {"tokens": 300, "steps": 4.5, "wall_sec": 0.123, "cost_usd": None},
    }
    return {
        "run_id": name,
        "agent": "scripted",
        "seed": 19,
        "attempts": 2,
        "command": "faultline run --agent scripted --attempts 2 --seed 19",
        "suite_hash": "sample-a",
        "tasks": TASKS,
        "metrics": {
            **metrics,
            "by_domain": {"Books & journals": metrics},
            "by_difficulty": {"easy": metrics},
        },
        "failures": {"partial-fix": 1, "timeout": 1},
        **changes,
    }


def test_empty_report_stays_offline_without_scores(tmp_path: Path) -> None:
    build(tmp_path)
    page = (tmp_path / REPORT).read_text()
    assert "No completed runs" in page
    assert "Validation pending" in page
    assert "Awaiting paired human labels" in page
    assert "make eval AGENT=scripted" in (tmp_path / "LEADERBOARD.md").read_text()
    assert "https://" not in page and "<script" not in page
    assert not (tmp_path / "README.md").exists()


def test_multi_run_comparison_and_readme_filter(tmp_path: Path) -> None:
    make_suite(tmp_path)
    readme = tmp_path / "README.md"
    readme.write_text(f"Intro\n{BEGIN}\nStale score\n{END}\nConclusion\n")
    for run in (
        summary("run-a"),
        summary("run-b", suite_hash="sample-b", failures={}),
        summary("agent-demo", agent="oracle", demo=True),
        summary("focused", tasks=["poster"]),
        summary("legacy", tasks=["flyer"]),
    ):
        write(tmp_path / RUNS / run["run_id"] / "summary.json", run)
    build(tmp_path)
    page = (tmp_path / REPORT).read_text()
    board = (tmp_path / "LEADERBOARD.md").read_text()
    refreshed = readme.read_text()
    for token in ("run-a", "run-b", "sample-a", "sample-b", "62.5%", "25.0% – 100.0%", "--seed 19"):
        assert token in page and token in board and token in refreshed
    for token in ("agent-demo", "focused", "legacy", "Other suite", "Subset"):
        assert token in page and token in board and token not in refreshed
    assert page.count("<article ") == 5
    assert "No failed attempts recorded" in page and "No example available" in page
    assert "Books &amp; journals" in page
    assert "0.123" in page and "4.5" in page and "Cost (USD)</dt><dd>—" in page
    assert (
        "Stale score" not in refreshed and "book | Books &amp; journals | easy | 3 | 9" in refreshed
    )
    build(tmp_path)
    assert readme.read_text() == refreshed
    assert page == (tmp_path / REPORT).read_text()
    assert board == (tmp_path / "LEADERBOARD.md").read_text()


def test_failure_evidence_is_escaped_and_no_raw_commands_leak(tmp_path: Path) -> None:
    folder = tmp_path / RUNS / "example"
    sample = summary("example", agent="a|<script>", command="echo '```'")
    write(folder / "summary.json", sample)
    write(
        folder / "book/1/result.json",
        {
            "task": "book",
            "attempt": 1,
            "category": "partial-fix",
            "step": 4,
            "reward": 0.25,
            "solved": False,
            "evidence": '<img src="untrusted"> & incomplete',
            "stderr": "Private stderr",
        },
    )
    write(folder / "book/2/result.json", {"solved": True, "evidence": "Solved evidence"})
    (folder / "book/1/trajectory.jsonl").write_text("Private trajectory")
    build(tmp_path)
    page = (tmp_path / REPORT).read_text()
    board = (tmp_path / "LEADERBOARD.md").read_text()
    assert "&lt;img src=&quot;untrusted&quot;&gt; &amp; incomplete" in page
    assert "step 4" in page and "25.0% reward" in page
    assert "a&#124;&lt;script&gt;" in board and "````sh" in board
    for hidden in ("Private stderr", "Private trajectory", "Solved evidence", "<script>", "<img "):
        assert hidden not in board and hidden not in page


def test_validation_matrix_preserves_failures_and_unknowns(tmp_path: Path) -> None:
    make_suite(tmp_path)
    checks = {
        "book": {
            "valid": False,
            "gates": {
                "schema": {"passed": True, "reason": "OK"},
                "oracle": {"passed": False, "reason": "expected <match>"},
            },
        },
        "poster": {"valid": True, "gates": {"schema": {"passed": True, "reason": "OK"}}},
    }
    write(tmp_path / "results/validation.json", {"valid": False, "tasks": checks})
    build(tmp_path)
    page = (tmp_path / REPORT).read_text()
    board = (tmp_path / "LEADERBOARD.md").read_text()
    assert "1 / 2" in page and "expected &lt;match&gt;" in page
    assert "| book | PASS | FAIL | FAIL |" in board
    assert "| poster | PASS | — | PASS |" in board


def test_partial_validation_explains_omissions_without_assuming_missing_gates(
    tmp_path: Path,
) -> None:
    make_suite(tmp_path)
    task = {
        "valid": True,
        "tests": [{"name": "test_outputs.py::trim", "level": "medium", "passed": True}],
        "nop": [{"name": "test_outputs.py::trim", "level": "medium", "passed": False}],
        "omissions": {"01-cut": ["test_outputs.py::trim"], "02-glue": []},
    }
    write(tmp_path / "results/validation.json", {"valid": True, "tasks": {"poster": task}})
    build(tmp_path)
    page = (tmp_path / REPORT).read_text()
    assert 'data-label="NOP">FAIL' in page and 'data-label="Oracle">PASS' in page
    assert "01-cut" in page and "02-glue" not in page
    assert "| book | — |" in (tmp_path / "LEADERBOARD.md").read_text()


def test_audit_shows_disagreement_instability_and_undefined_statistics(tmp_path: Path) -> None:
    write(
        tmp_path / "results/judge_audit.json",
        {
            "n": 4,
            "kappa": -0.25,
            "agreement": 0.25,
            "model": "Judge & co",
            "reviewed": 5,
            "abstentions": 1,
            "confusion": {"timeout": {"timeout": 1, "partial-fix": 3}},
            "per_category": {"timeout": {"support": 4, "precision": None, "recall": 0.25}},
            "position_bias": {"n": 5, "stability": 0.2, "control": 0.8},
            "self_consistency": {"n": 5, "stability": 0.6},
            "verbosity_bias": {"n": 4, "error_correlation": 0.34, "by_category": {"timeout": -0.6}},
            "limitations": ["Very small <sample>"],
        },
    )
    build(tmp_path)
    page = (tmp_path / REPORT).read_text()
    for text in (
        "Judge &amp; co",
        "-0.250",
        "-0.600",
        "0.340",
        "Very small &lt;sample&gt;",
        "reordering categories 20.0%",
        "control 80.0%",
        "self-consistency 60.0%",
        'data-label="Precision">—',
        'data-label="partial-fix">3',
    ):
        assert text in page
    assert "κ -0.250" in (tmp_path / "LEADERBOARD.md").read_text()


def test_all_abstentions_are_not_a_pending_audit(tmp_path: Path) -> None:
    write(tmp_path / "results/judge_audit.json", {"n": 0, "reviewed": 2, "abstentions": 2})
    build(tmp_path)
    assert "abstentions 2" in (tmp_path / REPORT).read_text()
    assert "κ undefined" in (tmp_path / "LEADERBOARD.md").read_text()


@pytest.mark.parametrize(
    "body",
    [
        "unmarked",
        f"inside {BEGIN}\n{END}",
        f"{END}\n{BEGIN}",
        f"{BEGIN}\n{BEGIN}\n{END}",
    ],
)
def test_unmarked_or_ambiguous_documents_are_untouched(tmp_path: Path, body: str) -> None:
    readme = tmp_path / "README.md"
    readme.write_text(body)
    update_readme(tmp_path)
    assert readme.read_text() == body


def test_missing_and_partial_records_never_imply_zero_scores(tmp_path: Path) -> None:
    readme = tmp_path / "README.md"
    readme.write_bytes(f"Intro\r\n{BEGIN}\r\n{END}\r\nEnd".encode())
    bad_manifest = tmp_path / "tasks/invalid/task.toml"
    bad_manifest.parent.mkdir(parents=True)
    bad_manifest.write_text("unparseable")
    (tmp_path / RUNS / "aborted").mkdir(parents=True)
    (tmp_path / RUNS / ".placeholder").write_text("not a run")
    write(tmp_path / RUNS / "incomplete/summary.json", {})
    write(
        tmp_path / RUNS / "old/summary.json",
        {
            "agent": "old",
            "run_id": "archive",
            "metrics": {"tasks": 1},
        },
    )
    build(tmp_path)
    page = (tmp_path / REPORT).read_text()
    assert "Invalid task manifest" in page and "No summary for aborted" in page
    assert "No metrics for incomplete" in page and "Unspecified" in page
    assert "No reproduction command was recorded" in (tmp_path / "LEADERBOARD.md").read_text()
    assert "0.0%" not in page
    assert readme.read_bytes().endswith(f"\r\n{END}\r\nEnd".encode())
    assert b"\n" not in readme.read_bytes().replace(b"\r\n", b"")


@pytest.mark.parametrize("raw", ["[]", "{"])
def test_corrupt_json_does_not_overwrite_existing_report(tmp_path: Path, raw: str) -> None:
    build(tmp_path)
    path = tmp_path / REPORT
    original = path.read_bytes()
    (tmp_path / "results/validation.json").write_text(raw)
    with pytest.raises(ValueError, match="validation.json"):
        build(tmp_path)
    assert path.read_bytes() == original

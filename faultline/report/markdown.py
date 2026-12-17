"""Present the recorded outcomes as GitHub tables and reproducible commands."""

import re
from html import escape
from pathlib import Path

from .evidence import MISSING, PENDING, Evidence, Run, gate_row, interval, percent

BEGIN = "<!-- BEGIN EVIDENCE -->"
END = "<!-- END EVIDENCE -->"


def _text(value: object) -> str:
    """Keep untrusted identifiers and commands inside their own table cell."""
    text = escape(str(value), quote=False).replace("|", "&#124;")
    text = " ".join(text.splitlines())
    return re.sub(r"([\\`*_[\]~])", r"\\\1", text)


def _table(headers: list[str], rows: list[list[object]]) -> str:
    def line(values: list[object]) -> str:
        return "| " + " | ".join(_text(value) for value in values) + " |"

    return "\n".join([line(list(headers)), line(["---"] * len(headers)), *map(line, rows)])


def _scores(runs: list[Run]) -> str:
    if not runs:
        return PENDING
    headers = [
        "Agent",
        "Run ID",
        "Scope",
        "Suite hash",
        "Tasks",
        "Attempts per task",
        "Pass@1",
        "Pass@k",
        "k",
        "Mean reward",
        "95% bootstrap CI",
    ]
    rows: list[list[object]] = []
    recipes = []
    for run in runs:
        info, stats = run.summary, run.metrics
        rows.append(
            [
                info["agent"],
                info["run_id"],
                run.scope,
                info.get("suite_hash", MISSING)[:12],
                stats.get("tasks", MISSING),
                info.get("attempts", MISSING),
                percent(stats.get("pass_at_1")),
                percent(stats.get("pass_at_k")),
                stats.get("k", MISSING),
                percent(stats.get("mean_reward")),
                interval(stats),
            ]
        )
        command = info.get("command")
        if command:
            # Extend the fence when a command contains Markdown delimiters.
            fence = "`" * max(3, 1 + max(map(len, re.findall(r"`+", command)), default=0))
            recipes.append(f"**{_text(info['run_id'])}**\n\n{fence}sh\n{command}\n{fence}")
    caveat = (
        "Each row represents one run. Compare only matching suite hashes and attempt budgets. "
        "The interval resamples tasks with all their attempts. Small suites can give narrow "
        "or even zero-width intervals. The dash marks missing measurements."
    )
    if not recipes:
        recipes.append("No reproduction command was recorded.")
    return "\n\n".join([_table(headers, rows), caveat, "### Reproduction commands", *recipes])


def _validation(data: Evidence) -> str:
    if not data.validation:
        return "TBD (run: make validate)"
    rows: list[list[object]] = [[name, *gate_row(data, name)] for name in data.task_names]
    return _table(["Task", *data.gates, "Overall"], rows)


def _audit(data: Evidence) -> str:
    audit = data.audit
    if not audit.get("n") and not audit.get("reviewed"):
        return (
            "Judge agreement is unmeasured. Paired human labels and judge predictions are pending."
        )
    kappa = audit.get("kappa")
    score = "undefined" if kappa is None else f"{kappa:.3f}"
    return (
        f"Paired labels {_text(audit['n'])} · Cohen’s κ {score} · "
        f"agreement {percent(audit.get('agreement'))} · "
        f"stable after category reordering {percent(audit.get('position_bias', {}).get('stability'))} · "
        f"self-consistency {percent(audit.get('self_consistency', {}).get('stability'))}. "
        "[Inspect the audit and bias checks](results/report/index.html#audit)."
    )


def leaderboard(data: Evidence) -> str:
    sections = [
        "# Faultline runs",
        "The list keeps each run separate, including demos and subsets. "
        "[Open the full report](results/report/index.html) for breakdowns and failure examples.",
        *[_text(w) for w in data.warnings],
        "## Results",
        _scores(data.runs),
        "## Judge audit",
        _audit(data),
        "## Task validation",
        _validation(data),
    ]
    return "\n\n".join(sections) + "\n"


def readme_block(data: Evidence) -> str:
    tasks: list[list[object]] = [
        [spec.slug, spec.domain, spec.difficulty, spec.bug_count, spec.expected_tests]
        for spec in data.specs
    ]
    suite = _table(["Task", "Domain", "Difficulty", "Bugs", "Expected tests"], tasks)
    runs = [run for run in data.runs if run.scope == "Full suite"]
    return "\n\n".join(
        [
            "## Task suite",
            suite if tasks else "No valid task manifests found.",
            *[_text(w) for w in data.warnings],
            "## Validation",
            _validation(data),
            "## Full-suite results",
            _scores(runs),
            "[All runs, including demos and subsets](LEADERBOARD.md)",
            "## Judge audit",
            _audit(data),
        ]
    )


def write_readme(path: Path, data: Evidence) -> None:
    """Only replace one unambiguous, line-delimited region. Preserve surrounding bytes."""
    if not path.is_file():
        return
    lines = path.read_bytes().decode("utf-8").splitlines(keepends=True)
    tokens = [line.rstrip("\r\n") for line in lines]
    if tokens.count(BEGIN) != 1 or tokens.count(END) != 1:
        return
    start = tokens.index(BEGIN)
    stop = tokens.index(END)
    if start >= stop:
        return
    newline = "\r\n" if lines[start].endswith("\r\n") else "\n"
    body = f"\n{readme_block(data)}\n\n".replace("\n", newline)
    lines[start + 1 : stop] = [body]
    path.write_bytes("".join(lines).encode("utf-8"))

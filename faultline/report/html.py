"""Render the report offline. Escape every field that comes from a run or a task."""

from html import escape
from pathlib import Path
from string import Template

from .evidence import MISSING, PENDING, Evidence, Record, Run, gate_row, interval, percent, status

TEMPLATES = Path(__file__).parent / "templates"


def text(value: object) -> str:
    return escape(str(value)) if value is not None else MISSING


def _number(value: float | None, spec: str) -> str:
    return MISSING if value is None else format(value, spec)


def _table(title: str, headers: list[str], rows: list[list[str]], kind: str = "") -> str:
    """Table cells can contain trusted markup. Headers and captions are plain text."""
    head = "".join(f'<th scope="col">{text(label)}</th>' for label in headers)
    body = []
    for name, *values in rows:
        cells = "".join(
            f'<td data-label="{text(label)}">{value}</td>'
            for label, value in zip(headers[1:], values, strict=True)
        )
        body.append(f'<tr><th scope="row">{name}</th>{cells}</tr>')
    return (
        f'<div class="scroll {kind}" role="region" aria-label="{text(title)}" tabindex="0">'
        f'<table><caption class="sr">{text(title)}</caption><thead><tr>{head}</tr></thead>'
        f"<tbody>{''.join(body)}</tbody></table></div>"
    )


def _meter(stats: Record) -> str:
    """An interval on a fixed 0–100% scale. The adjacent text carries the same values."""
    mean = stats.get("mean_reward")
    if mean is None:
        return MISSING
    bounds = stats.get("ci95") or [mean, mean]
    left, right = bounds
    style = f"--mean:{mean:.5%};--low:{left:.5%};--high:{right:.5%}"
    return (
        f'<span class="reward">{percent(mean)}</span>'
        f'<span class="plot" aria-hidden="true" style="{style}"><i></i></span>'
    )


def _scope(run: Run) -> str:
    cls = "complete" if run.scope == "Full suite" else "partial"
    return f'<span class="scope {cls}">{run.scope}</span>'


def _comparison(runs: list[Run]) -> str:
    if not runs:
        return f'<p class="empty">No completed runs. <code>{PENDING}</code></p>'
    rows = []
    for index, run in enumerate(runs):
        info, stats = run.summary, run.metrics
        label = (
            f'<a href="#run-{index}">{text(info["agent"])} <span aria-hidden="true">↘</span></a>'
            f'<code class="id">{text(info["run_id"])}</code>'
        )
        suite = f'{_scope(run)}<code class="id">{text(info.get("suite_hash", "")[:12])}</code>'
        rows.append(
            [
                label,
                suite,
                text(stats.get("tasks")),
                percent(stats.get("pass_at_1")),
                f"{percent(stats.get('pass_at_k'))} <small>k={text(stats.get('k'))}</small>",
                _meter(stats),
                interval(stats),
            ]
        )
    headers = ["Agent / Run", "Scope / Hash", "Tasks", "Pass@1", "Pass@k", "Mean reward", "95% CI"]
    return _table("Run comparison", headers, rows, "comparison")


def _breakdown(stats: Record, field: str) -> str:
    groups = stats.get(f"by_{field}", {})
    if not groups:
        return ""
    order = {"easy": 0, "medium": 1, "hard": 2}
    rows = []
    for name in sorted(groups, key=lambda key: (order.get(key, 3), key)):
        group = groups[name]
        rows.append(
            [
                text(name),
                text(group.get("tasks")),
                text(group.get("attempts")),
                percent(group.get("pass_at_1")),
                percent(group.get("pass_at_k")),
                _meter(group),
                interval(group),
            ]
        )
    headers = [field.title(), "Tasks", "Attempts", "Pass@1", "Pass@k", "Mean reward", "95% CI"]
    return _table(f"Scores by {field}", headers, rows, "groups")


def _resources(stats: Record) -> str:
    medians, rates = stats.get("medians", {}), stats.get("rates", {})
    values = [
        _number(medians.get("steps"), "g"),
        _number(medians.get("wall_sec"), ".3f"),
        _number(medians.get("tokens"), ",g"),
        _number(medians.get("cost_usd"), ".6f"),
        *[percent(rates.get(key)) for key in ("timeout", "crash", "tampering")],
    ]
    labels = ["Steps", "Wall time (s)", "Tokens", "Cost (USD)", "Timeout", "Crash", "Tampering"]
    pairs = "".join(
        f"<div><dt>{label}</dt><dd>{value}</dd></div>"
        for label, value in zip(labels, values, strict=True)
    )
    return f'<h4>Median resource use and failure rates</h4><dl class="facts">{pairs}</dl>'


def _failures(run: Run) -> str:
    counts = run.summary.get("failures")
    if counts is None:
        return "<p>No failure classification was recorded.</p>"
    if not counts:
        return "<p>No failed attempts recorded.</p>"
    rows = []
    for category, count in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
        case = run.examples.get(category)
        sample = "No example available"
        if case:
            step = f" · step {text(case['step'])}" if case.get("step") is not None else ""
            source = f" · {text(case['source'])}" if case.get("source") else ""
            evidence = text(case.get("evidence"))
            sample = (
                f"<code>{text(case.get('task'))}</code> · attempt {text(case.get('attempt'))}"
                f"{step} · {percent(case.get('reward'))} reward{source}"
                f'<span class="example">{evidence}</span>'
            )
        rows.append([text(category), text(count), sample])
    return _table(
        "Failed attempts", ["Category", "Count", "One recorded example"], rows, "failures"
    )


def _details(index: int, run: Run) -> str:
    info, stats = run.summary, run.metrics
    tasks = ", ".join(text(value) for value in info.get("tasks", [])) or MISSING
    return f"""
    <article id="run-{index}">
      <div class="row"><h3>{text(info["agent"])}</h3>{_scope(run)}</div>
      <code class="run-id">{text(info["run_id"])}</code>
      <p>Attempts {text(stats.get("attempts"))} · tasks {text(stats.get("tasks"))}
        · k={text(stats.get("k"))} · seed {text(info.get("seed"))}</p>
      {_resources(stats)}
      <h4>Task breakdown</h4>
      {_breakdown(stats, "difficulty")}
      <details><summary>Scores by domain</summary>{_breakdown(stats, "domain")}</details>
      <h4>Failure analysis</h4>{_failures(run)}
      <details><summary>Reproduce this run</summary>
        <pre><code>{text(info.get("command"))}</code></pre>
        <p><b>Tasks</b> {tasks}</p>
        <p><b>Suite hash</b> <code>{text(info.get("suite_hash"))}</code></p>
      </details>
    </article>"""


def _status(value: str) -> str:
    return f'<span class="status {value}">{value}</span>'


def _witnesses(record: Record) -> str:
    """Connect each graded behavior to its baseline and omitted-patch observations."""
    if not record.get("tests"):
        return ""
    baseline = {case["name"]: case.get("passed") for case in record.get("nop", [])}
    omissions = record.get("omissions", {})
    rows = []
    for case in record["tests"]:
        name = case["name"]
        missing = [text(patch) for patch, failed in omissions.items() if name in failed]
        rows.append(
            [
                f"<code>{text(name.removeprefix('test_outputs.py::'))}</code>",
                text(case.get("level")),
                status(baseline.get(name)),
                status(case.get("passed")),
                ", ".join(missing) or MISSING,
            ]
        )
    return (
        "<p>A valid test fails on NOP and passes on the oracle. The last column lists "
        "patches whose individual removal caused that test to fail.</p>"
        + _table(
            "Baseline and omission checks",
            ["Test", "Level", "NOP", "Oracle", "Removed patches"],
            rows,
        )
    )


def _validation(data: Evidence) -> str:
    if not data.validation:
        return '<p class="empty">Validation pending. <code>TBD (run: make validate)</code></p>'
    rows = []
    checks = []
    for task in data.task_names:
        rows.append([text(task), *map(_status, gate_row(data, task))])
        record = data.validation.get(task, {})
        if not record:
            continue
        reasons = "".join(
            f"<li><b>{text(name)}</b> {text(entry.get('reason'))}</li>"
            for name, entry in record.get("gates", {}).items()
        )
        checks.append(
            f"<details><summary>{text(task)}</summary><ul>{reasons}</ul>"
            f"{_witnesses(record)}"
            f"<p>Task digest <code>{text(record.get('digest'))}</code></p></details>"
        )
    matrix = _table("Validation gates", ["Task", *data.gates, "Overall"], rows, "validation")
    return matrix + "<h3>Gate evidence</h3>" + "".join(checks)


def _audit(audit: Record) -> str:
    if not audit.get("n") and not audit.get("reviewed"):
        return (
            '<p class="empty">Awaiting paired human labels and judge predictions. '
            "Agreement, category-level accuracy and bias remain unmeasured.</p>"
        )
    position = audit.get("position_bias", {})
    repeats = audit.get("self_consistency", {})
    lengths = audit.get("verbosity_bias", {})
    header = f"""
        <p>Model <code>{text(audit.get("model"))}</code> ·
        reviewed {text(audit.get("reviewed"))} · abstentions {text(audit.get("abstentions"))}</p>
        <p><b>{text(audit["n"])}</b> paired labels ·
        Cohen’s κ <b>{_number(audit.get("kappa"), ".3f")}</b> ·
        agreement <b>{percent(audit.get("agreement"))}</b></p>
        <h3>Bias and stability</h3>
        <p>Stable after reordering categories {percent(position.get("stability"))}
        (n={text(position.get("n"))}) · unchanged-order control {percent(position.get("control"))} ·
        self-consistency {percent(repeats.get("stability"))} (n={text(repeats.get("n"))}).</p>
        <p>Length r measures the correlation between trajectory length and each category
        (n={text(lengths.get("n"))}). Its correlation with judge error is
        {_number(lengths.get("error_correlation"), ".3f")}. Correlation alone cannot establish bias.
        A dash marks missing data or an undefined statistic.</p>"""
    rows = [
        [
            text(label),
            text(group.get("support")),
            percent(group.get("precision")),
            percent(group.get("recall")),
            _number(lengths.get("by_category", {}).get(label), ".3f"),
            _number(lengths.get("human_by_category", {}).get(label), ".3f"),
        ]
        for label, group in sorted(audit.get("per_category", {}).items())
    ]
    metrics = _table(
        "Category agreement",
        ["Category", "Support", "Precision", "Recall", "Judge length r", "Human length r"],
        rows,
    )
    confusion = audit.get("confusion", {})
    predictions = sorted({label for counts in confusion.values() for label in counts})
    grid = [
        [text(actual), *(text(counts.get(pred)) for pred in predictions)]
        for actual, counts in sorted(confusion.items())
    ]
    matrix = _table("Human rows and judge columns", ["Human / Judge", *predictions], grid)
    notes = "".join(f"<li>{text(note)}</li>" for note in audit.get("limitations", []))
    return f"{header}{metrics}<h3>Confusion matrix</h3>{matrix}<ul>{notes}</ul>"


def render(data: Evidence) -> str:
    page = Template((TEMPLATES / "report.html").read_text(encoding="utf-8"))
    passed = sum(task.get("valid") is True for task in data.validation.values())
    total = len(data.task_names)
    count = f"{passed} / {total}" if data.validation else "Pending"
    warnings = "".join(f'<p class="warning">{text(note)}</p>' for note in data.warnings)
    return page.substitute(
        css=(TEMPLATES / "report.css").read_text(encoding="utf-8"),
        count=count,
        runs=len(data.runs),
        overview=_comparison(data.runs),
        warnings=warnings,
        validation=_validation(data),
        audit=_audit(data.audit),
        details="".join(_details(i, run) for i, run in enumerate(data.runs))
        or "<p>No attempts to inspect yet.</p>",
    )

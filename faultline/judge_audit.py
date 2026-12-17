"""Compare independently supplied labels with a judge and probe its stability."""

import argparse
import csv
import hashlib
import json
import os
import random
import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from statistics import correlation

from pydantic import BaseModel, ConfigDict, Field

from .agents.llm import chat_text
from .taxonomy import CATEGORIES, Chat, Prediction, Record, build_prompt, judge

COLUMNS = ("run_id", "task", "attempt", "category", "step", "notes")
RUNS = Path("results/runs")
REPORT = Path("results/judge_audit.json")


def _ratio(top: int, bottom: int) -> float | None:
    return top / bottom if bottom else None


def agreement(truth: list[str], predicted: list[str]) -> Record:
    """Compute nominal Cohen's kappa. Rows are human labels, columns are predictions."""
    n = len(truth)
    counts = Counter(zip(truth, predicted, strict=True))
    actual, assigned = Counter(truth), Counter(predicted)
    if (actual.keys() | assigned.keys()).difference(CATEGORIES):
        raise ValueError("unknown category in agreement data")
    matched = sum(counts[c, c] for c in CATEGORIES)
    chance = sum(actual[c] * assigned[c] for c in CATEGORIES)
    return {
        "n": n,
        "agreement": _ratio(matched, n),
        "kappa": _ratio(matched * n - chance, n * n - chance),
        "confusion": {c: {d: counts[c, d] for d in CATEGORIES} for c in CATEGORIES},
        "per_category": {
            c: {
                "support": actual[c],
                "precision": _ratio(counts[c, c], assigned[c]),
                "recall": _ratio(counts[c, c], actual[c]),
            }
            for c in CATEGORIES
        },
    }


@dataclass(frozen=True)
class Case:
    """Keep the review label separate from the evidence passed to the judge."""

    key: str
    human: str
    result: Record
    events: list[Record]

    def digest(self) -> str:
        return hashlib.sha256(build_prompt(self.result, self.events).encode()).hexdigest()

    def order(self, seed: int) -> tuple[str, ...]:
        rng = random.Random(f"{seed}/{self.key}")
        names = list(CATEGORIES)
        rng.shuffle(names)
        order = tuple(names)
        return order if order != CATEGORIES else order[1:] + order[:1]

    def length(self) -> int:
        return sum(len(e[field]) for e in self.events for field in ("command", "stdout", "stderr"))


class Trials(BaseModel):
    """One independently replayable set of judge outputs for a single attempt."""

    model_config = ConfigDict(strict=True, extra="forbid")
    key: str
    model: str = Field(min_length=1)
    seed: int
    prompt_sha256: str
    samples: list[Prediction] = Field(min_length=3, max_length=3)
    shuffled: Prediction

    def verify(self, case: Case) -> None:
        if self.key != case.key or self.prompt_sha256 != case.digest():
            raise ValueError(f"predictions do not match the recorded case {case.key}")
        for draw in [*self.samples, self.shuffled]:
            draw.verify(case.events)


def sample(case: Case, chat: Chat, model: str, seed: int) -> Trials:
    """Make three regular calls and one with permuted rubric descriptions."""
    return Trials(
        key=case.key,
        model=model,
        seed=seed,
        prompt_sha256=case.digest(),
        samples=[judge(case.result, case.events, chat) for _ in range(3)],
        shuffled=judge(case.result, case.events, chat, case.order(seed)),
    )


def _association(lengths: list[int], labels: list[bool]) -> float | None:
    if len(set(lengths)) < 2 or len(set(labels)) < 2:
        return None
    return correlation(lengths, [int(label) for label in labels])


def audit(cases: list[Case], trials: list[Trials]) -> Record:
    """Use the first draw for agreement. The other draws never select a winner."""
    inputs = {case.key: case for case in cases}
    if not cases or len(inputs) != len(cases):
        raise ValueError("provide at least one case and label each case only once")
    if len(trials) != len(cases) or {row.key for row in trials} != inputs.keys():
        raise ValueError("need exactly one prediction row per reviewed attempt")
    if len({(row.model, row.seed) for row in trials}) != 1:
        raise ValueError("do not pool models or permutation seeds")

    truth: list[str] = []
    predicted: list[str] = []
    lengths: list[int] = []
    positions = repeats = control = 0
    for row in trials:
        case = inputs[row.key]
        row.verify(case)
        first, second, third = (p.category for p in row.samples)
        positions += first == row.shuffled.category
        repeats += first == second == third
        control += first == second
        if first is not None:
            truth.append(case.human)
            predicted.append(first)
            lengths.append(case.length())

    n = len(cases)
    notes = [
        "These judgments cover reviewed attempts with commands. Rule-based labels are excluded.",
        "Order sensitivity includes sampling noise. Compare the unchanged-order control.",
        "Length associations are descriptive and may reflect the mix of tasks or human labels.",
    ]
    if len(truth) < n:
        notes.append("Abstentions count in stability but are excluded from agreement and length.")
    if len(set(lengths)) < 2:
        notes.append("Too little variation to estimate a length association.")
    disagreements = sorted({a for a, b in zip(truth, predicted, strict=True) if a != b})
    if disagreements:
        notes.append(
            "Observed disagreement on human labels including " + ", ".join(disagreements) + "."
        )
    return {
        **agreement(truth, predicted),
        "model": trials[0].model,
        "seed": trials[0].seed,
        "reviewed": n,
        "abstentions": n - len(truth),
        "position_bias": {"n": n, "stability": positions / n, "control": control / n},
        "self_consistency": {"n": n, "stability": repeats / n},
        "verbosity_bias": {
            "n": len(predicted),
            "by_category": {
                c: _association(lengths, [p == c for p in predicted]) for c in CATEGORIES
            },
            "human_by_category": {
                c: _association(lengths, [a == c for a in truth]) for c in CATEGORIES
            },
            "error_correlation": _association(
                lengths, [a != b for a, b in zip(truth, predicted, strict=True)]
            ),
        },
        "limitations": notes,
    }


def _folder(*parts: str) -> Path:
    if not all(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", part) for part in parts):
        raise ValueError("invalid attempt path")
    path = RUNS.joinpath(*parts)
    if not path.resolve().is_relative_to(RUNS.resolve()):
        raise ValueError("attempt path escapes results")
    return path


def prepare(run_id: str, destination: Path) -> None:
    """Produce a blank review sheet without revealing predictions."""
    rows = []
    for path in sorted(_folder(run_id).glob("*/*/result.json")):
        result = json.loads(path.read_text(encoding="utf-8"))
        if not result["solved"] and result["steps"]:
            rows.append((run_id, path.parent.parent.name, path.parent.name, "", "", ""))
    if not rows:
        raise ValueError("no failed attempts with recorded commands in this run")
    with destination.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(COLUMNS)
        writer.writerows(rows)


def load_cases(labels: Path) -> list[Case]:
    cases: list[Case] = []
    with labels.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != list(COLUMNS):
            raise ValueError("use the columns from labels/template.csv")
        for row in reader:
            folder = _folder(row["run_id"], row["task"], row["attempt"])
            key = folder.relative_to(RUNS).as_posix()
            result = json.loads((folder / "result.json").read_text(encoding="utf-8"))
            lines = (folder / "trajectory.jsonl").read_text(encoding="utf-8").splitlines()
            events = [json.loads(line) for line in lines]
            if result["solved"] or row["category"] not in CATEGORIES:
                raise ValueError(f"{key}: expected a labelled failure")
            if not any(event["step"] == int(row["step"]) for event in events):
                raise ValueError(f"{key}: reviewer must cite a recorded step")
            cases.append(Case(key, row["category"], result, events))
    if not cases or len({case.key for case in cases}) != len(cases):
        raise ValueError("expected distinct labelled attempts")
    return cases


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--prepare", metavar="RUN_ID", help="generate an empty review sheet")
    source.add_argument("--predictions", type=Path, help="read a saved JSONL archive offline")
    source.add_argument("--judge", action="store_true", help="send evidence to a configured model")
    parser.add_argument("--labels", type=Path, default=Path("labels/review.csv"))
    parser.add_argument("--save", type=Path, default=Path("results/judge_predictions.jsonl"))
    parser.add_argument("--seed", type=int, default=42, help="permutation seed for --judge")
    args = parser.parse_args(argv)
    try:
        if args.prepare is not None:
            prepare(args.prepare, args.labels)
            print(f"Wrote {args.labels}")
            return 0
        cases = load_cases(args.labels)
        if args.judge:
            model = os.environ.get("FAULTLINE_MODEL")
            if not model or args.save.exists():
                raise ValueError("set FAULTLINE_MODEL and select an unused --save path")
            trials = [sample(case, chat_text, model, args.seed) for case in cases]
            with args.save.open("x", encoding="utf-8") as stream:
                for row in trials:
                    print(row.model_dump_json(), file=stream)
        else:
            lines = args.predictions.read_text(encoding="utf-8").splitlines()
            trials = [Trials.model_validate_json(line) for line in lines]
        report = audit(cases, trials)
        REPORT.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    except (KeyError, OSError, TypeError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))
    print(f"Wrote {REPORT} ({report['n']} paired labels)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

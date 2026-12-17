# Faultline

An original debugging benchmark for coding agents that records the evidence behind each score and each failure label.

[![CI](https://github.com/Dhruvpatel2684/faultline/actions/workflows/ci.yml/badge.svg)](https://github.com/Dhruvpatel2684/faultline/actions/workflows/ci.yml)
[![License MIT](https://img.shields.io/badge/license-MIT-16816a)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-376d96)](pyproject.toml)

[Open the offline report](results/report/index.html) · [Browse runs](LEADERBOARD.md) · [Inspect the gate evidence](results/validation.json)

> Demo recording placeholder. Add a short capture of `make demo` and the resulting HTML report here.

## Why this exists

- **Task validity.** An empty attempt must fail every case. The reference repair must pass repeatedly. Removing any one repair must cost credit.
- **Contamination resistance.** Each exercise has original code and fixtures. A worker sees the ticket and application. A separate container receives the private grading mount after the worker exits.
- **Failure analysis.** Inspect the command history, weighted outcomes and supporting evidence for each label. The classifier can abstain. A separate audit measures agreement against human decisions.

## Quickstart

From a checkout with Python 3.11 or later, Make and a running Linux Docker engine or Docker Desktop, run these commands. Initial package and image builds need internet access. The exercises run offline without model keys.

```sh
make setup
make validate
make demo
```

The demo validates the ledger and CSV exercises, runs both controls and opens `results/report/index.html`. Set `FAULTLINE_NO_OPEN=1` for headless use. To try the built-in partial attempts, run `make eval AGENT=scripted` followed by `make report`. Activate the environment with `. .venv/bin/activate` before using the bare `faultline` command.

## RTL debugging exercise

Why can a FIFO pass a full-queue replacement test and still lose a byte? Try the
[SystemVerilog ticket](rtl/fifo/instruction.md) or [replay the failure](rtl/fifo/)
with `make rtl`. Run `make rtl-synth` to check the synthesized design too.
This optional exercise runs separately from the eight scored software tasks.

## How a run works

```mermaid
flowchart LR
  T[Task contract and ticket] --> S[Offline Docker sandbox]
  S --> A[Agent adapter]
  A -->|Frozen application| G[Fresh pytest grader]
  G --> F[Failure taxonomy]
  A -->|Command trajectory| F
  G --> R[HTML and Markdown report]
  F --> R
  H[Human labels] --> J[Optional judge audit]
  J --> R
```

Start with [one ticket](tasks/ledger-rounding-drift/instruction.md). Compare its [behavior checks](tasks/ledger-rounding-drift/tests/test_outputs.py) with the [independent reference edits](tasks/ledger-rounding-drift/solution/patches/). Run `make negative` to watch damaged copies fail each gate.

The recorded agents are controls. The scripted attempt repairs one aspect of each application. A positive reward alongside zero fully solved tasks shows exactly what the all-or-nothing metric misses. No model results are claimed.

<!-- BEGIN EVIDENCE -->

## Task suite

| Task | Domain | Difficulty | Bugs | Expected tests |
| --- | --- | --- | --- | --- |
| config-merge-precedence | Configuration | medium | 3 | 10 |
| cron-dst-skip | Scheduling | hard | 3 | 10 |
| csv-ingest-quoting | Data ingestion | easy | 3 | 10 |
| ledger-rounding-drift | Double-entry accounting | medium | 3 | 10 |
| make-incremental-build | Build systems | medium | 3 | 10 |
| semver-prerelease-order | Dependency resolution | medium | 3 | 10 |
| sqlite-migration-order | Databases | hard | 3 | 10 |
| token-bucket-burst | Rate limiting | medium | 3 | 10 |

## Validation

| Task | schema | build | nop | oracle | determinism | necessity | isolation | alignment | collection | leak | Overall |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| config-merge-precedence | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| cron-dst-skip | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| csv-ingest-quoting | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| ledger-rounding-drift | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| make-incremental-build | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| semver-prerelease-order | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| sqlite-migration-order | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS |
| token-bucket-burst | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PASS |

## Full-suite results

| Agent | Run ID | Scope | Suite hash | Tasks | Attempts per task | Pass@1 | Pass@k | k | Mean reward | 95% bootstrap CI |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| oracle | 20261217T062158Z-oracle-8cdd9b9b | Full suite | b8419bbd275d | 8 | 3 | 100.0% | 100.0% | 3 | 100.0% | 100.0% – 100.0% |
| nop | 20261217T062125Z-nop-cbe84d2d | Full suite | b8419bbd275d | 8 | 3 | 0.0% | 0.0% | 3 | 0.0% | 0.0% – 0.0% |
| scripted | 20261217T062047Z-scripted-8d298e0a | Full suite | b8419bbd275d | 8 | 3 | 0.0% | 0.0% | 3 | 21.25% | 16.25% – 26.25% |

Each row represents one run. Compare only matching suite hashes and attempt budgets. The interval resamples tasks with all their attempts. Small suites can give narrow or even zero-width intervals. The dash marks missing measurements.

### Reproduction commands

**20261217T062158Z-oracle-8cdd9b9b**

```sh
faultline run --agent oracle --tasks config-merge-precedence,cron-dst-skip,csv-ingest-quoting,ledger-rounding-drift,make-incremental-build,semver-prerelease-order,sqlite-migration-order,token-bucket-burst --attempts 3 --seed 42 --workers 4 --max-steps 30 --max-tokens 16000 --max-cost-usd 1.0
```

**20261217T062125Z-nop-cbe84d2d**

```sh
faultline run --agent nop --tasks config-merge-precedence,cron-dst-skip,csv-ingest-quoting,ledger-rounding-drift,make-incremental-build,semver-prerelease-order,sqlite-migration-order,token-bucket-burst --attempts 3 --seed 42 --workers 4 --max-steps 30 --max-tokens 16000 --max-cost-usd 1.0
```

**20261217T062047Z-scripted-8d298e0a**

```sh
faultline run --agent scripted --tasks config-merge-precedence,cron-dst-skip,csv-ingest-quoting,ledger-rounding-drift,make-incremental-build,semver-prerelease-order,sqlite-migration-order,token-bucket-burst --attempts 3 --seed 42 --workers 4 --max-steps 30 --max-tokens 16000 --max-cost-usd 1.0
```

[All runs, including demos and subsets](LEADERBOARD.md)

## Judge audit

Judge agreement is unmeasured. Paired human labels and judge predictions are pending.

<!-- END EVIDENCE -->

[Label a failure](labels/guide.md) · [Open the blank review sheet](labels/scripted-review.csv) · [Inspect the audit protocol](docs/FAILURE_TAXONOMY.md)

## Reproduce and inspect

| Command | What to examine |
| --- | --- |
| `make list` | Available slugs, intended difficulty and domain |
| `make lint test` | Ruff formatting, lint, strict mypy and host unit tests |
| `make coverage` | Harness statement coverage and the enforced minimum |
| `make verify-results` | Recalculate run metrics and check test evidence against the validated suite |
| `make fixtures` | Byte comparisons after seeded regeneration |
| `make eval AGENT=oracle` | Reference results under `results/runs/` |
| `make eval AGENT=scripted TASKS=ledger-rounding-drift ATTEMPTS=1` | One partial attempt and its JSONL trace |
| `make report` | Offline HTML, leaderboard and this evidence section |
| `make ci` | Local CI checks with Docker, including damaged copies and permission tests |

See [how to run a human or a model](docs/AGENTS.md), the [methodology](docs/METHODOLOGY.md), [threat model](docs/THREAT_MODEL.md), [limitations](docs/LIMITATIONS.md), [decisions](docs/DECISIONS.md), [review notes](docs/REVIEW.md) and [recording script](docs/DEMO.md). Only run trusted checkouts. The validation process executes task-author scripts. Review trajectories before sharing them externally.

## Add a task

Run `make new-task SLUG=signal-lamps` and follow the [authoring checklist](docs/TASK_AUTHORING.md).

- [ ] Write the ticket, original application and reproducible fixtures.
- [ ] Add weighted behavior checks and independent reference edits.
- [ ] Pass validation, review the omission witnesses and record calibration evidence.

## Author

[Dhruv Patel](https://github.com/Dhruvpatel2684) · AI evaluation and benchmark engineering · [MIT license](LICENSE)

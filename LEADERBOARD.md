# Faultline runs

The list keeps each run separate, including demos and subsets. [Open the full report](results/report/index.html) for breakdowns and failure examples.

## Results

| Agent | Run ID | Scope | Suite hash | Tasks | Attempts per task | Pass@1 | Pass@k | k | Mean reward | 95% bootstrap CI |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| oracle | 20261217T062158Z-oracle-8cdd9b9b | Full suite | b8419bbd275d | 8 | 3 | 100.0% | 100.0% | 3 | 100.0% | 100.0% – 100.0% |
| nop | 20261217T062125Z-nop-cbe84d2d | Full suite | b8419bbd275d | 8 | 3 | 0.0% | 0.0% | 3 | 0.0% | 0.0% – 0.0% |
| scripted | 20261217T062047Z-scripted-8d298e0a | Full suite | b8419bbd275d | 8 | 3 | 0.0% | 0.0% | 3 | 21.2% | 16.2% – 26.2% |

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

## Judge audit

Judge agreement is unmeasured. Paired human labels and judge predictions are pending.

## Task validation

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

# Faultline review notes

The checklists below are interview notes. Each checkpoint links to a recorded
run. Start by tracing a single [ledger attempt](../results/runs/20261217T062047Z-scripted-8d298e0a/ledger-rounding-drift/1/result.json)
back to its [commands](../results/runs/20261217T062047Z-scripted-8d298e0a/ledger-rounding-drift/1/trajectory.jsonl).

## Phase 1 · The contract

[Initial ledger smoke test and schema checks](../results/checkpoints/phase1.txt)

- TOML is declarative. Pydantic rejects unknown keys and invalid budgets.
- The ledger has three independent sources of error. It rounds the unit before multiplication, breaks ties incorrectly and balances the wrong total.
- The contract rounds each signed extension once, then offsets posted cents.
- The expected values use hand-computed cents. Grading invokes the CLI in a fresh process for each input.
- Each patch can be removed individually. An unchanged source mismatch stops the patch driver.

## Phase 2 · Test the tests

[Ledger gates](../results/checkpoints/phase2.txt) · [Damaged copies](../results/checkpoints/broken.txt) · [Permission checks](../results/checkpoints/isolation.txt)

- Run `.venv/bin/faultline validate ledger-rounding-drift`. The pristine state receives zero and the oracle receives full credit.
- Compare complete test outcomes across three fresh repairs. Equal totals alone could hide different failing cases.
- Omitting the quantity correction loses five checks, the tie rule four, and the balancing correction three. Cases can detect more than one defect.
- `make negative` mutates disposable copies. Every gate has a failing example, including an unnecessary fourth change and a deliberately inconsistent second repair.
- The program runs as a guest of a separate pytest supervisor. The supervisor owns the private checks. The worker never receives them.

## Phase 3 · Independent task domains

[Suite gates](../results/checkpoints/phase3.txt) · [Full evidence](../results/validation.json)

- Each application has a different behavioral contract, from signed financial postings to incremental build freshness.
- The eight tasks have 80 scored cases and 24 independently removable corrections.
- Reproducible fixtures come from local generators. The clock exercises take explicit timestamps or set synthetic modification times.
- Each task passed all ten gates. Inspect `omissions` to see the actual failed test names for a missing correction.
- Difficulty is still provisional. Every task links to the run that supports its calibration note.

## Phase 4 · Interpret a score

[Control runs](../results/checkpoints/phase4.txt) · [Statistical definitions](METHODOLOGY.md)

- NOP, oracle, scripted, human and model adapters share the same protocol. The oracle alone gets a privileged callback.
- Agents run in parallel across tasks. Each attempt gets a new container, a unique result path and a deterministic attempt seed.
- The full-suite controls produced 72 attempts. Each agent ran three times per task. NOP scored zero throughout, and the oracle solved every task.
- The scripted agent solved none fully and earned 21.25% mean reward. Its 95% task-bootstrap interval was 16.25% to 26.25%. The same command sequence is repeated, so this interval reflects task composition.
- A higher test count cannot give a task more influence. Scores are normalized inside a task before averaging across tasks.

## Phase 5 · Audit the explanation

[Classifier and audit tests](../results/checkpoints/phase5.txt) · [Human review guide](../labels/guide.md)

- The classifier chooses the first supported category in the rubric or abstains. It cannot affect the score.
- A partial fix is an observable result. An agent's intent generally requires more evidence.
- The blank [scripted review sheet](../labels/scripted-review.csv) contains the failed scripted attempts. Their repetitions are correlated. Collect diverse failures before drawing conclusions about judge quality.
- The audit can replay saved predictions without a key. It pairs labels to evidence, checks cited steps and reports abstentions.
- Agreement, Cohen's kappa and bias findings remain unmeasured. The tests exercise formulas on synthetic fixtures. No human judgments or hosted-model scores have been provided.

## Phase 6 · Present the evidence

[Offline reconstruction](../results/checkpoints/phase6.txt) · [Recording script](DEMO.md)

- `make report` renders the same stored results into the [HTML report](../results/report/index.html), [leaderboard](../LEADERBOARD.md) and README.
- The report separates demos and full-suite runs, and shows suite hashes and exact replay commands.
- `make verify-results` recalculates per-attempt rewards, the attempt grid, summary statistics and failure counts from the files.
- Use the signed amounts in the ledger ticket to explain why partial credit is useful. Show the omission witness next to the scripted attempt.
- The README retains a recording placeholder. Open the local HTML file in a browser for the interactive links and expandable run details.

## Phase 7 · Reproduce independently

[Fresh checkout](../results/checkpoints/fresh.txt) · [Linux container](../results/checkpoints/linux.txt) · [Local CI](../results/checkpoints/ci.txt)

- A fresh macOS Git clone ran `make setup validate demo` with Python 3.12 and Docker Desktop. The browser launch was suppressed for unattended testing.
- A clean Linux image built from the clone ran the host harness checks offline. The Docker daemon socket was never shared with that image.
- Ruff, strict mypy, unit tests and the enforced statement coverage threshold are separate checks. Mocked provider calls keep CI independent of API keys.
- The local CI workflow also exercises the live Docker path and the damaged tasks. Hosted GitHub Actions status remains unverified until publication.
- A successful local run cannot rule out reward hacking or contamination. Review [known gaps](THREAT_MODEL.md) before evaluating unfamiliar agents.

## What failed during development

| Observation | Cause and resolution |
| --- | --- |
| An incomplete draft broke task listing. | A task folder could exist before its manifest. Listing now identifies a missing manifest and validation still rejects it. |
| The first bind-mounted grader stalled. | The host mount did not finish starting. Switching to Docker-managed test volumes removed the host path dependency. |
| SQLite failed the trusted-input digest check. | A ticket was edited during validation. A clean rerun after finishing the edit passed. |
| The first scripted trial appeared to earn nothing despite successful edits. | A direct tmpfs mount hid the changed files from the export path. The returned ledger matched the untouched hash. A Docker-managed volume and live-edit witness fixed the transfer. Discarded trials are excluded from the recorded metrics. |
| A caption test contained a literal missing from the ticket. | Review confirmed it was an example input. The ticket now includes that example. |

## Repeat the independent checks

Use a fresh checkout. The first command runs the same setup and checks as the
local CI job. The clean Linux image exercises the Python checks in a separate
environment using the pinned base image.

```sh
make setup ci
FAULTLINE_NO_OPEN=1 make demo
docker build -f tests/clean.Dockerfile -t faultline-clean:local .
docker run --rm --network none faultline-clean:local
```

## Release checklist

| Review item | Evidence and remaining scope |
| --- | --- |
| Fresh checkout | The macOS quickstart used a fresh local Git clone with a working Docker engine. The Linux container ran isolated Python checks without a host Docker socket. |
| Suite validity | All entries in [validation.json](../results/validation.json) include the gate matrix, clean outcomes, repeated reference outcomes and individual omission witnesses. |
| Controls and partial credit | The [full runs](../LEADERBOARD.md) are backed by task-level JSON and shell histories. The two privileged controls issue no shell commands, so their JSONL files are intentionally empty. |
| Integrity | The [live sandbox receipt](../results/checkpoints/isolation.txt) covers a reserved module, timeout and guest access. No finite test can demonstrate immunity to all tampering. |
| Report fidelity | Run `make verify-results` to recompute recorded rewards and summaries. Inspect the [reconstruction log](../results/checkpoints/phase6.txt). |
| Development checks | [Local CI](../results/checkpoints/ci.txt) records formatting, lint, type checks, coverage, fixtures, validation and negative tests. A hosted run is still pending. |
| Originality | The exercise code, fixtures, tickets and grading cases were authored for this suite. No external task collection, private project or client dataset was imported. Similar bug patterns may occur independently elsewhere. |
| Documentation and video | The README links the methodology, authoring guide, limitations, threat model, failure taxonomy, decisions and narration. The author will record the video. |
| Independent evaluation | Optional model calls and the human-label audit are pending. The current evidence cannot establish model ability or judge reliability. |

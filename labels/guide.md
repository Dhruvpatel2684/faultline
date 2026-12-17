# Label a failure without seeing the judge's answer

Choose the review population before looking at predictions. Record how you
selected tasks, runs and attempts. Include a range of domains and trajectory
lengths. Keep any development sample separate from a final audit sample.

## Prepare a sheet

From the repository root, set `RUN_ID` to a directory name under
`results/runs/`. This command creates a new CSV without overwriting an
existing sheet.

```sh
.venv/bin/python -m faultline.judge_audit --prepare "$RUN_ID" --labels labels/review.csv
```

Only unsuccessful attempts with commands can be cited. An empty NOP run
has no command to judge. The [blank template](template.csv) can also be
used to combine distinct attempts from multiple runs.

## Make the human decision

1. Open `results/runs/<run_id>/<task>/<attempt>/trajectory.jsonl` and read
   the corresponding ticket. In `result.json` inspect only the instruction,
   status, reward, tests and baseline passes. Hide the classification.
2. Apply the [ordered rubric](../docs/FAILURE_TAXONOMY.md). Enter one exact
   category name and the positive integer step that best supports it. For a
   terminal outcome, cite the last relevant command and note the status.
3. In `notes`, record a short reason and any uncertainty. Keep identifiers
   unchanged. Avoid pasting sensitive output. If evidence is insufficient,
   set that row aside and report the exclusion count and reason separately.
   Keep only fully labelled, unique attempts in the sheet used for scoring.
4. Freeze the sheet before viewing model predictions. Revisit disagreements
   in a separate analysis without editing the original reference labels.

## Run or replay an audit

To replay an existing archive offline, use the same reviewed attempts,
trajectory evidence and rubric version.

```sh
.venv/bin/python -m faultline.judge_audit --labels labels/review.csv --predictions results/judge_predictions.jsonl
make report
```

To **create** an archive, the command below sends task and trajectory
evidence to the configured provider. Review it for sensitive material first.
The adapter needs `FAULTLINE_BASE_URL`, `FAULTLINE_MODEL`, `FAULTLINE_API_KEY`,
`FAULTLINE_INPUT_USD_PER_MILLION` and `FAULTLINE_OUTPUT_USD_PER_MILLION`.
Keep API keys out of the repository. A complete audit makes four requests
per reviewed attempt. Judge calls have their own per-request limits, can
incur charges and are separate from the agent's cost. Select an unused
archive path. An invalid reply or over-budget request stops the audit.

```sh
.venv/bin/python -m faultline.judge_audit --labels labels/review.csv --judge --seed 42 --save results/judge_predictions.jsonl
make report
```

Each JSONL row identifies the attempt by `key` in `run_id/task/attempt`
form and records `model`, permutation `seed`, `prompt_sha256`, three
`samples` and one `shuffled` prediction. Each prediction has a category,
confidence and cited step. The digest binds a regular prompt to its
evidence. Replay checks the digest, categories, citations and one-to-one
pairing. The seed fixes only the description order. Provider responses
can vary across live calls.

The summary is written to `results/judge_audit.json`. Check the reviewed
count, abstentions, per-category supports and confusion matrix before
interpreting agreement. With no paired labels there is no kappa to report.
Preserve the worksheet and prediction archive for reproducibility. Review
all files for sensitive content before making them public.

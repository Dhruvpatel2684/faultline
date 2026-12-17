# Write a task that can be audited

From the checkout root run `make new-task SLUG=signal-lamps`. This creates a
draft in `tasks/signal-lamps/` and refuses to overwrite an existing directory.
The skeleton has the common build recipe, test entry point, marker definitions,
oracle driver and placeholders. Finish or move aside the draft before a full
validation run. It intentionally has no passing checks.

## Start with a contract

1. Invent a domain, original data and independent defects. Record the intended
   difficulty and provenance. Use only material you have the right to publish.
2. Write a ticket with absolute paths, valid input ranges, ordering rules,
   failure modes, encoding, streams, exit codes and examples. A person who
   sees just the ticket and initial app must be able to derive every requirement.
3. Fill in `task.toml`. Use a native TOML date, a numeric three-part version,
   integer test and defect counts, seconds, numeric CPUs, memory in MiB such
   as `"256m"`, and a PID limit. Keep `[calibration]` empty until you have a run.
4. Create a small multi-module program in `environment/app`. Supply a seeded
   `generate.py` that reconstructs committed fixtures without network or local
   time. Use explicit timestamps for scheduling and incremental-build cases.
   Each task needs 150–600 lines, two to four independent defects and a CLI.

## Separate trusted checks from the program

Write eight to fourteen behavioral cases in `tests/test_outputs.py`. Use exactly
one of `@pytest.mark.easy`, `@pytest.mark.medium` or `@pytest.mark.hard` per case.
Use every level. Compute expected values independently, including negative,
boundary and interacting inputs. Each scored case must fail before any repair.
Avoid relying on a particular implementation, import name or source substring.

Use the trusted `guest.run` helper to start the application as a separate user.
The harness supplies `guest.py` and `conftest.py` in the grading volume.
Never import code from `/app` into the supervisor. Capture both streams, pass a
short timeout and check the exit code. Run from `/app` or an isolated scratch
copy for write-heavy tools. See the [ledger checks](../tasks/ledger-rounding-drift/tests/test_outputs.py).

## Record an independently removable reference

Each `solution/patches/NN-name.json` is an array of edits for one defect.
For instance, this describes the shape of a single edit.

```json
[{"file":"module.py","before":"unique original expression","after":"new expression"}]
```

The path is relative to `/app`. Each before-string must match once, including
whitespace. Each patch must still apply without any other patch. The driver
accepts an optional patch stem to omit. Only apply it to a clean temporary
copy. The harness does this for each omission. Capture a plausible partial
attempt in `scripted.txt`, one non-interactive shell command per line, each
starting in `/app`. The script must rely only on visible files and the ticket.

## Checklist before review

- [ ] Document provenance and remove any client-specific content.
- [ ] `make fixtures` reproduces the data. `make lint test` passes.
- [ ] Read every assertion against the ticket. Resolve every reported literal.
- [ ] `.venv/bin/faultline validate signal-lamps` passes every gate. Inspect
  the per-test NOP, repeated oracle and omission witnesses in the JSON.
- [ ] `make eval AGENT=scripted TASKS=signal-lamps` records an interpretable
  partial attempt. Add its run ID and an evidence-based note to calibration.
- [ ] Revalidate the whole suite with `make validate` and regenerate the tables
  with `make report`. Test any changed scoring rule on a fresh checkout.

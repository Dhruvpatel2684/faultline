# Design decisions

## 01 · Describe tasks in strict TOML

**Context.** A malformed budget can invalidate an otherwise successful run.
A free-form dictionary is convenient, but silent coercion makes typos hard to see.

**Decision.** Parse native dates with tomllib and validate bounded resource fields,
the directory name and the expected collection count with strict Pydantic models.
Keep intended difficulty separate from evidence.

**Consequence.** A new metadata field needs a schema change. Uncalibrated tasks can
ship without inventing observations.

## 02 · Make each correction removable

**Context.** One large reference edit cannot show whether each defect matters.
Traditional diffs require a patch tool and may match with an offset.

**Decision.** Store each logical edit as exact before/after text in its own JSON
file. The trusted author script requires a single matching source fragment.
Omit a file by stem to exercise the remaining edits.

**Consequence.** Reformatting a task can make its oracle stale. Treat the resulting
failure as an instruction to review the patch. Never run the script in an agent session.

## 03 · Put the grader in a fresh container

**Context.** A single container makes it easy to share the working directory.
It also lets persistent processes and package changes alter the meaning of a pass.

**Decision.** Use separate agent and grading stages derived from a pinned
multi-platform base. Pause and export the application, remove the worker and
start the grader with a read-only tests volume. Run the candidate in a
different UID from pytest. Capture output as data.

**Consequence.** Each attempt costs additional container starts. Process
state is lost intentionally. File-based edits are the submission. Every new
task must preserve the subprocess boundary.

## 04 · Verify the submitted edit as it crosses that boundary

**Context.** Host bind mounts stalled on Docker Desktop. Docker-managed test
volumes removed that dependency. A first attempt at the writable workspace
used a plain tmpfs mounted on top of the image's application. Scripted
commands changed behavior in the worker, yet the exported ledger had the
same hash as its starting tree. The NOP and oracle controls both looked
correct because the reference was applied after export.

**Decision.** Use a Docker local volume backed by bounded tmpfs and a live
edit check. During validation, write a unique marker, freeze and export via
the regular path, verify the marker, and remove it before grading. Reject
the task when an edit disappears. Discard the invalid experimental runs.

**Consequence.** Validation exercises the transfer itself. The scripted
control now tests meaningful partial progress end to end. Platforms must
support the local volume driver and pause operation.

## 05 · Keep partial credit and full solves separate

**Context.** All-or-nothing scoring loses progress. An unweighted test count
allows many easy cases to dominate.

**Decision.** Give easy, medium and hard cases increasing integer weights.
Normalize within a task, then give each task equal weight. Report a separate
full-solve indicator and an unbiased pass-at-k estimator.

**Consequence.** The judgments encoded in weights are open to criticism.
Raw outcomes are retained so a reviewer can recompute alternative weights.

## 06 · Resample tickets

**Context.** Attempts on the same task share a program, a specification and
tests. Independent resampling of each attempt exaggerates the effective sample.

**Decision.** Resample task means with replacement using a local seeded
generator. Preserve each task's entire attempt history.

**Consequence.** Intervals reflect sensitivity to which tickets were included.
They give no direct estimate of variance across independently sampled models.

## 07 · Keep the judge optional and measurable

**Context.** Assigning every failure to a model-generated narrative can
hide both uncertainty and bias. Human review alone does not scale.

**Decision.** Use deterministic signals first and permit abstention. Keep
model calls opt-in. Require evidence steps, separate human labels from
predictions and score the first draw against the frozen labels. Assess
order sensitivity and repeatability independently of that primary draw.

**Consequence.** Local evaluation works without a key. Until there are
paired human labels and predictions the audit remains unmeasured.

## 08 · Identify the scoring contract independently of calibration

**Context.** Adding an observed run ID to a task creates a circular dependency
if that ID also changes the task's scoring identity.

**Decision.** Derive the identity from the contract without calibration,
application, instructions, reference, environment, tests and shared grader
helpers. Record the scripted inputs separately. Preserve full pre- and
post-attempt hashes as integrity evidence too.

**Consequence.** Adding notes does not invalidate their own evidence.
Changes to the ticket or checks require fresh validation. Script identities,
budgets and harness revisions must still be compared alongside suite hashes.

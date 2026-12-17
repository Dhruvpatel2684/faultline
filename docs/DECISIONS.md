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

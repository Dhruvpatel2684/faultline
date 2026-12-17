# Loan stations cannot resume a catalog upgrade

Museum staff update local SQLite databases when a traveling exhibition reaches
a new venue. Some offices installed the crate column before importing the
objects. Others saw an already applied change run again after a curator renamed
the file. Failed imports have left half-written records behind.

Repair the upgrader in `/app`. Try the included distribution with
`python -I /app/main.py /tmp/loans.sqlite /app/migrations` and repeat the
command against the same database. Rebuild those sample files with
`python /app/generate.py`.

## Installation contract

The two arguments are the path to a SQLite database, which may be new, and
the directory of migrations. Use only regular files in that directory named
`<positive decimal version>_<description>.sql`. Descriptions start with a
lowercase ASCII letter and continue with lowercase ASCII letters, digits or
underscores. Ignore other files. Versions fit in a signed 32-bit integer.
Directories contain no duplicate numeric versions.

- Apply pending migrations in increasing **numeric** version order, even
  across gaps. Leading zeroes are formatting. For example, `002_objects.sql`
  runs before `10_crates.sql`.
- Keep a table called `schema_versions` with `version INTEGER PRIMARY KEY` and
  `filename TEXT NOT NULL`. Record each version and the original basename on
  successful installation. Skip a recorded version even if its description,
  padding or content has changed. Never rewrite its history.
- Execute the complete UTF-8 SQL script. Scripts may include several statements,
  DDL, inserts, updates, comments, quoted semicolons and triggers. They do
  not contain transaction control, change connection settings or touch the
  history table.
- Each file and its history entry form one atomic change. If a SQL statement
  fails, stop, leave no changes from that file and retain earlier completed
  files. The history table must exist even if the first file fails. An operator
  may replace a failed script and rerun against the same database.

## CLI outcomes

On success exit 0, leave stderr empty and write only `{"applied":[1,2,10]}`
to stdout for the example above, listing new integer versions in execution
order. A repeat with nothing pending returns `{"applied":[]}`.

On a SQL error exit 2, leave stdout empty and write only the failing integer
version as JSON on stderr, for example `{"failed":10}`.

The grader runs `python -I /app/main.py DATABASE DIRECTORY` from `/app` with a
five-second limit per invocation. It checks exit status, streams, decoded JSON,
and the durable schema, contents and history of the database using a separate
connection. Input directories and files are readable. No concurrent writers
are involved.

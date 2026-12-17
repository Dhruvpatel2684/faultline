# Kiln card previews differ between workstations

Ceramics studios print a small card for each kiln load. Potters report the
wrong number of copies, extra columns and a legend they asked to hide.
Repair the print preview under `/app`. This service only selects text and
layout options for a card.

Run `KILN_LEGEND=false python -I /app/main.py < /app/job.json` for an example.
Regenerate `/app/defaults.json` and `/app/job.json` with `python /app/generate.py`.
Treat the bundled defaults as the common template for every job.

## Resolving a job

Each invocation reads one JSON object on stdin, with optional `studio` and
`recipe` objects. They can provide any subset of the keys below. Inputs use
the types shown and copies range from 1 to 99.

```json
{
  "layout": {"copies": 1, "landscape": false, "columns": ["clay", "glaze"]},
  "legend": {"enabled": true, "title": "Kiln card", "swatches": ["stoneware"]}
}
```

The example above shows the defaults. Start from these, apply the studio
preferences, then the recipe, then any operator settings from the environment.
The most specific supplied value wins. Merge objects by key at every depth,
keeping unspecified siblings. Lists describe the complete new selection,
including order and repeated elements. An empty list clears a selection.
Keep explicit `false` and empty strings.

Operator settings are supplied as strings in the process environment.

| Variable | Field | Interpretation |
| --- | --- | --- |
| `KILN_COPIES` | `layout.copies` | Decimal integer including zero-padded values, 1 to 99 |
| `KILN_LANDSCAPE` | `layout.landscape` | Boolean |
| `KILN_LEGEND` | `legend.enabled` | Boolean |
| `KILN_TITLE` | `legend.title` | Literal text, including surrounding spaces |

Trim whitespace from booleans and integers. Booleans accept only `true` and
`false`, ignoring case. Everything else, even an empty string or `0`, is an
invalid boolean. Ignore unrecognized environment variables.

## Grading

The grader runs `python -I /app/main.py` in `/app` with a five-second limit
per job. It compares the decoded JSON including types, list order, streams and
exit status. On success, exit 0, emit only the complete settings object to
stdout and leave stderr empty. For a malformed boolean, exit 2 with empty
stdout and one JSON error on stderr such as `{"invalid":"KILN_LEGEND"}`. An
invalid job will contain just one bad boolean. All other inputs conform to
the schema and ranges above.

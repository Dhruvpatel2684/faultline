# Correct the audio plugin install order

Our studio hosts use a local mirror when choosing a plugin and its fallback
downloads. The installer sometimes offers a newer, incompatible pre-1.0 API.
It also puts preview 9 ahead of preview 10 and can switch a preferred build
when a second mirror is added.

Update the files in `/app` so `python -I /app/main.py` gives a reliable install
plan. Try the exported request with

```sh
python -I /app/main.py < /app/mirror.json
```

## Request and output

Each invocation starts in `/app` and reads one JSON object on stdin. For valid
requests, exit 0 within five seconds, leave stderr empty and print exactly one
JSON object. Only valid requests are graded, and JSON key order and whitespace
are immaterial.

```json
{"requirement":"^0.3.2","available":["0.4.0","0.3.5+east","0.3.5+west","0.3.2"]}
```

```json
{"selected":"0.3.5+east","eligible":["0.3.5+east","0.3.5+west","0.3.2"]}
```

Return all eligible entries in descending version precedence. Preserve every
entry's **original spelling**, repetitions and input order among ties. Select
the first eligible entry. When none qualify, return an empty list and
`"selected":null`.

## Version policy

The mirror uses complete versions `M.m.p[-preview][+build]`. The three core
numbers are nonnegative integers compared numerically in that order. Preview
and build fields each contain one or more dot-separated identifiers made
from ASCII letters, digits and hyphens. Core numbers and all-digit preview
identifiers have no leading zeros except the number 0 itself. Build metadata
has no effect on range checks or ordering.

For equal cores, a stable version (no preview) outranks every preview. Compare
preview identifiers left to right. Compare digit-only identifiers numerically.
A digit-only identifier ranks below any other kind. Compare other identifiers
as case-sensitive ASCII strings. If a shared sequence ends without a
difference, the longer sequence outranks the shorter one.

The requirement starts with one operator immediately followed by a full version.

- `=` permits only versions of equal precedence.
- `~` permits upgrades within the same major and minor.
- `^` permits upgrades within the same major for a nonzero major. For
  `^0.m.p` with nonzero minor, stay within `0.m`. For `^0.0.p`, stay at core
  `0.0.p`. These rules also apply when the lower bound names a preview.

Upgrades include the specified lower bound and exclude anything below it.
A preview candidate is eligible only if the lower bound is itself a preview
with the same three core numbers. Stable releases may follow that preview
according to the operator's upgrade rule.

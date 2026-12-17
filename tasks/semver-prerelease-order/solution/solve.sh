#!/bin/sh
# Trusted author tool. Apply each independent change exactly once to a clean tree.
set -eu
exec python3 -I - "$(dirname "$0")/patches" "${FAULTLINE_APP:-/app}" "${1:-}" <<'PY'
import json
import sys
from pathlib import Path

source, app = map(Path, sys.argv[1:3])
skip = sys.argv[3]
patches = sorted(source.glob("*.json"))
if not patches or (skip and skip not in {p.stem for p in patches}):
    raise SystemExit("missing patches or unknown omission")
for patch in patches:
    if patch.stem == skip:
        continue
    for change in json.loads(patch.read_text(encoding="utf-8")):
        target = (app / change["file"]).resolve()
        if not target.is_relative_to(app.resolve()) or not target.is_file():
            raise SystemExit(f"invalid path in {patch.name}")
        text = target.read_text(encoding="utf-8")
        before = change["before"]
        if not before or text.count(before) != 1:
            raise SystemExit(f"ambiguous or stale edit in {patch.name}")
        target.write_text(text.replace(before, change["after"]), encoding="utf-8")
PY

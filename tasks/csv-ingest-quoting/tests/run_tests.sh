#!/bin/sh
set -eu
cd /grade
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1
exec python -I -B -m pytest -p no:cacheprovider --strict-markers --tb=no -q -rA -c /grade/tests/pytest.ini /grade/tests/test_outputs.py "$@"

PYTHON ?= $(shell for p in python3 python3.14 python3.13 python3.12 python3.11; do $$p -c 'import sys; sys.exit(sys.version_info < (3,11))' 2>/dev/null && { echo $$p; break; }; done)
BIN := .venv/bin
CLI := $(BIN)/faultline
AGENT ?= nop
ATTEMPTS ?= 3
WORKERS ?= 2
TASKS ?= all
SEED ?= 42
export AGENT ATTEMPTS WORKERS TASKS SEED SLUG
.PHONY: setup lint test validate eval report demo new-task list smoke coverage negative ci fixtures

setup:
	@if [ ! -x $(BIN)/python ]; then \
	  test -n "$(PYTHON)" || { echo "Set PYTHON to a Python 3.11+ interpreter"; exit 1; }; \
	  "$(PYTHON)" -m venv .venv; \
	fi
	$(BIN)/python -m pip install --disable-pip-version-check -c requirements-dev.txt -e '.[dev]'

lint:
	$(BIN)/ruff format --check .
	$(BIN)/ruff check .
	$(BIN)/mypy --strict faultline

test:
	$(BIN)/python -m pytest -q

list:
	$(CLI) list

validate:
	$(CLI) validate --all

eval:
	$(CLI) run --agent "$$AGENT" --tasks "$$TASKS" --attempts "$$ATTEMPTS" --seed "$$SEED" --workers "$$WORKERS"

report:
	$(CLI) report

demo:
	$(CLI) demo

new-task:
	$(CLI) new-task "$$SLUG"

smoke:
	$(BIN)/python tests/smoke_ledger.py

coverage:
	$(BIN)/python -m coverage run -m pytest -q
	$(BIN)/python -m coverage report --fail-under=85

negative:
	$(BIN)/python tests/broken_tasks.py

fixtures:
	$(BIN)/python tests/check_fixtures.py

ci: lint coverage fixtures validate negative
	$(BIN)/python tests/check_sandbox.py
	$(MAKE) eval AGENT=scripted TASKS=ledger-rounding-drift ATTEMPTS=1
	$(MAKE) report verify-results

.PHONY: verify-results
verify-results:
	$(BIN)/python tests/check_results.py

.PHONY: rtl rtl-synth
rtl:
	"$(PYTHON)" rtl/fifo/check.py

rtl-synth:
	"$(PYTHON)" rtl/fifo/check.py --synth

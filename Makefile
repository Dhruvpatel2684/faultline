PYTHON ?= $(shell for p in python3 python3.14 python3.13 python3.12 python3.11; do $$p -c 'import sys; sys.exit(sys.version_info < (3,11))' 2>/dev/null && { echo $$p; break; }; done)
BIN := .venv/bin
CLI := $(BIN)/faultline
AGENT ?= nop
ATTEMPTS ?= 3
WORKERS ?= 2
TASKS ?= all
SEED ?= 42
export AGENT ATTEMPTS WORKERS TASKS SEED SLUG
.PHONY: setup lint test validate eval report demo new-task list smoke

setup:
	@test -n "$(PYTHON)" || (echo "Set PYTHON to a Python 3.11+ interpreter"; exit 1)
	$(PYTHON) -m venv .venv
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

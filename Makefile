PYTHON ?= python3
UV ?= uv
VENV ?= .venv
ACTIVATE = source $(VENV)/bin/activate

.PHONY: setup lint test build clean cache-clear

setup:
	./scripts/setup_macos.sh

lint:
	$(UV) run ruff check audiobook tests

test:
	$(UV) run pytest --maxfail=1 --disable-warnings -q

build:
	$(UV) build

clean:
	rm -rf $(VENV) dist build .pytest_cache .ruff_cache
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +

cache-clear:
	$(UV) run audiobook cache clear

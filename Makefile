# Short names for the checks. Run from the workspace root: `make check` before proposing a change.
#
#   make setup     install everything, and the checks that run before each commit
#   make lint      the errors GitHub refuses (undefined names, unused imports, import order, syntax)
#   make lint-all  every rule in pyproject.toml; reports style findings too, refuses nothing
#   make fix       let the linter correct what it safely can (import order, unused imports)
#   make test      every test
#   make lock-raw  remove write permission from the raw files held now (data/raw, each library's raw/); new files can still be added
#   make evals     how often the tools are right; writes evals/results.md; nothing is paid for
#   make check     lint, then test: what GitHub runs on a proposed change

.PHONY: setup lint lint-all fix test lock-raw evals check

setup:
	uv sync --group dev
	uvx pre-commit install

lint:
	uv run ruff check . --select F,I,E9

lint-all:
	uv run ruff check . --statistics --exit-zero

fix:
	uv run ruff check . --select F,I,E9 --fix

test:
	uv run pytest -q

lock-raw:
	find data/raw data/literature/*/raw -type f -exec chmod a-w {} +

evals:
	uv run python -I evals/run.py

check: lint test

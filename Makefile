.PHONY: format lint typecheck test build audit lint-workflows

format:
	uv run ruff format
	uv run ruff check --fix

lint:
	uv run ruff format --check
	uv run ruff check

typecheck:
	uv run mypy

test:
	uv run coverage run -m pytest
	uv run coverage report

build:
	uv build
	# The wheel must register the plugin in an environment that holds nothing else.
	uv run --isolated --no-project --with dist/*.whl pytest -VV | grep pytest-llm-recording

audit:
	uv export --locked --all-groups --no-emit-project --format requirements.txt --quiet --output-file .audit-requirements.txt
	uv run pip-audit --require-hashes --disable-pip --requirement .audit-requirements.txt

lint-workflows:
	actionlint
	uv run zizmor .github

.PHONY: format lint typecheck test replay build audit lint-workflows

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

# Replays the SDK cassettes three times. A run that fails stops the target, and the
# three lists of test results must be identical.
replay:
	for run in 1 2 3; do \
		uv run pytest tests/test_sdk_replay.py --record-mode=none -rA > .replay-$$run.log \
			|| { cat .replay-$$run.log; exit 1; }; \
		grep -E '^(PASSED|FAILED|ERROR) ' .replay-$$run.log > .replay-$$run.txt; \
	done
	cmp .replay-1.txt .replay-2.txt
	cmp .replay-1.txt .replay-3.txt
	cat .replay-1.txt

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

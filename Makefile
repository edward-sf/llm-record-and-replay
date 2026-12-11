.PHONY: format lint typecheck test replay build release-notes audit lint-workflows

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
	uv build --clear
	# The wheel must register the plugin in an environment that holds nothing else.
	uv run --isolated --no-project --with dist/*.whl pytest -VV | grep pytest-llm-recording
	# A wheel without this marker gives its users no types.
	unzip -l dist/*.whl | grep -q pytest_llm_recording/py.typed

# What a release needs before anything is built. TAG must be `v` followed by the
# version in pyproject.toml, and CHANGELOG.md must have an entry under a heading
# `## <version>`. Prints the entry, which becomes the GitHub release notes.
# Usage: make release-notes TAG=v0.1.0
release-notes:
	@version="$$(uv version --short)"; \
	[ "$$TAG" = "v$$version" ] || { \
		echo "error: tag '$$TAG' is not 'v$$version', the version in pyproject.toml" >&2; exit 1; }; \
	notes="$$(awk -v version="$$version" \
		'$$1 == "##" { inside = ($$2 == version); next } inside' CHANGELOG.md)"; \
	[ -n "$$notes" ] || { \
		echo "error: CHANGELOG.md has no entry under '## $$version'" >&2; exit 1; }; \
	printf '%s\n' "$$notes"

audit:
	uv export --locked --all-groups --no-emit-project --format requirements.txt --quiet --output-file .audit-requirements.txt
	uv run pip-audit --require-hashes --disable-pip --requirement .audit-requirements.txt

lint-workflows:
	actionlint
	uv run zizmor .github

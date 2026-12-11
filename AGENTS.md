# pytest-llm-recording — Agent Guide

This file is the canonical guide for every coding agent working on `pytest-llm-recording`, a pytest plugin that records an LLM application's model and tool calls and replays them offline. It is published as `pytest-llm-recording` and imported as `pytest_llm_recording`. Read these before a structural change:

- Product specification, guarantees and data model: `docs/PRODUCT.md`
- Roadmap and issue map: `docs/ROADMAP.md`
- Stack decision: `docs/adr/0001-pytest-plugin-on-vcrpy.md`
- Branch, commit and pull request conventions: `CONTRIBUTING.md`
- Security invariants: `SECURITY.md`

## 1. Architecture and Hard Boundaries

The package is a pytest plugin layered on `pytest-recording` and VCR.py. It adds a replay guard, a matcher, a serializer that also redacts, wire readers, assertions and a diff command. Only the scaffold exists so far: an empty plugin module, the tooling and CI. These boundaries bind the code as it lands.

- **Only VCR.py intercepts HTTP.** Do not add an interceptor, a transport or a socket patch. The one possible exception is a playback shim for timeouts, and only if the sub-issue "Decide on, and if accepted add, timeout injection" amends ADR-0001 to allow it.
- **Do not add a proxy or a mock server.**
- **The core package never imports a provider SDK or a framework.** `openai`, `anthropic`, `langchain` and `langgraph` appear only in tests and examples. Wire readers parse JSON and server-sent events themselves.
- **Only the serializer reads and writes cassette files.** The matcher, the readers, the scan and the diff go through it. Its layout is in `docs/cassette-format.md`.
- **Wire readers serve the assertions and the diff only.** The matcher never calls one, so improving a reader cannot change which recording a request matches.
- **Assertions and the diff never call a model API,** and never use an LLM as a judge.
- **Tests make no network request and download no model.**
- **Runtime dependencies are `vcrpy`, `pytest-recording`, `jsonschema` and `pyyaml`.** `pyyaml` is declared because the serializer imports it; VCR.py already installs it. `fastembed` belongs to the optional semantic extra only. Do not add `rich`, or Pydantic as a cassette schema. Any other new runtime dependency needs its reason in the pull request.
- **Python only before `v1.0.0`.**

Crossing a boundary needs a new ADR, not a pull request comment.

## 2. Non-Negotiable Invariants

Each invariant keeps the guarantee of the same number in `docs/PRODUCT.md`.

1. **Replay never reaches the network.** In replay-only mode the replay guard blocks outgoing connections for every test, and at teardown it fails any test that sent an unmatched request. Never make a request outside the clients VCR.py patches, and never loosen the block to make a test pass. Prevents a CI run that quietly calls a provider and spends money.
2. **No request credential is written.** Redaction, and the refusal to write, live in the serializer, and every cassette write passes through it. A new place where a credential can appear gets a default redaction rule and a test that plants a credential there. Error messages and the scan print a location, never a value. Prevents an API key being committed.
3. **Replay is deterministic.** No replay path depends on the clock, randomness, set or dictionary ordering, or the machine's environment. Requests that are equal under the matcher are answered in recorded order. Prevents a suite that passes on one run and fails on the next.
4. **A recording answers only the request it was recorded for.** The matcher compares the whole parsed JSON body. A field is ignored only when it is on the documented ignore list, added with a reason and a test, and a request in an unknown format is compared whole. Never loosen matching to make a test pass. Prevents two different prompts sharing one recording.
5. **Assertions and the diff cost nothing.** They import no provider SDK and open no connection, and the semantic model is loaded from the local cache only. Prevents a test suite that needs an API key or a download to run.
6. **A cassette is stable data.** Cassettes are read with a safe load and written with a safe dump, and each carries a format version. A change to the format or to the matching rules that would stop an existing cassette replaying is a breaking change: call it out before `v1.0.0`, and from `v1.0.0` it waits for the next major version. Prevents a cassette executing code, and a release breaking users' recordings.
7. **Committed cassettes hold only synthetic content.** Cassettes, fixtures and examples in this repository use invented prompts and data, and pass the secret scan before they are committed. Prevents a real person's data or a live key entering the history.

## 3. Stack Discipline

The stack is Python 3.11+, `uv`, hatchling, `ruff`, `mypy` in strict mode and `pytest`.

- **Generated files:** nothing is generated. A cassette is a recording, so re-record it instead of editing it by hand. The one exception is a fault cassette, which a person edits on purpose and which is never re-recorded.
- **Migrations:** there is no database and there are no migrations. The nearest thing is the cassette format version: a format change raises the version and keeps earlier versions loadable.
- **Runtime hygiene:**
  - The plugin restores everything it changes when a test ends, including the network block, on every path, errors included.
  - Every feature is tested with both the synchronous and the asynchronous client.
  - A hook never swallows an exception, and nothing catches a broad exception around replay, because a hidden miss breaks invariant 1.
  - A failure names the cassette file and what differs.
  - Recording uses a real key read from the environment, is run locally and costs money. Never record in CI.
- **Verification before pushing:** `uv sync` creates the environment from `uv.lock`. Run these `Makefile` targets; CI runs the same ones, and each must pass.
  - `make lint`: `ruff format --check` and `ruff check`. `make format` applies the formatting and the safe fixes.
  - `make typecheck`: `mypy` in strict mode over `src` and `tests`.
  - `make test`: `pytest` under `coverage`, with `--strict-config`, `--strict-markers` and the network blocked.
  - `make replay`: replays the provider SDK cassettes three times with `--record-mode=none` and fails unless the three results are identical.
  - `make build`: `uv build`, then a check that the built wheel registers the plugin in an empty environment.
  - `make audit`: `pip-audit` against the locked dependencies.
  - `make lint-workflows`: `actionlint` and `zizmor` over `.github`. Run it after changing a workflow; it needs `actionlint` on the `PATH`.

## 4. Git, Branch and Pull Request Workflow

Every change reaches `main` through a pull request that addresses one sub-issue.

- Never push to `main`; the `Protect main` ruleset enforces it.
- All work toward `v1.0.0` sits in one milestone, with one epic per phase and the sub-issues under their epics, as `docs/ROADMAP.md` maps them.
- Each sub-issue owns one branch, named `<type>/<issue-number>-<short-kebab-summary>`. No branch carries work for two issues.
- Each pull request addresses exactly one sub-issue. The pull request that completes it uses `Closes #<number>`; when a sub-issue needs a second pull request, the earlier one uses `Refs #<number>`.
- A branch without an issue number is only for a small maintenance or documentation change that has no sub-issue, and its pull request closes no issue.
- Branch names are lowercase and use a prefix from `CONTRIBUTING.md`; pull request titles follow Conventional Commits with a type from `CONTRIBUTING.md`. The `PR Conventions` check enforces both.
- Never commit secrets or a real environment file. The secret scan and push protection catch mistakes; they do not replace care.

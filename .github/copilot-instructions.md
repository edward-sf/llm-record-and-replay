Follow `AGENTS.md` at the repository root. It is the canonical guide for every coding agent in this repository.

## Quick reference

- Product specification: `docs/PRODUCT.md`; roadmap: `docs/ROADMAP.md`; stack decision: `docs/adr/0001-pytest-plugin-on-vcrpy.md`.
- A Python 3.11+ pytest plugin layered on `pytest-recording` and VCR.py. No HTTP interceptor, proxy or mock server of its own, no provider SDK imported in the core package, and no model API call from an assertion or the diff, without a new ADR.
- Invariants, in full in `AGENTS.md`: 1. replay never reaches the network; 2. no request credential is written; 3. replay is deterministic; 4. a recording answers only its own request; 5. assertions and the diff cost nothing; 6. a cassette is stable data; 7. committed cassettes hold only synthetic content.
- Branches: `<type>/<issue-number>-<short-kebab-summary>`. Pull request titles: Conventional Commits.
- Each pull request addresses one sub-issue: `Closes #<number>` from the one that completes it, `Refs #<number>` from an earlier one.
- Verification commands: `make lint`, `make typecheck`, `make test`, `make build` and `make audit`, after `uv sync`; `AGENTS.md` section 3 describes each.

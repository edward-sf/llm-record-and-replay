# Contributing & DevOps Conventions

Welcome to `pytest-llm-recording`! This document establishes the repository workflow, branch naming, commit conventions, and branch protection standards used to take `pytest-llm-recording` cleanly to `v1.0.0` and beyond.

---

## 1. Branch Protection (`main`)

Where GitHub offers rulesets to this repository, the `main` branch is protected by an active GitHub Repository Ruleset (**Protect main**) and these settings; `SECURITY.md` lists any protection GitHub does not offer it:

- **Pull Requests required:** Direct pushes to `main` are blocked; every change lands via a PR.
- **Linear history enforced:** Merge commits are disabled; **Squash & Merge** is the default (using the PR title as the commit subject), with Rebase & Merge available when multi-commit history is intentional.
- **Force pushes & deletions blocked:** `main` cannot be force-pushed or deleted.
- **Required status checks:** `PR Conventions`, `Secret scan` and `CI`. `CI` is the last job of the `CI` workflow and passes only when every other job in it passed: lint and typecheck, the tests on each supported Python version, the tests on Windows, the three-times replay, the build, the dependency audit and the workflow lint. CodeQL runs on every pull request and reports to the Security tab; it is not a required check, because its jobs pass whenever the analysis runs, whatever it finds.
- **Conversation resolution:** All PR review threads must be resolved prior to merge.
- **Auto-delete head branches:** Merged PR branches are deleted automatically on GitHub.

---

## 2. Branch Naming Convention

All feature and maintenance branches must follow:

```text
<type>/<issue-number>-<short-kebab-summary>
```

For small maintenance or documentation changes that have no sub-issue, and only for those, `<issue-number>-` is omitted:

```text
<type>/<short-kebab-summary>
```

A pull request from such a branch closes no issue.

### Allowed Prefixes (`<type>`)

| Prefix | Purpose |
| :--- | :--- |
| `feat/` | New user-facing feature or capability |
| `fix/` | Bug fix |
| `docs/` | Documentation-only changes |
| `chore/` | Tooling, dependencies, repo hygiene |
| `refactor/` | Code restructuring without behavior change |
| `test/` | Adding or improving tests / fixtures |
| `ci/` | GitHub Actions and automation workflows |
| `perf/` | Performance and throughput improvements |
| `security/` | Security fixes and hardening |
| `release/` | Release preparation branches |

> Automated dependency bots (`dependabot/*`, `renovate/*`) are automatically exempted by CI.

**Examples:**

- `chore/2-scaffold-package-and-ci`: the scaffold sub-issue
- `feat/8-match-json-body`: the sub-issue "Match requests on the whole parsed JSON body"
- `feat/17-assert-tool-calls`: the sub-issue "Assert on the sequence and arguments of tool calls"
- `fix/58-redact-credential-in-query-string`: a bug fix with its own sub-issue
- `docs/clarify-recording-quickstart`: a documentation change with no sub-issue; its pull request closes no issue
- `release/42-publish-v1.0.0`: the release sub-issue "Publish v1.0.0"

---

## 3. Commit Messages & PR Titles (Conventional Commits)

PR titles and squash commit messages must follow [Conventional Commits](https://www.conventionalcommits.org/):

```text
<type>(<optional-scope>): <concise imperative summary>
```

Allowed types: `feat`, `fix`, `docs`, `chore`, `refactor`, `test`, `ci`, `perf`, `security`, `build`, `revert`.
Use `!` before `:` (e.g., `feat(api)!: ...`) for breaking changes.

> **Enforced automatically:** The `PR Conventions` GitHub Actions workflow validates both the branch name and PR title on every pull request.

**Examples:**

- `feat(recording): match requests on the whole parsed JSON body`
- `fix(redaction): refuse the write when a credential survives in a query string`
- `feat(assertions): assert on the sequence and arguments of tool calls`
- `docs: add the product specification and the roadmap to v1.0.0`
- `ci: run ruff, mypy and the replay tests on every pull request`
- `feat(recording)!: raise the cassette format to version 2`

---

## 4. Issue & Milestone Workflow

All pre-GA work is tracked under the single **`v1.0.0`** GitHub Milestone:

- **`[v0.N.0]` Parent Issues (`epic`):** Track each vertical release phase and its exit criteria.
- **Sub-Issues:** Linked natively under their parent phase issue.
- **Linking PRs:** The pull request that completes a sub-issue uses `Closes #<number>` in its description, so merging it closes the sub-issue and updates its parent's progress; when a sub-issue needs a second pull request, the earlier one uses `Refs #<number>`.

Each sub-issue is sized for one or two focused pull requests. Each sub-issue owns one branch, named `<type>/<issue-number>-<short-kebab-summary>`. No branch carries work for two issues. Each pull request addresses exactly one sub-issue. The pull request that completes it uses `Closes #<number>`; when a sub-issue needs a second pull request, the earlier one uses `Refs #<number>`.

---

## 5. Pull Request Checklist

Before requesting review or merging a PR, verify:

1. Branch name and PR title pass the `PR Conventions` check.
2. PR links its one sub-issue with `Closes #N`, or `Refs #N` if a later PR will complete it.
3. Tests cover both happy paths and failure/edge cases, and pass.
4. The verification commands pass. `uv sync` creates the environment from `uv.lock`, and CI runs the same `Makefile` targets:
   - `make lint`: `ruff format --check` and `ruff check` (`make format` applies the fixes).
   - `make typecheck`: `mypy` in strict mode.
   - `make test`: `pytest` under `coverage`, with the network blocked.
   - `make replay`: the provider SDK cassettes, replayed three times with identical results.
   - `make build`: `uv build`, and a check that the wheel registers the plugin.
   - `make audit`: `pip-audit` against the locked dependencies.
   - `make lint-workflows`: `actionlint` and `zizmor`, after a workflow change; it needs `actionlint` installed.

5. **`pytest-llm-recording` invariants** (when the change touches application code):
   - In replay-only mode no test can open an outgoing connection, and an unmatched request still fails the test (`AGENTS.md` invariant 1).
   - Every cassette write still passes through the serializer, and a new place a credential can appear has a redaction rule and a planted-credential test (invariant 2).
   - No replay path depends on the clock, randomness, unordered collections or the environment (invariant 3).
   - The matcher still compares the whole JSON body, and any newly ignored field has a reason and a test (invariant 4).
   - Assertion and diff code imports no provider SDK, opens no connection and downloads no model (invariant 5).
   - Cassettes are loaded and dumped with safe functions, and a change that would stop an existing cassette replaying is marked as breaking (invariant 6).
   - New cassettes, fixtures and examples hold only synthetic content and pass the secret scan (invariant 7).

---

## 6. Versioning & Releases

`pytest-llm-recording` follows [Semantic Versioning 2.0.0](https://semver.org/):

- `v0.1.0` – `v0.N.0`: Vertical pre-GA phases leading to feature completion, as planned in `docs/ROADMAP.md`.
- `v1.0.0-rc.1`: Feature-complete release candidate for final testing and sign-off.
- `v1.0.0`: General Availability release with the backwards-compatibility guarantees below.

From `v1.0.0`, within each major version:

- **Cassette format:** a cassette written by any release replays on every later release, and loading it never needs a manual step.
- **Matching rules:** a request that matched its recording keeps matching it. A field may be added to a default ignore list; none is removed.
- **Public API:** the plugin's marks, command-line options, configuration keys, assertion functions and commands keep their names and their meaning.
- **Supported ranges:** the versions of Python, `vcrpy`, `pytest-recording` and the provider SDKs that a release supports are stated in the README, and the promises above hold within them.

A change that breaks any of these waits for the next major version and is marked with `!` in its pull request title. Before `v1.0.0` these surfaces may still change between minor versions, and each such change is called out in the changelog.

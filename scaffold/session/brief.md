# Brief

The brief has two parts, both copied word for word. The repository's `README.md` begins with `<!-- scaffold:template-readme -->`, so it is Scaffold's own and not part of the brief.

## Part 1: the owner's first message (2026-12-10)

The message attached the file in Part 2 and said:

> I've attached a project brief for `llm-record-and-replay` and would like to begin first session.

## Part 2: the attached file, `Project brief LLM record-and-replay test harness.md`

Copied byte for byte between the fences, including its escaped placeholder for an embedded diagram that the file does not contain.

````markdown
# Project brief: LLM record-and-replay test harness

Dec 10, 2026 · @Edward Simpson-Fitzgibbon

## Summary

A Python test harness that records an LLM application's model and tool calls once, then replays them deterministically in CI. Teams can test prompt, model and code changes with no API spend and no flaky output. When a change alters behavior, the harness reports a structured diff (which tool calls changed, which outputs drifted in meaning) rather than a bare pass or fail on exact strings.

**Problem.** LLM apps are non-deterministic and cost money to call, so most teams either skip tests or run live evals that are slow, costly and flaky. Generic HTTP recorders replay bytes but don't understand messages, tool calls or streaming, and they break on any prompt edit.

## Goals and non-goals

**Goals**

- Deterministic, offline replay of recorded LLM and tool interactions inside pytest.
- Assertions on behavior: tool-call sequence and arguments, schema validity, semantic similarity of text.
- A readable diff when a re-record shows behavior changed.
- Zero API calls in CI.

**Non-goals**

- A hosted eval platform, dashboard or leaderboard.
- Benchmarking models. The harness tests your application, not the model.
- Every provider at launch. v0.1 covers OpenAI-compatible APIs and the Anthropic Messages API.

## Users and use cases

| User | Use case |
| --- | --- |
| AI engineer building agents or RAG | Regression-test an agent's tool-use path the way unit tests cover ordinary code |
| Reviewer on a pull request | Re-record after a prompt or model change, read the behavior diff, approve or reject |
| Team evaluating a model upgrade | Re-record the suite against the new model and see exactly where behavior moved |
| Anyone testing failure handling | Edit a cassette to inject a timeout, rate limit or malformed tool result |

## MVP scope and features

v0.1 is record, replay, behavioral assertions and the re-record diff. Everything else waits.

| Feature | What it does | Phase |
| --- | --- | --- |
| Record mode | Intercepts SDK HTTP calls and writes readable cassette files, keyed by a normalized request | v0.1 |
| Replay mode | Serves responses from cassettes and fails loudly on any unmatched request | v0.1 |
| Request matching | Strips volatile fields (ids, timestamps) and matches on model, messages and tool definitions | v0.1 |
| Streaming | Records SSE chunks and replays them with their original boundaries | v0.1 |
| Behavioral assertions | `assert_tool_calls`, `assert_schema`, and `assert_semantic` using a local embedding model | v0.1 |
| Re-record diff | `--rerecord` reports tool-sequence changes and text drift between old and new cassettes | v0.1 |
| Secret redaction | Removes auth headers and configured fields before anything is written | v0.1 |
| Fault injection | Cassette edits that simulate 429s, timeouts and malformed tool results | Later |
| MCP tool-call recording | Records tool server traffic, not just model calls | Later |
| TypeScript port | Vitest integration for Node apps | Later |

## Architecture and tech stack

One interceptor sits under the LLM SDK's HTTP client and switches between record and replay. Everything else reads from the cassette files it writes.

&#91;embedded content: record and replay paths · 7 components\]

CI runs only the replay path, so the Provider API box is never reached there.

| Layer | Choice | Why |
| --- | --- | --- |
| Language | Python 3.12+ | Where most AI application code and test suites live |
| Interception | Custom `httpx` transport | Both the OpenAI and Anthropic Python SDKs use httpx, so one hook covers both |
| Test integration | pytest plugin with `--record-mode=none\|new\|all` | Familiar workflow; `none` is the CI default |
| Cassette schema | Pydantic models, serialized to YAML or JSONL | Validated on load, readable in code review |
| Semantic checks | Small local embedding model as an optional extra (fastembed or sentence-transformers) | No API calls; core install stays light |
| Diff output | `rich` in the terminal, Markdown for PR comments | Readable both locally and in GitHub |
| Packaging | `uv`, PyPI, MkDocs on GitHub Pages | Free and standard |

## Zero-cost operations plan

The running cost is $0 because CI never calls a provider. Recording is a rare, local, one-off action.

- **CI replays only.** `--record-mode=none` is the default, and the test suite blocks network sockets so a stray live call fails the build.
- **Recording is local and capped.** You re-record on demand with your own key; set a hard spend limit in each provider console.
- **No paid models in assertions.** Semantic checks use a small local embedding model.
- **Free distribution.** PyPI, GitHub Releases, GitHub Actions on a public repo, and a MkDocs site on GitHub Pages.
- **Small maintenance surface.** Provider API changes are the main upkeep. Keep provider adapters thin and test against a pinned SDK version matrix.

## Milestones

Six weeks part-time to v0.1 on PyPI, then a week of dogfooding in Foundry.

1. **Week 1:** Prior-art check; cassette format spec; httpx interceptor; record and replay for non-streaming OpenAI-compatible chat.
2. **Week 2:** Request normalization and matcher; pytest plugin with record modes; Anthropic Messages API.
3. **Week 3:** Streaming (SSE) record and replay; tool-call and schema assertions; secret redaction.
4. **Week 4:** Semantic assertions on a local model; the re-record diff report in terminal and Markdown.
5. **Week 5:** Example suite (a small RAG app and a tool-using agent, fully recorded); docs site; v0.1.0 on PyPI.
6. **Week 6:** Wire into Foundry's test runs; publish a write-up on testing non-deterministic systems.

## Success criteria and portfolio signals

**v0.1 is done when:**

- The example suite passes in CI with network sockets blocked.
- Three consecutive replays produce identical results.
- A deliberate prompt change, re-recorded, produces a diff a reviewer can read in under a minute.
- Foundry's own tests run on it.

**What a hiring manager sees:**

- A published package with types, tests and CI.
- A design doc in the repo explaining matching and diff decisions.
- A README with a 60-second quickstart and a recording of the diff output.
- A write-up showing you treat AI systems as software that needs testing.

## Risks and open questions

| Risk | Mitigation |
| --- | --- |
| Overlap with existing tools (HTTP recorders like vcrpy and pytest-recording; eval frameworks like promptfoo, DeepEval and Inspect) | Week-1 prior-art check. The differentiator is message- and tool-aware matching plus behavioral diffs, not recording itself |
| Strict matching makes cassettes brittle | Pluggable matchers; unmatched-request errors show the nearest recorded entry |
| Semantic thresholds feel arbitrary | Documented defaults, per-test overrides, the score printed on failure |
| Secrets leak into committed cassettes | Redaction on by default, plus a pre-commit check that scans cassettes for key patterns |

**Open questions**

- Cassette format: YAML for readability, or JSONL for cleaner git diffs?
- Python only for v0.1, or the TypeScript port alongside it?
- Whether to build this before or after the proposed AI gateway.
- Project name.
````

## Questions and answers

### 1. What `v1.0.0` means

**Asked:** Your brief defines when v0.1 is done, but the roadmap runs to v1.0.0. What must be true for you to call llm-record-and-replay generally available (v1.0.0)?

The options offered:

- **Later features + stability (Recommended):** Everything in v0.1, plus fault injection and MCP tool-call recording, with the cassette format and public API frozen under semver. Python only; the TypeScript port comes after 1.0. Fault injection is one of your four named use cases, so 1.0 covers all of them.
- **v0.1 scope, stabilised:** Only the v0.1 features, proven on Foundry and the example suite, with the cassette format and public API frozen under semver. Fault injection, MCP recording and the TypeScript port all come after 1.0.
- **Everything, incl. TypeScript:** All three 'Later' rows ship before 1.0: fault injection, MCP tool-call recording and the Vitest port for Node apps. Roughly doubles the surface to build and maintain.

**The owner chose:** "Later features + stability (Recommended)"

### 2. License

**Asked:** The brief says the package is published free on PyPI from a public repo, but names no license. Which license should llm-record-and-replay carry?

The options offered:

- **MIT (Recommended):** Short and permissive. The same license as pytest, vcrpy, pytest-recording and Pydantic, so it is what users of a Python testing library expect.
- **Apache-2.0:** Permissive, with an explicit patent grant and a requirement to state changes. Common for company-backed projects; slightly more ceremony for contributors.
- **BSD-3-Clause:** Permissive like MIT, plus a clause against using your name to endorse derived products. The license httpx uses.

**The owner chose:** "MIT (Recommended)"

### 3. The owner's corrections to the first playback

The first playback was presented after question 2. The owner did not confirm it; they replied to four parts of it. Each reply is quoted word for word.

**On "What `v1.0.0` means"**, which listed the brief's v0.1 features, then fault injection, MCP tool-call recording, a frozen cassette format and public API, and the brief's v0.1 "done when" criteria carried into 1.0:

> We shouldn't hold ourselves to the roadmap proposed in the brief. We should instead create our own based on the product description and domain research.

**On "Constraints"**, which listed Python inside pytest as fixed, along with zero API calls in CI, no paid models in assertions, OpenAI-compatible and Anthropic APIs first, secret redaction by default and Python only until 1.0, and listed the rest of the brief's stack as open:

> Python is a good option given my familiarity and its popularity, but the tech stack should be open to change based on our research.

**On the assumption** "You are building this now, before the AI gateway, and the gateway is not a dependency":

> AI Gateway is a proposed project. At this time, it's unlikely to be built given the cost and its misalignment with the roles I'm targeting.

**On the assumption** "Foundry is your own Python project that calls an OpenAI-compatible or Anthropic API through the official SDKs. If it goes through something else (LiteLLM, LangChain, a non-httpx client), tell me, because that changes the interception design":

> Foundry is an old, abandoned project. Masterwork would be the successor to that project, but I'm open to reopening Foundry as a right-sized solution for this. I'm also interested in aligning with industry standards, so if something like LangChain would be a stronger portfolio/resume signal than the OpenAI/Anthropic SDKs we should adopt that.

### 4. The roles the owner is targeting

**Asked:** You want the stack to favour the stronger portfolio signal for the roles you're targeting. Which roles are those?

The options offered, more than one allowed:

- **AI / LLM application engineer:** Builds agents, RAG and LLM features inside products. The signal is fluency with the SDKs and frameworks production apps use, plus evals and testing.
- **AI platform / LLMOps engineer:** Builds the tooling other AI teams depend on: evals, CI, observability, gateways. The signal is infrastructure, reliability and developer tooling.
- **Forward-deployed / solutions:** Builds on model APIs with or for customers. The signal is breadth across providers and frameworks, and shipping working systems quickly.
- **ML engineer:** Trains, fine-tunes and serves models. The signal is on the model side, which this project touches only lightly.

**The owner chose:** "AI / LLM application engineer,Forward-deployed / solutions"

## The playback as the owner confirmed it

This is the first playback with the owner's corrections folded in. Each assumption is labelled; the owner read them and corrected none.

### 1. Product statement

`llm-record-and-replay` (a working title: the brief lists the project name as an open question) is a test harness that records an LLM application's model and tool calls once and replays them deterministically and offline in CI, run from the application's ordinary test suite.

- **Who it is for:** AI engineers building agents or RAG apps, reviewers reading a pull request that changes a prompt or model, and teams evaluating a model upgrade.
- **Why it should exist:** LLM apps are non-deterministic and cost money to call, so most teams either skip tests or run live evals that are slow, costly and flaky.
- **What makes it distinct:** generic HTTP recorders replay bytes and break on any prompt edit. This one matches on model, messages and tool definitions, asserts on behaviour, and reports a structured diff when a re-record changes behaviour. It tests the application, not the model.
- **Second purpose:** it is a portfolio and resume signal for the roles the owner is targeting, AI / LLM application engineer and forward-deployed / solutions.

### 2. What `v1.0.0` means

- A team installs it, records their LLM app's model and tool interactions once, and runs that suite in CI with the network blocked and no API spend, getting the same result on every run.
- When a prompt, model or code change alters behaviour, a re-record tells a reviewer what changed in tool calls and in the meaning of outputs, not just pass or fail on exact strings.
- The recording format and public API are stable under semver, so a recording made on 1.0 replays on any 1.x.
- *Assumption:* it is proven on at least one real application beyond its own examples. Which one is open: a reopened Foundry, Masterwork, or something else.

Which features land before 1.0, and in what order, is decided at the roadmap stage from the product description and the research. The brief's feature table, phases and six-week plan are input, not commitments.

### 3. Constraints

Fixed, from the owner's words:

- Zero model API calls in CI and a $0 running cost.
- No paid models in assertions; semantic checks run locally.
- Secrets are redacted by default before anything is written.
- Free distribution from a public repository.

Open, for research to test:

- **Language and test runner.** Python is the owner's preference, for familiarity and popularity, but not a requirement.
- **What it integrates with first.** The OpenAI and Anthropic SDKs, a framework such as LangChain, or both. They may not be exclusive: a harness that intercepts beneath the SDKs may cover frameworks built on them, which research checks.
- **Everything in the brief's stack table.** The interception point, the cassette schema and format, the embedding library, terminal output, packaging and the docs site.

Research weighs each option on two criteria: whether it solves the core requirement, and whether it matches industry standards for the owner's two target roles.

### 4. Distribution and license

- Published on the chosen ecosystem's public package registry (PyPI if Python), source in the public GitHub repository, docs on a free static site.
- MIT license.
- *Assumption:* the owner is the only reviewer, so pull requests need zero approvals.

### 5. Non-goals

- A hosted eval platform, dashboard or leaderboard.
- Benchmarking models.
- Every provider at launch.
- The AI gateway: not part of this project and not a dependency.

### Assumptions the owner read and did not correct

- **The answer to question 1 is a hypothesis, not a commitment.** The owner chose fault injection and MCP recording before 1.0 and a second-language port after. The roadmap starts from that and may move it.
- **Signal against fit.** Where the stronger portfolio signal and the better technical fit point to different choices, the trade-off is shown to the owner at Gate 1 for them to decide.
- **Reviewers.** The owner is the only reviewer.
- **A real application.** 1.0 is proven on at least one real application beyond the harness's own examples.

## Confirmation

The owner replied to the revised playback, on 2026-12-10:

> Yes, that's it

## After the confirmation: the project's name

The playback used `llm-record-and-replay` as a working title. Before the first session finished, the owner asked to settle the name, on 2026-12-10:

> Let's brainstorm and settle this before finishing our first session.

**Asked:** when someone meets this name for the first time, on a resume line or in a PyPI search, what do you want it to make them think?

**The owner answered:**

> A reader should have a basic understanding of the tool's utility. We should match our naming convention to what viewers would expect on PyPl.

Three free names were offered: `pytest-llm-recording` (recommended), `pytest-llm-regression` and `pytest-agent-recording`. **The owner chose:** "pytest-llm-recording"

The project is `pytest-llm-recording`, imported as `pytest_llm_recording`. The GitHub repository keeps the name `llm-record-and-replay` for the rest of the first session; whether to rename it is the owner's decision after the pull request merges.

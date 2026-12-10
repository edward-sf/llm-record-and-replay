# `llm-record-and-replay` — Roadmap to `v1.0.0`

All work toward General Availability is tracked under the single [**`v1.0.0` GitHub Milestone**](https://github.com/edward-sf/llm-record-and-replay/milestone/1), organized into **9 vertical phases** (`v0.1.0` → `v1.0.0`) using GitHub Parent Issues (`epic`) and native Sub-Issues.

Each phase ships runnable, tested, documented software rather than disconnected horizontal layers.

```mermaid
flowchart LR
    M1["v0.1.0 (#1)\nRecord and replay"] --> M2["v0.2.0 (#7)\nRecordings you can trust"]
    M2 --> M3["v0.3.0 (#13)\nBehavioural assertions"]
    M3 --> M4["v0.4.0 (#20)\nExample suite and documentation"]
    M4 --> M5["v0.5.0 (#25)\nBehavioural diff"]
    M5 --> M6["v0.6.0 (#30)\nFault injection"]
    M6 --> M7["v0.7.0 (#33)\nMCP tool calls"]
    M7 --> M8["v0.8.0 (#36)\nProven on a real application"]
    M8 --> M9["v1.0.0 (#38)\nRelease"]
```

---

## Phase 1 — `v0.1.0`: Record and replay ([#1](https://github.com/edward-sf/llm-record-and-replay/issues/1))

**Goal:** An engineer installs the plugin, records a model call once with their own key, and replays it in CI with the network blocked.

### Sub-Issues
- [#2](https://github.com/edward-sf/llm-record-and-replay/issues/2) — Scaffold the package, dev environment and CI
- [#3](https://github.com/edward-sf/llm-record-and-replay/issues/3) — Prove record and replay through VCR.py for both SDKs
- [#4](https://github.com/edward-sf/llm-record-and-replay/issues/4) — Block the network and fail on unmatched requests in replay-only mode
- [#5](https://github.com/edward-sf/llm-record-and-replay/issues/5) — Write cassettes as safe, structured, versioned YAML
- [#6](https://github.com/edward-sf/llm-record-and-replay/issues/6) — Publish the package to PyPI from a tag

### Exit Criteria
- A test marked `vcr` that calls the OpenAI SDK and one that calls the Anthropic SDK, each streamed and not streamed, pass in CI from committed cassettes with `--record-mode=none`.
- With default settings, a test that opens a connection with no recording fails, and the failure names the nearest recording.
- Three consecutive replays of the suite give identical results.
- A committed cassette stores its JSON bodies as structured YAML and loads through a safe loader.
- The package installs from PyPI with one command.

---

## Phase 2 — `v0.2.0`: Recordings you can trust ([#7](https://github.com/edward-sf/llm-record-and-replay/issues/7))

**Goal:** An engineer edits a prompt and the test fails naming the field that changed, and no credential reaches a committed cassette.

### Sub-Issues
- [#8](https://github.com/edward-sf/llm-record-and-replay/issues/8) — Match requests on the whole parsed JSON body
- [#9](https://github.com/edward-sf/llm-record-and-replay/issues/9) — Let a team normalise volatile request content
- [#10](https://github.com/edward-sf/llm-record-and-replay/issues/10) — Redact credentials and refuse an unsafe write
- [#11](https://github.com/edward-sf/llm-record-and-replay/issues/11) — Fail a test that leaves a recorded interaction unplayed
- [#12](https://github.com/edward-sf/llm-record-and-replay/issues/12) — Scan cassettes for secrets before a commit

### Exit Criteria
- Two requests that differ only in a system prompt, a sampling setting or an embeddings input do not share a recording.
- A request that differs from its recording only in a field on the documented ignore list replays.
- A cassette recorded with a planted credential in a header, a query string and a body contains none of them.
- A test that stops sending a recorded request fails.
- The scan command exits non-zero on a cassette that contains a key pattern.

---

## Phase 3 — `v0.3.0`: Behavioural assertions ([#13](https://github.com/edward-sf/llm-record-and-replay/issues/13))

**Goal:** An engineer asserts on which tools an agent called, with what arguments, and on what it said, with the network blocked.

### Sub-Issues
- [#14](https://github.com/edward-sf/llm-record-and-replay/issues/14) — Read OpenAI-compatible chat exchanges
- [#15](https://github.com/edward-sf/llm-record-and-replay/issues/15) — Read OpenAI Responses API exchanges
- [#16](https://github.com/edward-sf/llm-record-and-replay/issues/16) — Read Anthropic Messages exchanges
- [#17](https://github.com/edward-sf/llm-record-and-replay/issues/17) — Assert on the sequence and arguments of tool calls
- [#18](https://github.com/edward-sf/llm-record-and-replay/issues/18) — Assert that tool arguments and outputs validate against a schema
- [#19](https://github.com/edward-sf/llm-record-and-replay/issues/19) — Assert semantic similarity with a local model

### Exit Criteria
- A test asserts the sequence and arguments of the tool calls in a replayed run, for both wire formats, streamed and not.
- A test asserts that a tool call's arguments validate against the tool's JSON Schema.
- A semantic assertion passes for a paraphrase and fails for an unrelated text, with the network blocked.
- No assertion imports a provider SDK or calls a model API.

---

## Phase 4 — `v0.4.0`: Example suite and documentation ([#20](https://github.com/edward-sf/llm-record-and-replay/issues/20))

**Goal:** A newcomer follows the quickstart to a first replayed test in a minute, and can read two complete applications tested on the harness.

### Sub-Issues
- [#21](https://github.com/edward-sf/llm-record-and-replay/issues/21) — Add a tool-using agent example on LangGraph
- [#22](https://github.com/edward-sf/llm-record-and-replay/issues/22) — Add a RAG example on a bare SDK
- [#23](https://github.com/edward-sf/llm-record-and-replay/issues/23) — Publish the docs site with a 60-second quickstart
- [#24](https://github.com/edward-sf/llm-record-and-replay/issues/24) — Write the guide for a suite that already uses VCR.py

### Exit Criteria
- The example suite, an agent built on LangGraph and a RAG application on a bare SDK, passes in CI from committed cassettes with the network blocked.
- Between them the two examples exercise both wire formats and every assertion.
- A person who has not seen the project follows the quickstart from install to a passing replayed test.
- The docs site is published and linked from the README.

---

## Phase 5 — `v0.5.0`: Behavioural diff ([#25](https://github.com/edward-sf/llm-record-and-replay/issues/25))

**Goal:** A reviewer reads what a re-record changed in the application's behaviour in under a minute, from the pull request.

### Sub-Issues
- [#26](https://github.com/edward-sf/llm-record-and-replay/issues/26) — Compare cassettes against a git ref, exchange by exchange
- [#27](https://github.com/edward-sf/llm-record-and-replay/issues/27) — Report the diff as plain text and as Markdown
- [#28](https://github.com/edward-sf/llm-record-and-replay/issues/28) — Document the re-record workflow for a prompt change and a model upgrade
- [#29](https://github.com/edward-sf/llm-record-and-replay/issues/29) — Write the design document on matching and diff decisions

### Exit Criteria
- After a deliberate prompt change to the agent example and a re-record, the diff names the tool call that changed.
- After a re-record that changes only wording, the diff reports the text drift with its similarity score and no tool-call change.
- The diff is produced with the network blocked.
- The Markdown report renders in a pull request.

---

## Phase 6 — `v0.6.0`: Fault injection ([#30](https://github.com/edward-sf/llm-record-and-replay/issues/30))

**Goal:** An engineer edits a cassette to make the provider fail, and tests that the application copes.

### Sub-Issues
- [#31](https://github.com/edward-sf/llm-record-and-replay/issues/31) — Support hand-edited fault cassettes
- [#32](https://github.com/edward-sf/llm-record-and-replay/issues/32) — Decide on, and if accepted add, timeout injection

### Exit Criteria
- The agent example's retry path is tested offline against a cassette edited to return a rate limit.
- A cassette edited to return a malformed tool call from the model drives the application's error handling in a test.
- A fault cassette is not deleted or overwritten by a re-record.
- ADR-0001 records the decision on timeouts.

---

## Phase 7 — `v0.7.0`: MCP tool calls ([#33](https://github.com/edward-sf/llm-record-and-replay/issues/33))

**Goal:** An engineer records an agent's tool calls to an MCP server over HTTP and replays them offline.

### Sub-Issues
- [#34](https://github.com/edward-sf/llm-record-and-replay/issues/34) — Record and replay MCP tool calls over Streamable HTTP
- [#35](https://github.com/edward-sf/llm-record-and-replay/issues/35) — Read MCP exchanges for assertions and the diff

### Exit Criteria
- A test of an agent that calls a tool on an MCP server over Streamable HTTP passes from a committed cassette with the network blocked.
- `assert_tool_calls` sees the MCP tool calls of that run.
- The guide states which MCP traffic can be recorded and which cannot.

---

## Phase 8 — `v0.8.0`: Proven on a real application ([#36](https://github.com/edward-sf/llm-record-and-replay/issues/36))

**Goal:** A real application, not written for this project, runs its test suite on the harness in its own CI.

### Sub-Issues
- [#37](https://github.com/edward-sf/llm-record-and-replay/issues/37) — Run a real application's test suite on the harness

### Exit Criteria
- The chosen application's recorded tests pass in its own CI with the network blocked.
- Every problem found while adopting it is fixed or has an issue with a decision on it.

---

## Phase 9 — `v1.0.0`: Release ([#38](https://github.com/edward-sf/llm-record-and-replay/issues/38))

**Goal:** A team can depend on the harness: its cassette format, matching rules and public API are frozen, and its guarantees are each proven by a test.

### Sub-Issues
- [#39](https://github.com/edward-sf/llm-record-and-replay/issues/39) — Freeze the cassette format, matching rules and public API
- [#40](https://github.com/edward-sf/llm-record-and-replay/issues/40) — Review the six guarantees and the security policy
- [#41](https://github.com/edward-sf/llm-record-and-replay/issues/41) — Publish a write-up on testing an LLM application
- [#42](https://github.com/edward-sf/llm-record-and-replay/issues/42) — Publish v1.0.0

### Exit Criteria
- A cassette recorded by an earlier 0.x release replays unchanged, or its migration is documented.
- Each of the six guarantees in `docs/PRODUCT.md` has a named test, and all pass.
- Every item of the release checklist holds.
- `v1.0.0` is tagged and installable from PyPI.

### `v1.0.0` GA Release Checklist
- [ ] Each of the six guarantees in `docs/PRODUCT.md` has a named, passing test.
- [ ] The example suite passes in CI with the network blocked on every supported Python version.
- [ ] Three consecutive replays of the example suite give identical results.
- [ ] The 1.0 fixture cassettes replay.
- [ ] A real application runs its suite on the harness in its own CI.
- [ ] No open bug breaks a guarantee.
- [ ] The secret scan finds nothing in any committed cassette.
- [ ] The supported ranges of Python, `vcrpy`, `pytest-recording` and the SDKs are stated in the README.
- [ ] The owner has confirmed the project's name.
- [ ] The changelog and the docs site describe 1.0.

---

## Post-`v1.0.0` Horizons (Future)
- More wire formats, such as Gemini and Bedrock.
- MCP servers that speak over stdio, or that push messages on a long-lived stream.
- gRPC and WebSocket traffic, such as realtime model sessions.
- A scheduled check of recordings against the live API.
- Replaying a stream with partly delivered events, for testing stream handling.
- cassetter as an alternative recording layer, to revisit when it reaches 1.0.
- Examples on other frameworks, such as Pydantic AI and LlamaIndex.
- A port to TypeScript for Vitest.

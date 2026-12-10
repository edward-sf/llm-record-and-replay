# ADR-0001: A pytest plugin layered on VCR.py

- **Status:** Proposed
- **Date:** 2026-12-10
- **Decision makers:** `edward-sf` (owner)

## Context

The owner's brief proposed a Python 3.12+ test harness built around "one interceptor [that] sits under the LLM SDK's HTTP client": a custom `httpx` transport, chosen because "both the OpenAI and Anthropic Python SDKs use httpx, so one hook covers both". Around it the brief proposed a pytest plugin with `--record-mode=none|new|all`, a cassette schema in Pydantic models serialized to YAML or JSONL, SSE chunks replayed "with their original boundaries", a small local embedding model as an optional extra, `rich` for terminal output, and `uv`, PyPI and MkDocs for packaging and docs.

The owner then opened the whole stack to research, saying that Python "is a good option given my familiarity and its popularity, but the tech stack should be open to change", and that the roadmap should come from the product description and the research, not from the brief.

**Constraints the owner fixed:**

- Zero model API calls in CI and a running cost of $0.
- No paid models in assertions; semantic checks run locally.
- Secrets are redacted by default before anything is written.
- Free distribution from a public repository, under the MIT license.

**Constraints the owner left open:** the language and test runner, what the harness integrates with first (the provider SDKs, a framework such as LangChain, or both), and every technology in the brief's stack table.

The owner added a second criterion for open choices: alignment with industry standards, as a portfolio signal for AI / LLM application engineer and forward-deployed / solutions roles.

**Peers reviewed.** Each was read from its repository on 2026-12-10.

| Peer | Link | Stack | What it tells us |
| :--- | :--- | :--- | :--- |
| VCR.py | [kevin1024/vcrpy](https://github.com/kevin1024/vcrpy) | Pure Python 3.11+, PyYAML and wrapt | The domain's record modes and cassette model. It patches both `httpx` and `httpx2`, and its matcher, serializer and persister are documented extension points. Its default matcher ignores the body, and it filters no secret unless configured. |
| pytest-recording | [kiwicom/pytest-recording](https://github.com/kiwicom/pytest-recording) | Python 3.10+, depends only on VCR.py and pytest | Replay-only by default, `--record-mode`, `--block-network`, and a `pytest_recording_configure` hook that hands a plugin the VCR instance. |
| cassetter | [Kludex/cassetter](https://github.com/Kludex/cassetter) | Rust core, Python 3.11+ binding, maturin | The newest recorder: safe by default, structured YAML bodies, JSON-path matching, stale-cassette detection. Pre-1.0, first released 2026-02, no custom matchers. It lists semantic diffing as future work. |
| aimock | [CopilotKit/aimock](https://github.com/CopilotKit/aimock) | TypeScript on Node, a server with no dependencies | The LLM-specific reference: matching keyed on message fields, a request transform for volatile content, stale-fixture warnings, strict mode for CI, and MCP recording and chaos testing as separate features. It works by redirecting the SDK's base URL. |
| LangChain standard tests | [langchain-ai/langchain](https://github.com/langchain-ai/langchain/blob/HEAD/libs/standard-tests/pyproject.toml) | Python 3.11+, pytest-recording, VCR.py, pytest-socket | LangChain did not write a recorder. On top of VCR.py it adds header placeholders, body matching and its own safe YAML serializer. |
| Pydantic AI test suite | [pydantic/pydantic-ai](https://github.com/pydantic/pydantic-ai/blob/HEAD/tests/conftest.py) | Python 3.11+, uv, hatchling, ruff, pyright, cassetter | It also reuses a recorder, blocks live model requests globally, and adds its own checks for drifted payloads and unplayed interactions. |

**Problems found in the brief's proposal:**

- **Its premise for the interceptor is out of date.** The OpenAI SDK now depends on `httpx2>=2.12.0` and the Anthropic SDK on `httpx2>=2.0.0`; neither depends on `httpx`. ([openai](https://github.com/openai/openai-python/blob/HEAD/pyproject.toml), [anthropic](https://github.com/anthropics/anthropic-sdk-python/blob/HEAD/pyproject.toml))
- **It builds what both reference frameworks reuse.** LangChain and Pydantic AI each layer their LLM tests on an existing recorder, and VCR.py already patches both HTTP clients.
- **Python 3.12+ cuts off users every peer serves.** All four Python peers support 3.11.
- **Its record modes rename an established vocabulary.** `none`, `once`, `new_episodes` and `all` run from Ruby VCR through VCR.py, pytest-recording and cassetter under the same flag name.
- **No peer preserves stream chunk boundaries.** VCR.py and cassetter replay a stream as one body, and aimock re-synthesises it.
- **Every local embedding library downloads its model on first use,** which a network-blocked CI run forbids unless the model is cached. ([fastembed](https://pypi.org/pypi/fastembed/json), [sentence-transformers](https://pypi.org/pypi/sentence-transformers/json), [model2vec](https://pypi.org/pypi/model2vec/json))
- **The idea is not new.** At least nine single-author packages published on PyPI in 2026 record and replay LLM calls, and two of them, [evalcraft](https://pypi.org/pypi/evalcraft/json) and [cendor-cassette](https://pypi.org/pypi/cendor-cassette/json), already pair recording with behavioural assertions or drift reports. None shows real adoption: evalcraft had 62 downloads in the last month.

## Decision

The product is a pytest plugin that adds an LLM-aware layer to VCR.py and writes no recorder of its own.

**The stack, by component:**

- **Language: Python 3.11+.** Every in-process peer is Python because the applications and both SDKs are, and 3.11 is the floor VCR.py, cassetter, Pydantic AI, LangChain's standard tests and `httpx2` share.
- **Test integration: a pytest plugin on top of pytest-recording.** It keeps pytest-recording's `vcr` mark, `--record-mode` flag, record modes and `--block-network`, and configures the recorder through the `pytest_recording_configure` hook. Replay-only is pytest-recording's default, which with network blocking enforces guarantee 1. LangChain's standard tests use the same pair.
- **Recording and interception: VCR.py.** It patches the `httpx` and `httpx2` transports, so the OpenAI and Anthropic SDKs are covered, and so is LangChain, whose provider packages call those SDKs.
- **Matching: a custom VCR.py matcher over two wire readers.** One reader for OpenAI-compatible requests and one for the Anthropic Messages API turn a request into its model, messages and tool definitions, dropping fields that change on every run. This enforces guarantee 4 and is the body-aware matching that LangChain, Pydantic AI and aimock each had to add.
- **Cassette format: our own serializer, registered with VCR.py.** YAML with bodies stored as structured data, written and loaded with safe functions, carrying a format version. Owning the serializer is what lets the format be frozen under semantic versioning (guarantee 6). Structured YAML is where cassetter and LangChain both arrived.
- **Redaction: on by default, in VCR.py's record hooks.** Credential headers, token query parameters and secret-bearing body fields are removed before a write, and the write is refused if a known credential value remains (guarantee 2), which is aimock's rule. A command scans cassettes for key patterns, for use before a commit.
- **Assertions: plain functions that read the exchanges a test played.** Schema checks use the `jsonschema` library, since tool inputs are described in JSON Schema.
- **Semantic checks: an optional extra built on `fastembed`.** It needs no torch and no model API, which keeps guarantee 5 and the owner's constraint. The model is cached, and CI restores the cache, so the check runs with the network blocked. The scorer is replaceable with any function of two strings.
- **Diff output: pytest's own terminal reporter, and a Markdown file for pull requests.**
- **Packaging and tooling: `uv`, a hatchling build, PyPI, GitHub Actions.** cassetter, Pydantic AI and pytest-recording all use uv in CI, and two of the three build with hatchling.
- **Quality gates:** `ruff format --check` and `ruff check`; `mypy` in strict mode; `pytest --strict-config --strict-markers` under `coverage`, with `--block-network`; and a matrix job against the latest VCR.py and SDK versions.
- **Documentation: Markdown in the repository, published with MkDocs on GitHub Pages.** This is kept from the brief. The research did not test it, and the peers differ here.
- **Example suite: a LangGraph agent and a bare-SDK RAG application on the same harness.** One recording layer serves both, and together they show the framework and the SDKs the owner's target roles work with.

**What the decision rules out:**

- An HTTP interceptor, transport or socket patch of our own.
- A proxy or mock server.
- Importing a provider SDK in the core package. Wire readers read JSON.
- Any call to a model API from an assertion or from the diff, including an LLM used as a judge.
- A network request in the test suite.
- `rich`, and Pydantic as a cassette schema. Neither is needed to write a VCR.py serializer or a pytest report.
- A second language before `v1.0.0`.

## Alternatives Considered

Six alternatives were weighed, starting with the brief's own.

- **The brief's proposal: a custom `httpx` transport with its own cassette schema.** Not chosen. It would need to hook two HTTP clients now, not one, and it rebuilds the part of the product that is a maintained commodity, while LangChain and Pydantic AI both reuse a recorder. What the brief got right is kept: Python, pytest, replay-only CI with sockets blocked, redaction by default, YAML, a local embedding model as an extra, `uv`, PyPI and MkDocs.
- **cassetter as the recording layer.** The closest call. It ships safe defaults, structured bodies and stale-cassette detection that we must write ourselves on VCR.py, and Pydantic AI trusts it. Not chosen because it is pre-1.0 and ten months old, it has no custom matcher, and it owns its cassette format, so we could not promise a stable format on top of it. Revisit when cassetter reaches 1.0.
- **VCR.py without pytest-recording.** Not chosen. We would rewrite the mark, the flag, cassette paths and network blocking that pytest-recording already ships with two dependencies.
- **A mock server, or adopting aimock.** Not chosen. A server reaches every language, which this product does not need, and it depends on the application setting a base URL before it builds its client. cassetter weighed a proxy and rejected it for the same set-up cost in CI.
- **Capturing at the framework level, through LangChain callbacks.** Not chosen. It would tie the product to one framework and miss applications written on a bare SDK. Recording at the wire sees both, because LangChain calls the SDKs.
- **Not building it, and adopting evalcraft or cendor-cassette.** Not chosen. Neither has users, each has a single author, and evalcraft's semantic check calls a paid model, which the owner ruled out. The project is also a portfolio piece, which adopting someone else's package would not serve.

## Consequences

The decision trades control over the recording layer for a much smaller product whose own code is all LLM-specific.

### Positive

- The project writes no interception code, so a change in how the SDKs make requests, such as the move to `httpx2`, is absorbed by VCR.py.
- Clients that VCR.py already patches, including `aiohttp` and `requests`, are covered with no work.
- A team that already uses `@pytest.mark.vcr` adopts the plugin without changing its tests.
- The project's effort goes into what no production peer has: behavioural assertions and a behavioural diff.
- The stack is the one LangChain's own standard tests use, which is the industry alignment the owner asked for.

### Trade-offs

- **Fit and signal.** Building on VCR.py shows judgement and LLM-specific work, and shows less from-scratch infrastructure than the brief's interceptor would. For application and forward-deployed roles the two point the same way; the owner decides at Gate 1 whether they agree.
- **The product is not novel.** Small lookalikes exist. Mitigation: the design document says so plainly and sets out what differs, which is execution and the production-grade base. Revisit if one of them gains real adoption.
- **We depend on VCR.py's behaviour.** A release could change how a transport is patched. Mitigation: a supported version range, and the matrix job against the latest versions.
- **Streams replay as one body.** A test of how an application handles a partly delivered event cannot be written. Mitigation: it is a stated non-goal. Revisit if users ask for it; fault injection may need a narrow form of it.
- **A timeout cannot be stored in a cassette as VCR.py defines one.** Fault injection for timeouts will need a marker our layer turns into an exception. This is a known cost of the road to `v1.0.0`.
- **MCP over stdio is out of reach.** VCR.py sees HTTP only, so only MCP servers that speak HTTP can be recorded.
- **The semantic extra needs a cached model.** Mitigation: the quickstart and the CI template restore the cache, and the check fails with a clear message when the model is absent.
- **We write the safe defaults that cassetter gives away.** Mitigation: they are small, and guarantees 2 and 6 each get a test.
- **Nothing was run.** That VCR.py replays a streamed response from today's OpenAI and Anthropic SDKs through `httpx2` is implied by its patch list and by LangChain's practice, not tested in this session. Mitigation: the scaffold sub-issue proves it first. If it fails, this decision is reopened, with cassetter as the fallback.
- **Sources not opened.** The eval frameworks the brief names (promptfoo, DeepEval, Inspect), Docker's `cagent` and EvalView were not read. It is uncertain whether one already offers a behavioural diff over recorded runs.

## Review Notes

The challenge pass has not yet run on this draft.

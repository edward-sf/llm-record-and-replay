# Domain-peer research

Researched on 2026-12-10 for the confirmed playback in `brief.md`. Every claim below links to a source opened in this session. Repository files were read through the GitHub API and are linked at `HEAD`; package facts come from the PyPI JSON API; download counts come from the pypistats API and are the "last month" figure on that day.

The core requirement, the thing the product cannot get wrong: a recorded suite replays offline with the same result every run, never reaches a provider, and never writes a secret into a file that gets committed.

## Peers

### 1. VCR.py (`vcrpy`)

- The Python port of Ruby's VCR: it records a test's HTTP interactions to a cassette file and replays them. MIT, 3,027 stars, v9.4.2 released 2026-11-02. [Repository](https://github.com/kevin1024/vcrpy), [releases](https://github.com/kevin1024/vcrpy/releases)
- Stack: pure Python, requires Python 3.11+, depends only on PyYAML and wrapt, built with setuptools. [pyproject.toml](https://github.com/kevin1024/vcrpy/blob/HEAD/pyproject.toml)
- Adoption: 10,937,954 downloads last month. [pypistats](https://pypistats.org/api/packages/vcrpy/recent)
- Interception: it patches the transport classes of each HTTP library in process. It patches both `httpx` and `httpx2` (`HTTPTransport.handle_request` and the async equivalent). [vcr/patch.py](https://github.com/kevin1024/vcrpy/blob/HEAD/vcr/patch.py), [installation](https://github.com/kevin1024/vcrpy/blob/HEAD/docs/installation.rst)
- Record modes: `once` (the default), `new_episodes`, `none` and `all`, stated to behave as Ruby VCR's do. `none` raises on any request that is not in the cassette. [usage](https://github.com/kevin1024/vcrpy/blob/HEAD/docs/usage.rst)
- Matching: the default is method, scheme, host, port, path and query. The request body is not part of the default. [configuration](https://github.com/kevin1024/vcrpy/blob/HEAD/docs/configuration.rst)
- Extension points, all documented: register your own request matcher, your own serializer and your own cassette persister; filter headers, query parameters and post data; hooks before a request or response is recorded. [advanced](https://github.com/kevin1024/vcrpy/blob/HEAD/docs/advanced.rst)
- Secrets: filtering is opt-in. Nothing is filtered unless the user configures it. [advanced, "Filter sensitive data from the request"](https://github.com/kevin1024/vcrpy/blob/HEAD/docs/advanced.rst)
- Cassette safety: the YAML serializer loads cassettes with a safe loader that refuses the Python object tags. [yamlserializer.py](https://github.com/kevin1024/vcrpy/blob/HEAD/vcr/serializers/yamlserializer.py)
- Lesson: YAML parsing is the slow part; the docs say VCR.py runs about ten times faster when PyYAML is built with libyaml. [installation](https://github.com/kevin1024/vcrpy/blob/HEAD/docs/installation.rst)

### 2. pytest-recording

- A pytest plugin that drives VCR.py. MIT, 615 stars, pushed 2026-12-09. [Repository](https://github.com/kiwicom/pytest-recording)
- Stack: Python 3.10+, depends on `vcrpy>=4.0.2` and `pytest>=6.2.5` and nothing else, built with hatchling, registered through the `pytest11` entry point. [pyproject.toml](https://github.com/kiwicom/pytest-recording/blob/HEAD/pyproject.toml)
- Adoption: 4,681,717 downloads last month. [pypistats](https://pypistats.org/api/packages/pytest-recording/recent)
- Replay-only by default: it uses the `none` record mode unless `--record-mode` says otherwise, to prevent unintended network requests. [README, "Default recording mode"](https://github.com/kiwicom/pytest-recording/blob/HEAD/README.md)
- It adds a `rewrite` mode that rewrites a cassette from scratch, a `vcr_config` fixture that forwards any option to VCR.py, and network blocking by mark or by `--block-network`, with an allow-list of hosts. [README](https://github.com/kiwicom/pytest-recording/blob/HEAD/README.md)

### 3. cassetter

- A newer HTTP cassette recorder with a Rust core and bindings for Python, Node, Go and Rust, all sharing one cassette format. MIT, 27 stars, v0.17.0 released 2026-10-29, first release 2026-02-22. [Repository](https://github.com/Kludex/cassetter), [PyPI](https://pypi.org/pypi/cassetter/json)
- Adoption: 596,250 downloads last month. Pydantic AI depends on it for its own tests and describes it as maintained by a Pydantic team member. [pypistats](https://pypistats.org/api/packages/cassetter/recent), [pydantic-ai pyproject.toml](https://github.com/pydantic/pydantic-ai/blob/HEAD/pyproject.toml)
- Stack: Python 3.11+, built with maturin, a pytest plugin on the `pytest11` entry point. [pyproject.toml](https://github.com/Kludex/cassetter/blob/HEAD/pyproject.toml)
- Why it exists: its README lists what it found wrong with VCR.py for this work: nothing is filtered by default, JSON bodies are stored as escaped strings, it is slow, and it leans on internals that break. It also says VCR.py loads YAML unsafely, which the current VCR.py source no longer does (see peer 1). [README, "Why?"](https://github.com/Kludex/cassetter/blob/HEAD/README.md)
- Interception: it wraps the transport of `httpx` and `httpx2`, and patches the session of the other libraries. Its specification says httpx is the only library with a proper transport API, and it rejected a recording proxy as harder to set up in CI and poor with TLS. [SPECIFICATION.md, section 2](https://github.com/Kludex/cassetter/blob/HEAD/SPECIFICATION.md)
- Safe by default: authorization and API-key headers, token query parameters and secret-looking JSON body fields are removed at write time, and user-supplied filters add to the built-in list instead of replacing it. [README, "Safe by default"](https://github.com/Kludex/cassetter/blob/HEAD/README.md)
- Format: YAML by default, with JSON bodies stored as structured YAML; TOML is the alternative. [README, "Cassette format"](https://github.com/Kludex/cassetter/blob/HEAD/README.md)
- Matching: method and URI by default; `json_body` with ignored JSON paths is available. Custom matcher functions are not supported; a URI normaliser is offered instead. [README, "Request matching" and the migration table](https://github.com/Kludex/cassetter/blob/HEAD/README.md)
- Streaming: an SSE response is recorded as one text body and replayed whole. The README says chunk boundaries are not preserved, that VCR.py behaves the same way, and that SSE parsers split on blank lines however the bytes arrive. [README, "Streaming / SSE support"](https://github.com/Kludex/cassetter/blob/HEAD/README.md)
- Stale recordings: it can fail a test that no longer sends a recorded request, find cassette files no test uses, and expire cassettes by age. [README, "Unplayed interactions", "Orphan detection", "Cassette expiry"](https://github.com/Kludex/cassetter/blob/HEAD/README.md)
- What it has not built: its specification lists "cassette semantic diffing" under Future. Its `verify` mode and `diff` command compare responses as JSON, text or SSE payloads. [SPECIFICATION.md, section 9](https://github.com/Kludex/cassetter/blob/HEAD/SPECIFICATION.md), [go/README.md](https://github.com/Kludex/cassetter/blob/HEAD/go/README.md)

### 4. aimock (CopilotKit)

- A mock server for AI applications: the application's SDK is pointed at a local port, which answers from fixtures. It was `llmock` until v1.7.0. MIT, 1,046 stars, pushed 2026-12-10. [Repository](https://github.com/CopilotKit/aimock), [README](https://github.com/CopilotKit/aimock/blob/HEAD/README.md)
- Stack: TypeScript on Node 20.15+, no runtime dependencies, tested with Vitest, shipped as an npm package, a Docker image and a GitHub Action. [package.json](https://github.com/CopilotKit/aimock/blob/HEAD/package.json), [README](https://github.com/CopilotKit/aimock/blob/HEAD/README.md)
- Record and replay: on a fixture miss it proxies to the real provider, saves the response as a JSON fixture, and replays it afterwards. [record-replay](https://github.com/CopilotKit/aimock/blob/HEAD/docs/record-replay/index.html)
- Matching is LLM-aware: a recorded fixture is keyed on the last user message, the normalised model, the turn index and whether the turn holds a tool result. A `requestTransform` strips volatile content such as timestamps before both recording and matching. [record-replay, "Fixture Auto-Generation" and "Request Transform"](https://github.com/CopilotKit/aimock/blob/HEAD/docs/record-replay/index.html)
- Stale fixtures: it stores a hash of the recorded request (messages, tool definitions, sampling settings, model) and warns at replay when a matching request hashes differently. It still serves the fixture. [record-replay, "Stale Fixtures"](https://github.com/CopilotKit/aimock/blob/HEAD/docs/record-replay/index.html)
- Streaming: a streamed response is collapsed into its content and tool calls, then re-streamed on replay with recorded timing; the README says the replayed chunk count may differ from the recording. [record-replay, "Stream Collapsing"](https://github.com/CopilotKit/aimock/blob/HEAD/docs/record-replay/index.html), [README](https://github.com/CopilotKit/aimock/blob/HEAD/README.md)
- CI: `--strict` answers any unmatched request with a 503 and forwards nothing, and strict wins over record mode. [record-replay, "Strict Mode"](https://github.com/CopilotKit/aimock/blob/HEAD/docs/record-replay/index.html)
- Secrets: no header is ever written, known secrets are replaced, and if a known secret survives redaction nothing is written. [record-replay, "Secrets"](https://github.com/CopilotKit/aimock/blob/HEAD/docs/record-replay/index.html)
- Beyond the core it ships MCP recording, chaos testing (rate limits, malformed JSON, disconnects) and daily drift tests against live APIs. [README, "Features"](https://github.com/CopilotKit/aimock/blob/HEAD/README.md)
- Lesson: its quick start warns that an SDK client built before the base URL is set talks to the real API. A base-URL redirect depends on the application's set-up order. [README, "Quick Start"](https://github.com/CopilotKit/aimock/blob/HEAD/README.md)

### 5. LangChain's standard tests (`langchain-tests`)

- The test package LangChain publishes for everyone who writes a chat-model integration. It replays provider traffic from cassettes. MIT, 150,613 stars for the monorepo. [Repository](https://github.com/langchain-ai/langchain)
- Stack: Python 3.11+, and it depends on `pytest-recording`, `vcrpy>=8.2.1` and `pytest-socket`. It did not write a recorder. [standard-tests pyproject.toml](https://github.com/langchain-ai/langchain/blob/HEAD/libs/standard-tests/pyproject.toml)
- What it had to add on top of VCR.py, in its shared configuration: placeholders for the authorization and API-key headers, the request body added to the matchers, and its own serializer writing gzipped YAML through `yaml.safe_dump`. [conftest.py](https://github.com/langchain-ai/langchain/blob/HEAD/libs/standard-tests/langchain_tests/conftest.py)
- Its documentation tells integrators that VCR records authentication headers and other sensitive information by default and that they must configure what is recorded. [chat_models.py, `enable_vcr_tests`](https://github.com/langchain-ai/langchain/blob/HEAD/libs/standard-tests/langchain_tests/integration_tests/chat_models.py)
- The OpenAI integration carries well over a hundred further lines of redaction for OAuth fields and JWTs in request and response bodies. [partners/openai/tests/conftest.py](https://github.com/langchain-ai/langchain/blob/HEAD/libs/partners/openai/tests/conftest.py)

### 6. Pydantic AI's test suite

- The tests of the Pydantic AI agent framework, which replay recorded provider traffic. MIT, 21,633 stars. [Repository](https://github.com/pydantic/pydantic-ai)
- Stack: Python 3.11+, uv, hatchling, ruff, pyright and mypy, coverage, `inline-snapshot` and `dirty-equals` for assertions. [pyproject.toml](https://github.com/pydantic/pydantic-ai/blob/HEAD/pyproject.toml), [Makefile](https://github.com/pydantic/pydantic-ai/blob/HEAD/Makefile)
- It records with cassetter, whose pytest plugin owns the `vcr` mark and fixture. [pyproject.toml](https://github.com/pydantic/pydantic-ai/blob/HEAD/pyproject.toml), [tests/conftest.py](https://github.com/pydantic/pydantic-ai/blob/HEAD/tests/conftest.py)
- Live calls are blocked globally: the suite sets `ALLOW_MODEL_REQUESTS = False`, and the user documentation recommends the same. [tests/conftest.py](https://github.com/pydantic/pydantic-ai/blob/HEAD/tests/conftest.py), [docs/testing.md](https://github.com/pydantic/pydantic-ai/blob/HEAD/docs/testing.md)
- Lesson on drift: a comment in its configuration says the default matchers ignore the body, so a request whose payload has drifted still replays against its old recording; the suite adds its own hook to catch that. [tests/conftest.py](https://github.com/pydantic/pydantic-ai/blob/HEAD/tests/conftest.py)
- Lesson on stale cassettes: it fails a test whose cassette has interactions that were never played. [tests/conftest.py](https://github.com/pydantic/pydantic-ai/blob/HEAD/tests/conftest.py)
- For unit tests it recommends not recording at all, and swapping in a fake model instead. [docs/testing.md](https://github.com/pydantic/pydantic-ai/blob/HEAD/docs/testing.md)

## Direct lookalikes that are not production-grade

A search for LLM record-and-replay libraries returned a crop of single-author Python packages, all first published in 2026. They are not peers, because none shows production use, but they occupy the brief's exact idea and the owner should know they exist.

| Package | First and last release | Releases | What it says it is |
| :--- | :--- | :--- | :--- |
| [llmvcr](https://pypi.org/pypi/llmvcr/json) | 2026-03-04, same day | 1 | Record and replay LLM API responses |
| [evalcraft](https://pypi.org/pypi/evalcraft/json) | 2026-03-06 to 2026-10-05 | 14 | Recorded agent runs with tool-call, schema, cost and semantic assertions, and a diff of two runs |
| [reel-vcr](https://pypi.org/pypi/reel-vcr/json) | 2026-05-15, same day | 1 | VCR for LLM APIs, including streaming |
| [cuesheet](https://pypi.org/pypi/cuesheet/json) | 2026-05-21, same day | 2 | "Like vcr.py but for LLM SDKs" |
| [llm-mock](https://pypi.org/pypi/llm-mock/json) | 2026-05-21 to 2026-07-12 | 6 | pytest plugin replaying OpenAI and Anthropic calls |
| [promptecho](https://pypi.org/pypi/promptecho/json) | 2026-06-06 to 2026-06-10 | 4 | Record and replay built for LLM traffic |
| [cendor-cassette](https://pypi.org/pypi/cendor-cassette/json) | 2026-07-05 to 2026-07-27 | 4 | Record and replay with a `rerecord` mode that reports drift, and semantic matching on local embeddings |
| [llmtivo](https://pypi.org/pypi/llmtivo/json) | 2026-08-13 to 2026-08-23 | 7 | Record LLM calls once, replay from the filesystem |
| [standin](https://pypi.org/pypi/standin/json) | 2026-09-06, same day | 3 | A stand-in for the real LLM in tests |

- Two of them already combine the brief's differentiators. evalcraft has tool-trajectory and JSON-schema assertions and a run diff, and its semantic check calls an LLM judge. cendor-cassette has re-record drift reporting and an opt-in local-embedding scorer built on `model2vec`. [evalcraft](https://pypi.org/pypi/evalcraft/json), [cendor-cassette](https://pypi.org/pypi/cendor-cassette/json)
- Neither has users to speak of: evalcraft had 62 downloads last month and llm-mock 194. [evalcraft](https://pypistats.org/api/packages/evalcraft/recent), [llm-mock](https://pypistats.org/api/packages/llm-mock/recent)
- Most stopped within weeks of their first release, as the table shows.

## What the integration targets are built on

- The OpenAI Python SDK depends on `httpx2>=2.12.0`, and the Anthropic Python SDK on `httpx2>=2.0.0`. Neither depends on `httpx`. Both support Python 3.10+. [openai pyproject.toml](https://github.com/openai/openai-python/blob/HEAD/pyproject.toml), [anthropic pyproject.toml](https://github.com/anthropics/anthropic-sdk-python/blob/HEAD/pyproject.toml)
- `httpx2` is a separate package published from `pydantic/httpx2`, described as the next generation HTTP client, requiring Python 3.11+, first published 2026-05-11. [PyPI](https://pypi.org/pypi/httpx2/json)
- `langchain-openai` depends on `openai>=2.45.0` and `langchain-anthropic` on `anthropic>=0.120.0`. LangChain's provider packages sit on the official SDKs. [langchain-openai](https://github.com/langchain-ai/langchain/blob/HEAD/libs/partners/openai/pyproject.toml), [langchain-anthropic](https://github.com/langchain-ai/langchain/blob/HEAD/libs/partners/anthropic/pyproject.toml)
- The MCP Python SDK depends on `httpx2>=2.10.0`, and its dependency notes also mention stdio servers, which are not HTTP. [python-sdk pyproject.toml](https://github.com/modelcontextprotocol/python-sdk/blob/HEAD/pyproject.toml)
- Downloads last month, as a measure of what applications are written against: `openai` 406,704,557; `anthropic` 219,412,071; `langchain-core` 161,747,058; `litellm` 117,650,608; `langgraph` 63,503,538; `langchain-openai` 49,292,090; `pydantic-ai-slim` 39,165,961; `llama-index-core` 5,513,361. [openai](https://pypistats.org/api/packages/openai/recent), [anthropic](https://pypistats.org/api/packages/anthropic/recent), [langchain-core](https://pypistats.org/api/packages/langchain-core/recent), [litellm](https://pypistats.org/api/packages/litellm/recent), [langgraph](https://pypistats.org/api/packages/langgraph/recent), [langchain-openai](https://pypistats.org/api/packages/langchain-openai/recent), [pydantic-ai-slim](https://pypistats.org/api/packages/pydantic-ai-slim/recent), [llama-index-core](https://pypistats.org/api/packages/llama-index-core/recent)

## Local embedding libraries

- `sentence-transformers` requires `torch>=2.2` and `transformers`; 22,629,885 downloads last month. [PyPI](https://pypi.org/pypi/sentence-transformers/json), [pypistats](https://pypistats.org/api/packages/sentence-transformers/recent)
- `fastembed` requires `onnxruntime` and no torch; 9,098,413 downloads last month. [PyPI](https://pypi.org/pypi/fastembed/json), [pypistats](https://pypistats.org/api/packages/fastembed/recent)
- `model2vec` requires numpy, tokenizers and safetensors, with neither torch nor onnxruntime; 1,669,617 downloads last month. [PyPI](https://pypi.org/pypi/model2vec/json), [pypistats](https://pypistats.org/api/packages/model2vec/recent)
- All three depend on `huggingface-hub`, so a model is fetched over the network the first time it is used. [same PyPI pages]

## Synthesis

### 1. Where the peers converge

- **Interception in process, at the HTTP client.** VCR.py and cassetter both hook the client's transport, and cassetter considered and rejected a proxy. aimock is the exception because it serves every language from one server.
- **One record-mode vocabulary.** `none`, `once`, `new_episodes` and `all` run from Ruby VCR through VCR.py, pytest-recording and cassetter, behind the same `--record-mode` flag and `vcr` mark.
- **Replay-only in CI, enforced twice.** The recorder refuses unmatched requests (`none`, `--strict`), and a second guard blocks the network or the model client (`--block-network`, `pytest-socket`, `ALLOW_MODEL_REQUESTS`).
- **Text cassettes committed to git.** YAML for VCR.py, cassetter and LangChain; JSON for aimock. None uses JSONL.
- **The default matcher is not enough for LLM traffic.** Every LLM call is a POST to one URL, so method and URI cannot tell two prompts apart. LangChain adds the body, Pydantic AI adds a drift hook, aimock keys on message fields.
- **Secrets need more than a header filter.** LangChain and cassetter each moved to scrubbing by default, and LangChain's OpenAI integration shows the bodies need scrubbing too.
- **Streams are stored as a whole body.** No peer keeps the original chunk boundaries.
- **The two reference frameworks did not write a recorder.** LangChain layers on VCR.py through pytest-recording, and Pydantic AI on cassetter.

### 2. Where the brief's stack diverges, and whether that is justified

- **A custom `httpx` transport: not justified.** The brief's premise is out of date, since both SDKs now use `httpx2`. More important, recording is a maintained commodity that both reference frameworks reuse, and VCR.py already patches `httpx` and `httpx2`. The product's own work is the layer none of the production peers has: LLM-aware matching, behavioural assertions and a behavioural diff. **Position:** build on VCR.py through pytest-recording, and write no interceptor.
- **VCR.py over cassetter: justified, with a cost.** cassetter does more out of the box (safe defaults, structured bodies, JSON-path matching, stale detection), but it is pre-1.0, ten months old, has no custom matchers, and owns its cassette format. VCR.py's matcher and serializer are documented extension points, so the product can own its matching and its on-disk format, which the 1.0 stability promise needs. The cost is writing the safe defaults that cassetter gives away.
- **Python 3.12+: not justified.** Every Python peer supports 3.11, and `httpx2` itself requires 3.11. **Position:** Python 3.11+.
- **Python at all: justified.** Every in-process peer is Python because the applications and both SDKs are, and the SDK download counts dwarf everything else. aimock reaches other languages only by being a separate server.
- **`--record-mode=none|new|all`: not justified.** The domain already has a vocabulary and a flag of that exact name. **Position:** keep pytest-recording's modes unchanged.
- **A Pydantic cassette schema in YAML or JSONL: partly.** YAML with structured JSON bodies is where cassetter and LangChain both ended up, and it reads well in review. JSONL has no precedent. A separate schema library is not needed to write a VCR.py serializer.
- **SSE replayed "with original boundaries": not justified as a guarantee.** No peer does it, and cassetter argues SSE parsers do not need it. **Position:** replay a stream so the SDK yields the same events, and promise nothing about byte boundaries.
- **A local embedding model as an optional extra: justified, with a catch.** It keeps the owner's "no paid models" constraint, which evalcraft's LLM judge would break. The catch is that every candidate downloads its model on first use, which a network-blocked CI run forbids, so the model must be cached or vendored. `fastembed` is the middle choice: no torch, and five times the adoption of `model2vec`.
- **`rich` for terminal output: not justified.** A pytest plugin already has pytest's terminal reporter, and pytest-recording ships with two dependencies.
- **`uv` and a hatchling build: justified.** cassetter, Pydantic AI and pytest-recording all use uv in CI, and two of the three build with hatchling.
- **SDKs or LangChain first: both, at no extra cost.** LangChain's provider packages call the official SDKs, which call `httpx2`, so one recording layer sees all of it. What must be provider-specific is the reading of the wire format, and there are two that matter: OpenAI-compatible and Anthropic Messages. The portfolio signal comes from the example suite, which should show a LangGraph agent and a bare-SDK application passing on the same harness.

### 3. Guarantees the domain treats as non-negotiable

1. In replay-only mode no request reaches the network, and a request with no recording fails the test loudly.
2. A secret is never written to a cassette, in headers or in bodies.
3. The same sequence of requests always replays the same responses. VCR.py plays each recorded interaction once, in file order, so equal requests are answered in the order they were recorded.
4. A recording that no longer matches what the application sends is reported, not silently served.
5. Loading a cassette cannot execute code.

### 4. What the peers treat as core, and what as extension

- **Core:** record modes, replay, request matching, secret filtering, the pytest integration, and streamed responses replayed as a body.
- **Extension:** MCP recording and fault injection (aimock ships both, as features apart from record and replay); checks against the live API (aimock's drift tests, cassetter's `verify`); cassette expiry; gRPC and WebSocket; other languages.
- **Open ground:** behavioural assertions and a behavioural diff. cassetter lists semantic diffing as future work, and aimock only flags a changed request hash. The only packages that attempt it have almost no users. That is where this product is distinct among the production peers, though not among the 2026 lookalikes.

## Quality gates (named, not installed)

- **Format and lint:** `ruff format --check` and `ruff check`. [cassetter ci.yml](https://github.com/Kludex/cassetter/blob/HEAD/.github/workflows/ci.yml), [Pydantic AI Makefile](https://github.com/pydantic/pydantic-ai/blob/HEAD/Makefile), [pytest-recording pre-commit](https://github.com/kiwicom/pytest-recording/blob/HEAD/.pre-commit-config.yaml)
- **Type checking:** `mypy`, which cassetter and pytest-recording run; Pydantic AI runs pyright first and mypy as well. [cassetter ci.yml](https://github.com/Kludex/cassetter/blob/HEAD/.github/workflows/ci.yml), [pytest-recording pre-commit](https://github.com/kiwicom/pytest-recording/blob/HEAD/.pre-commit-config.yaml), [Pydantic AI Makefile](https://github.com/pydantic/pydantic-ai/blob/HEAD/Makefile)
- **Tests:** `pytest --strict-config --strict-markers` under `coverage`. [cassetter ci.yml](https://github.com/Kludex/cassetter/blob/HEAD/.github/workflows/ci.yml)
- **Network guard in the test run:** `--block-network` from pytest-recording. [README](https://github.com/kiwicom/pytest-recording/blob/HEAD/README.md)
- **Dependency matrix:** tests against the latest versions of the libraries it hooks, which cassetter runs as its own workflow. [cassetter workflows](https://github.com/Kludex/cassetter/tree/HEAD/.github/workflows)
- **Workflow and spelling checks:** `actionlint`, `zizmor` and `typos`. [pytest-recording pre-commit](https://github.com/kiwicom/pytest-recording/blob/HEAD/.pre-commit-config.yaml)
- **Dependency audit:** none of the peer CI files opened here runs one. The repository's Dependabot configuration is the cover, and the scaffold sub-issue decides whether to add an audit step.

## What was not opened, and what that leaves uncertain

- **No waiver was needed.** Web access worked for GitHub, PyPI and pypistats.
- **aimock's documentation was read from the HTML files in its repository,** not from its hosted site, so the hosted site could differ.
- **The eval frameworks the brief names (promptfoo, DeepEval, Inspect) were not opened,** and neither were Docker's `cagent` or EvalView, which evalcraft's description names as shipping recorded-session replay. No claim here rests on them. It is uncertain whether one of them already offers a behavioural diff.
- **Ruby VCR, Polly.JS, nock and go-vcr were confirmed to exist and be maintained, and not read further.** The cross-language convergence claim rests on VCR.py's statement that its modes match Ruby VCR's.
- **Nothing was run.** That VCR.py replays a streamed OpenAI or Anthropic response correctly through `httpx2` with today's SDKs is what its patch list and the two frameworks' practice imply, not something this session tested. It is the first thing the scaffold work should prove.
- **Download counts are one day's reading** and include CI and mirror traffic.

## Corrections after the challenge pass

The challenge pass on ADR-0001 read further sources and found two things these notes had wrong or had left out. Both are corrected here and in the ADR.

- **Pydantic AI left pytest-recording for cassetter on 2026-09-28.** The notes above recorded only that it records with cassetter. The two reference frameworks agree on reusing a recorder and disagree on which. [pydantic-ai pull request 8893](https://github.com/pydantic/pydantic-ai/pull/8893)
- **Guarantee 3 in the synthesis was worded too strongly** and is reworded above. [vcr/cassette.py](https://github.com/kevin1024/vcrpy/blob/HEAD/vcr/cassette.py)

Further facts it established, each checked again in this session:

- pytest-recording's `--block-network` is off by default; only the record mode defaults to `none`. It refuses to load beside pytest-vcr. [plugin.py](https://github.com/kiwicom/pytest-recording/blob/HEAD/src/pytest_recording/plugin.py)
- In `rewrite` mode pytest-recording removes the cassette before it builds the VCR object. [_vcr.py](https://github.com/kiwicom/pytest-recording/blob/HEAD/src/pytest_recording/_vcr.py)
- VCR.py serializes a cassette before it opens the file, has a `before_save_interaction` hook and a `filter_sensitive_data` option, and exposes `play_count` and `all_played` on a cassette. [filesystem.py](https://github.com/kevin1024/vcrpy/blob/HEAD/vcr/persisters/filesystem.py), [advanced](https://github.com/kevin1024/vcrpy/blob/HEAD/docs/advanced.rst), [cassette.py](https://github.com/kevin1024/vcrpy/blob/HEAD/vcr/cassette.py)
- VCR.py's httpx stub joins the whole response stream while recording. [httpx_stubs.py](https://github.com/kevin1024/vcrpy/blob/HEAD/vcr/stubs/httpx_stubs.py)

Left unreconciled: both SDKs declare Python 3.10+ and depend on `httpx2`, whose PyPI metadata requires 3.11+. The decision's floor of 3.11 does not depend on resolving it.

The challenge pass also reported, from sources this session did not reopen, that fastembed tries its local cache before the network and honours `HF_HUB_OFFLINE`, that the Anthropic SDK wraps and retries a non-SDK exception, and that the MCP client opens a long-lived event stream. The ADR's trade-offs rest on those three as the challenge pass reported them.

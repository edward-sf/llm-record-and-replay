# ADR-0001: A pytest plugin layered on VCR.py

- **Status:** Accepted. Its central assumption was verified on 2026-12-10; see [Verification](#verification).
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
| VCR.py | [kevin1024/vcrpy](https://github.com/kevin1024/vcrpy) | Pure Python 3.11+, PyYAML and wrapt | The domain's record modes and cassette model. It patches both `httpx` and `httpx2`, and its matcher, serializer and persister are documented extension points. Its default matcher ignores the body, it filters no secret unless configured, and it buffers a whole response while recording. |
| pytest-recording | [kiwicom/pytest-recording](https://github.com/kiwicom/pytest-recording) | Python 3.10+, depends only on VCR.py and pytest | Replay-only by default, `--record-mode`, opt-in network blocking, and a `pytest_recording_configure` hook that hands a plugin the VCR instance. |
| cassetter | [Kludex/cassetter](https://github.com/Kludex/cassetter) | Rust core, Python 3.11+ binding, maturin | The newest recorder: safe by default, structured YAML bodies, JSON-body matching with ignored paths, a failure on unplayed interactions, one cassette per concurrent task. Pre-1.0, first released 2026-02, no custom matchers, no network blocking. It lists semantic diffing as future work. |
| aimock | [CopilotKit/aimock](https://github.com/CopilotKit/aimock) | TypeScript on Node, a server with no dependencies | The LLM-specific reference: matching keyed on message fields, a request transform for volatile content, stale-fixture warnings, strict mode for CI, and MCP recording and chaos testing as separate features. It works by redirecting the SDK's base URL. |
| LangChain standard tests | [langchain-ai/langchain](https://github.com/langchain-ai/langchain/blob/HEAD/libs/standard-tests/pyproject.toml) | Python 3.11+, pytest-recording, VCR.py, pytest-socket | LangChain did not write a recorder. On top of VCR.py it adds header placeholders, body matching and its own safe YAML serializer. |
| Pydantic AI test suite | [pydantic/pydantic-ai](https://github.com/pydantic/pydantic-ai/pull/8893) | Python 3.11+, uv, hatchling, ruff, pyright, cassetter | It also reuses a recorder, but it replaced pytest-recording with cassetter on 2026-09-28. It blocks live model requests globally and adds its own checks for drifted payloads and unplayed interactions. |

The two reference frameworks therefore agree on reusing a recorder and disagree on which one. LangChain is on VCR.py through pytest-recording; Pydantic AI left that pair ten weeks before this decision.

**Problems found in the brief's proposal:**

- **Its premise for the interceptor is out of date.** The OpenAI SDK now depends on `httpx2>=2.12.0` and the Anthropic SDK on `httpx2>=2.0.0`; neither depends on `httpx`. ([openai](https://github.com/openai/openai-python/blob/HEAD/pyproject.toml), [anthropic](https://github.com/anthropics/anthropic-sdk-python/blob/HEAD/pyproject.toml))
- **It builds what both reference frameworks reuse.** LangChain and Pydantic AI each layer their LLM tests on an existing recorder, and VCR.py already patches both HTTP clients.
- **Python 3.12+ cuts off users every peer serves.** Every Python peer supports 3.11.
- **Its record modes rename an established vocabulary.** `none`, `once`, `new_episodes` and `all` run from Ruby VCR through VCR.py, pytest-recording and cassetter under the same flag name.
- **No peer preserves stream chunk boundaries.** VCR.py and cassetter replay a stream as one body, and aimock re-synthesises it.
- **Every local embedding library downloads its model on first use,** which a network-blocked CI run forbids unless the model is cached. ([fastembed](https://pypi.org/pypi/fastembed/json), [sentence-transformers](https://pypi.org/pypi/sentence-transformers/json), [model2vec](https://pypi.org/pypi/model2vec/json))
- **The idea is not new.** At least nine single-author packages published on PyPI in 2026 record and replay LLM calls, and two of them, [evalcraft](https://pypi.org/pypi/evalcraft/json) and [cendor-cassette](https://pypi.org/pypi/cendor-cassette/json), already pair recording with behavioural assertions or drift reports. None shows real adoption: evalcraft had 62 downloads in the last month.

## Decision

The product is a pytest plugin that adds an LLM-aware layer to VCR.py and writes no recorder of its own.

**The stack, by component:**

- **Language: Python 3.11+.** Every in-process peer is Python because the applications and both SDKs are, and 3.11 is the floor VCR.py, cassetter, Pydantic AI, LangChain's standard tests and `httpx2` share.
- **Test integration: a pytest plugin on top of pytest-recording.** It keeps pytest-recording's `vcr` mark, `--record-mode` flag and record modes, and configures the recorder through the `pytest_recording_configure` hook.
- **Recording and interception: VCR.py.** It patches the `httpx` and `httpx2` transports, so the OpenAI and Anthropic SDKs are covered, and so is LangChain, whose provider packages call those SDKs.
- **Replay guard: ours, built on pytest-recording's blocking and VCR.py's play counts.** pytest-recording blocks the network only when asked, and only replay-only is its default, so the plugin turns blocking on itself for every test in replay-only mode. At the end of a test it fails the test when a request went unmatched or a recorded interaction went unplayed, using the cassette's public `play_count` and `all_played`. This enforces guarantee 1, and it is the stale-recording check that Pydantic AI and cassetter each added.
- **Matching: a custom VCR.py matcher on the parsed JSON body.** It compares the whole body minus a documented list of volatile fields per wire format, after one team-supplied normalising hook, which is aimock's request transform. A request in an unknown format is matched on its whole body. This enforces guarantee 4, and it is the body-aware matching that LangChain, Pydantic AI and aimock each had to add. The matching rules are part of the contract frozen at 1.0.
- **Cassette format and redaction: our own serializer, registered with VCR.py.** YAML with bodies stored as structured data, written and loaded with safe functions, carrying a format version. Redaction runs inside it, because it is the one point every write passes through and a team's own `vcr_config` hooks cannot replace it by accident. VCR.py serializes before it opens the file, so raising there leaves the disk untouched; that is how a write is refused when a known credential remains or a body cannot be decoded (guarantee 2). Owning the serializer is also what lets the format be frozen (guarantee 6).
- **Secret scan: a command that searches cassettes for key patterns,** for use before a commit. It is the only cover for a secret that appears in a response alone.
- **Wire readers: one for OpenAI-compatible traffic and one for the Anthropic Messages API.** They serve the assertions and the diff only, and read JSON without importing an SDK.
- **Assertions: plain functions that read the exchanges a test played.** Schema checks use the `jsonschema` library, since tool inputs are described in JSON Schema.
- **Semantic checks: an optional extra built on `fastembed`.** It needs no torch and no model API, which keeps guarantee 5 and the owner's constraint. The model name and revision are pinned, the extra loads the model from the local cache only, and a separate command downloads it, which the CI template runs on a cache miss before pytest starts. The scorer is replaceable with any function of two strings.
- **Diff: a command, run after a re-record, that compares the working tree's cassettes with a git ref.** pytest-recording deletes a cassette before a `rewrite` and before any plugin hook runs, so git is the only place the old version survives. The command prints plain text and writes a Markdown file for pull requests.
- **Packaging and tooling: `uv`, a hatchling build, PyPI, GitHub Actions.** cassetter, Pydantic AI and pytest-recording all use uv in CI, and two of the three build with hatchling.
- **Quality gates:** `ruff format --check` and `ruff check`; `mypy` in strict mode; `pytest --strict-config --strict-markers` under `coverage`, with the network blocked; and a matrix job against the latest VCR.py and SDK versions.
- **Documentation: Markdown in the repository, published with MkDocs on GitHub Pages.** This is kept from the brief. The research did not test it, and the peers differ here.
- **Example suite: a LangGraph agent and a bare-SDK RAG application on the same harness.** One recording layer serves both, and together they show the framework and the SDKs the owner's target roles work with.

**What the decision rules out:**

- An HTTP interceptor, transport or socket patch of our own. There is one possible exception, named under the trade-offs: a narrow playback shim, if injecting a timeout stays in `v1.0.0`.
- A proxy or mock server.
- Importing a provider SDK in the core package. Wire readers read JSON.
- Any call to a model API from an assertion or from the diff, including an LLM used as a judge.
- A network request in the test suite, and a model download inside a test.
- `rich`, and Pydantic as a cassette schema. Neither is needed to write a VCR.py serializer or a plain-text report.
- A second language before `v1.0.0`.

## Alternatives Considered

Six alternatives were weighed, starting with the brief's own.

- **The brief's proposal: a custom `httpx` transport with its own cassette schema.** Not chosen. It would need to hook two HTTP clients now, not one, and it rebuilds the part of the product that is a maintained commodity, while LangChain and Pydantic AI both reuse a recorder. What the brief got right is kept: Python, pytest, replay-only CI with sockets blocked, redaction by default, YAML, a local embedding model as an extra, `uv`, PyPI and MkDocs.
- **cassetter as the recording layer.** The closest call, and the evidence is split. It ships much of what we must write on VCR.py: safe defaults, structured bodies, JSON-body matching with ignored paths, a failure on unplayed interactions, and one cassette per concurrent task. Pydantic AI moved to it from pytest-recording in September 2026. Not chosen for two reasons that stand: it is pre-1.0, with twenty-two releases in its first ten months, and it owns its cassette format, so we could not promise a stable format on top of it. It also has no network blocking and no custom matcher. Revisit when cassetter reaches 1.0.
- **VCR.py without pytest-recording.** Not chosen. We would rewrite the mark, the flag, cassette paths and the blocking mechanism that pytest-recording already ships with two dependencies.
- **A mock server, or adopting aimock.** Not chosen. A server reaches every language, which this product does not need, and it depends on the application setting a base URL before it builds its client. cassetter weighed a proxy and rejected it for the same set-up cost in CI.
- **Capturing at the framework level, through LangChain callbacks.** Not chosen. It would tie the product to one framework and miss applications written on a bare SDK. Recording at the wire sees both, because LangChain calls the SDKs.
- **Not building it, and adopting evalcraft or cendor-cassette.** Not chosen. Neither has users, each has a single author, and evalcraft's semantic check calls a paid model, which the owner ruled out. The project is also a portfolio piece, which adopting someone else's package would not serve.

## Consequences

The decision trades control over the recording layer for a smaller product whose own code is all LLM-specific.

### Positive

- The project writes no interception code, so a change in how the SDKs make requests, such as the move to `httpx2`, is absorbed by VCR.py.
- The on-disk format and the matching rules are ours, so they can be frozen at 1.0.
- A team that already uses `@pytest.mark.vcr` keeps its marks and its workflow.
- The project's effort goes into what no production peer has: behavioural assertions and a behavioural diff.
- The stack is the one LangChain's standard tests use.

### Trade-offs

- **Fit and signal.** Building on VCR.py shows judgement and LLM-specific work, and shows less from-scratch infrastructure than the brief's interceptor would. For application and forward-deployed roles the two point the same way; the owner decides at Gate 1 whether they agree.
- **The industry is split on the recorder.** One of the two reference frameworks left this stack for cassetter. Mitigation: the plugin's own code touches VCR.py through three documented extension points and reads cassettes through its own serializer, which bounds the cost of moving. Revisit at cassetter 1.0.
- **The product is not novel.** Small lookalikes exist. Mitigation: the design document says so plainly and sets out what differs, which is execution and the production-grade base. Revisit if one of them gains real adoption.
- **We depend on VCR.py's behaviour.** A release could change how a transport is patched, and "replays on any 1.x" spans its major versions. Mitigation: the supported VCR.py range is part of the stability promise, and the matrix job runs against the latest versions.
- **A team's own configuration can switch the guarantees off.** A `vcr_config` that sets `match_on` or `serializer` replaces ours, and pytest-recording refuses to load beside pytest-vcr. Mitigation: the guarantees are stated for default settings, the plugin warns when its matcher or serializer is replaced, and the adoption guide says old cassettes are re-recorded, since they were written unredacted.
- **Matching is strict, so an SDK upgrade can cause misses.** A new field in the request body is a different request. Mitigation: the ignore list is documented and extensible, and the miss message names the differing field.
- **Equal requests are answered in recorded order.** VCR.py plays the first unplayed match. Two concurrent requests that are equal under the matcher but were recorded with different responses can swap between runs. Mitigation: documented, with the normalising hook as the way to tell them apart.
- **Every HTTP call in a marked test is recorded,** including an incidental download, which then depends on the recording machine's caches. Mitigation: a setting for which hosts are recorded, decided in its sub-issue.
- **Network blocking covers Python sockets.** A client with its own C or Rust sockets is not blocked, and with blocking on, a local database is blocked too until loopback is allowed. Mitigation: both are documented, and loopback is one setting.
- **Streams replay as one body.** A test of how an application handles a partly delivered event cannot be written. Mitigation: it is a stated non-goal. Revisit if users ask for it.
- **Injecting a timeout needs a playback shim.** VCR.py has no playback-time hook, so a timeout marker needs one narrow patch where a response is played, which this decision otherwise rules out. A rate limit or a malformed response needs none, because each is an edit to recorded data. The roadmap decides whether timeouts are worth the exception.
- **MCP recording is narrow.** VCR.py buffers a whole response while recording, so a long-lived event stream, or a server that sends a request and waits, cannot be recorded. That leaves request-and-response tool calls over Streamable HTTP, and it needs a third wire reader, for JSON-RPC. MCP over stdio is out of reach entirely.
- **The semantic extra needs a warm cache.** Mitigation: the download command and the CI template above, and a clear failure when the model is absent.
- **We write the safe defaults that cassetter gives away.** Mitigation: they are small, and guarantees 1, 2, 4 and 6 each get a test.
- **Nothing was run when this was decided.** That VCR.py replays a streamed response from today's OpenAI and Anthropic SDKs through `httpx2` was implied by its patch list and by LangChain's practice, not tested. It has since been run, and it holds: see [Verification](#verification). Its `aiohttp` and `requests` patches are still untested.
- **Sources not opened.** The eval frameworks the brief names (promptfoo, DeepEval, Inspect), Docker's `cagent` and EvalView were not read. It is uncertain whether one already offers a behavioural diff over recorded runs.

## Verification

The sub-issue "Prove record and replay through VCR.py for both SDKs" ([#3](https://github.com/edward-sf/pytest-llm-recording/issues/3)) ran the assumption this decision rests on. **The decision holds.** cassetter stays the alternative to revisit at its 1.0, not a fallback in use.

**What was run, on 2026-12-10.** `tests/test_sdk_replay.py` holds eight tests marked `vcr`: OpenAI Chat Completions and Anthropic Messages, each streamed and not streamed, each through the synchronous and the asynchronous client. Each was recorded once against the live API and is replayed from a committed cassette with `--record-mode=none` and the network blocked.

- **Versions:** `vcrpy` 9.4.2, `pytest-recording` 0.15.0, `openai` 3.66.0, `anthropic` 2.20.0 and `httpx2` 2.18.1. Recorded on Python 3.15 and replayed on 3.11 and 3.15; CI replays on 3.11 to 3.15.
- **Streams replay with the same SDK events.** The run that records a cassette saves what the SDK returned beside it, and every replay is compared with that baseline. The Anthropic stream replays as the same seven events and the OpenAI stream as the same eleven chunks, with the same payloads.
- **Replay is repeatable.** `make replay` runs the suite three times and compares the three lists of results; CI runs it in one job.
- **New releases are watched.** The `Latest versions` workflow replays the cassettes every day against the newest `vcrpy`, `pytest-recording`, `openai`, `anthropic` and `httpx2`. It holds no key and cannot record.

**What the run showed that later sub-issues must handle:**

- **A recorded failure replays as a failure.** VCR.py wrote a `429` response to a cassette as readily as a `200`. A recording run that fails leaves a cassette that replays the error until it is deleted. The recording workflow should say so, or refuse to keep it.
- **The SDKs need no response header but `content-type`.** The test cassettes keep three request headers and two response headers and drop the rest, and both SDKs replay from them. The serializer can therefore redact response headers by keeping a short list, not by naming what to remove.
- **`zstd` is a gap.** On Python 3.14 and later `httpx2` asks for `zstd`, and VCR.py 9.4.2 decodes only `gzip`, `deflate` and, where `brotli` is installed, `br`. Every body in these recordings was stored as text, so neither provider exercised the gap. A body that did arrive as `zstd` would be stored compressed and would replay only where `zstd` can be decoded. The serializer's refusal to write a body it cannot decode covers this.
- **VCR.py's default matching ignores the body,** as the Context notes. The tests add `body` to `match_on` until the plugin's own matcher exists.

**Still unverified:** VCR.py's `aiohttp` and `requests` patches, the OpenAI Responses API, tool calls, and recording on any Python other than 3.15.

**What building the replay guard showed, on 2026-12-10.** The sub-issue "Block the network and fail on unmatched requests in replay-only mode" ([#4](https://github.com/edward-sf/pytest-llm-recording/issues/4)) wrote the guard. It needed no interceptor, transport or socket patch of our own, and it corrects one statement in the Decision. The guard is described in [docs/replay-guard.md](../replay-guard.md).

- **pytest-recording's block needed only to be switched on.** The plugin sets pytest-recording's `--block-network` option for every run. pytest-recording itself lets a marked test through in a record mode and keeps an unmarked test blocked. Loopback is one flag, `--allow-loopback`, which adds three patterns to pytest-recording's `--allowed-hosts`.
- **`play_count` and `all_played` cannot show an unmatched request.** The Decision says the guard uses them. VCR.py 9.4.2 keeps no record of a request it refuses, and a refused request leaves every play count as it was: a second copy of a played request, or any request against a missing cassette, changes nothing the cassette exposes. Those two properties still serve the unplayed-interaction check, which is a later sub-issue.
- **The guard therefore watches one public cassette method, which is a fourth point of contact with VCR.py.** For every request it refuses, VCR.py calls the cassette's `find_requests_with_most_matches` to build its error. The guard wraps that method on the test's own cassette for the length of the test and notes each call. This is not HTTP interception, but it is not one of the three extension points named under the trade-offs either, and it rests on VCR.py continuing to make that call. The guard's tests fail if it stops, and the `Latest versions` workflow runs them every day.
- **The block's limits are wider than the trade-off states.** Besides a client with its own sockets, it does not stop connectionless UDP, a DNS lookup or a subprocess. It also does not cover asyncio on Windows, whose default event loop connects through `ConnectEx`: on a Windows runner in CI, an async test that is not marked `vcr` reached a local server with the block on, while synchronous clients were blocked and marked tests replayed as on Linux. The tests record that gap as a strict expected failure, so the Windows job fails when it closes. A blocked connection whose error the application catches does not fail the test, although the network is still not reached; the Anthropic SDK wraps that error in its own `APIConnectionError`, and the OpenAI SDK does not.
- **VCR.py's own error can print a credential.** Its message for a refused request includes the URL with its query string, the start of the body when the body is matched on, and the header values when `headers` is matched on. VCR.py's own filter options do not apply to that message. Neither supported provider carries its key in the URL or the body, and replay needs no real key. The guard's own report prints none of these, but it cannot change the error pytest shows when the application does not catch it. The matcher and redaction sub-issues should decide whether that needs more.

**What building the serializer showed, on 2026-12-10.** The sub-issue "Write cassettes as safe, structured, versioned YAML" ([#5](https://github.com/edward-sf/pytest-llm-recording/issues/5)) wrote the serializer. The format is described in [docs/cassette-format.md](../cassette-format.md).

- **The serializer needed VCR.py's persister as well.** A VCR.py serializer is given text and never the file's path, and VCR.py's own persister writes in the machine's encoding with the machine's line endings. The plugin therefore registers its own persister in place of the one `pytest-recording` registers, and takes from that one only the extra cassettes a `vcr` mark names. It reads and writes UTF-8 with Unix line endings, and an error names the one file at fault. The persister is one of the three extension points named under the trade-offs.
- **Structured bodies and exact replay pull against each other.** A JSON body stored as data is written again on replay, so its bytes can change. The serializer stores JSON as data only when one of two known layouts gives back the exact bytes, and as text otherwise. It also reads back everything it writes and refuses a write that would replay differently.
- **VCR.py 9.4.2 already loads YAML with a restricted loader.** It refuses arbitrary Python objects but still builds five Python-specific tags, among them a `BytesIO` and an iterator. The plugin's serializer uses PyYAML's plain safe load, which builds none.
- **Detecting a replaced serializer reads two private attributes.** VCR.py does not expose which serializer and persister a cassette uses, so the plugin reads the cassette's `_serializer` and `_persister`. If VCR.py renames either, the warning stops and the test still runs. The warning's tests then fail, and the `Latest versions` workflow runs them every day.
- **The committed cassettes were converted, not re-recorded.** The eight cassettes from #3 were loaded with VCR.py's serializer and saved through the plugin's, and they replay against their unchanged baselines. A cassette in VCR.py's own layout is now refused, which the adoption guidance above already assumed.
- **`zstd` no longer needs a refusal.** A body VCR.py cannot decode reaches the serializer as bytes, is stored in base64 and is replayed as it arrived. It still replays only where the client can decode `zstd`.
- **`pytest-recording` 0.15.0 cannot load a cassette that has VCR.py metadata.** Its persister expects two values from a load, and VCR.py returns three when metadata is present. Its persister also treats a cassette it cannot read as missing. The plugin's persister reads cassettes itself, so neither affects a test that uses the plugin. Neither was reported upstream.

## Review Notes

A fresh agent ran the challenge pass against the first draft, with the product specification and the research notes, and checked its findings against the source of VCR.py, pytest-recording, cassetter, fastembed, the MCP SDK and both provider SDKs. The choice of stack held. Four of the six guarantees were not enforceable as first written, and the draft left out evidence against its own case. What changed:

- **Guarantee 2 moved to save time.** The draft put redaction and the refusal in VCR.py's record hooks, which also run during replay and can only alter or drop one interaction. They are now in the serializer, and "known credential" is defined.
- **Guarantee 4 was rewritten.** Matching on "model, messages and tool definitions" would have ignored a system prompt, an embeddings input and the sampling settings. The matcher now compares the whole body minus a documented list, and wire readers no longer take part in matching.
- **The matcher's contradictions were resolved.** The draft promised strict matching, tolerance of volatile content and improving readers at once. There is now one normalising hook, the matching rules are frozen with the format, and the product says plainly that a prompt edit needs a re-record.
- **Guarantee 1 gained its conditions.** pytest-recording's network blocking is off by default, so the plugin turns it on, and a miss the application swallowed now fails the test at teardown.
- **A stale-recording check was added.** The draft named the pain and gave it no component.
- **The Pydantic AI migration was added.** The draft said the stack matched industry practice on the strength of LangChain alone, and did not record that Pydantic AI had left it. The cassetter alternative now states what cassetter does better, and the claims that existing `vcr` users adopt the plugin unchanged, and that `aiohttp` and `requests` are covered with no work, were cut back.
- **Fault injection and MCP were narrowed.** A timeout needs a playback shim the draft had ruled out, a tool result produced in process cannot be injected from a cassette, and MCP recording is limited by VCR.py buffering whole responses.
- **The diff got a baseline.** The draft did not say where the old cassette comes from. It is git, and the diff is a command, not a pytest hook.
- **The semantic extra got offline loading,** a pinned model and a separate download command, because a cold cache under network blocking would have failed with an unrelated error.
- **Guarantee 3 states its tie rule,** and guarantee 6 now says "replays", matching the definition of `v1.0.0`.

The pass also asked whether any component forces two runtimes to coexist, whether any operation needs two systems written to be durable, and whether the stack adds infrastructure the peers manage without. All three held: VCR.py patches the sync and async transports with one stub, a recording is one file write, and the only addition is a CI cache for an optional model.

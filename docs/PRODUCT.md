# pytest-llm-recording — Product Specification

`pytest-llm-recording` is a pytest plugin that lets a team building an LLM application record its model and tool calls once and replay them offline in CI, with assertions and a re-record diff that describe behaviour instead of bytes.

It is published as `pytest-llm-recording` and imported as `pytest_llm_recording`. The name says what it extends: `pytest-recording`, for LLM traffic.

## Problem

Two pains come from the owner's brief:

- LLM applications are non-deterministic and cost money to call, so most teams either skip tests or run live evals that are slow, costly and flaky.
- Generic HTTP recorders replay bytes. They do not understand messages, tool calls or streaming, and a recording breaks on any prompt edit.

Five more are drawn from the research into peer projects. Each names its source, and the list is for the owner to confirm at Gate 1:

- **Two different prompts share one recording.** Every model call is a POST to the same URL, and VCR.py's default matcher looks only at the method and the URL. Pydantic AI's test configuration notes that a request whose payload has drifted still replays against its old recording. ([VCR.py configuration](https://github.com/kevin1024/vcrpy/blob/HEAD/docs/configuration.rst), [Pydantic AI conftest](https://github.com/pydantic/pydantic-ai/blob/HEAD/tests/conftest.py))
- **API keys end up in committed files.** LangChain warns its integrators that the recorder writes authentication headers unless they configure it, and its OpenAI integration carries more than a hundred lines of extra redaction for secrets in request and response bodies. ([LangChain standard tests](https://github.com/langchain-ai/langchain/blob/HEAD/libs/standard-tests/langchain_tests/integration_tests/chat_models.py), [OpenAI integration conftest](https://github.com/langchain-ai/langchain/blob/HEAD/libs/partners/openai/tests/conftest.py))
- **A timestamp in a prompt makes every replay miss.** aimock documents that dynamic content such as timestamps and session ids changes between runs and breaks matching until it is normalised away. ([aimock record and replay](https://github.com/CopilotKit/aimock/blob/HEAD/docs/record-replay/index.html))
- **A stale recording keeps a test green.** cassetter documents that a test which stops sending a recorded request still passes on replay. ([cassetter README](https://github.com/Kludex/cassetter/blob/HEAD/README.md))
- **A re-recorded cassette is unreadable in review.** cassetter lists VCR.py's JSON bodies, stored as escaped strings inside YAML, among its reasons for existing. A reviewer sees that bytes changed, not what the application now does differently. ([cassetter README](https://github.com/Kludex/cassetter/blob/HEAD/README.md))

The product does not make a recording survive a prompt edit. An edited prompt is a changed request, so it needs a new recording; what the product does is make that re-record quick to review.

## Target Users

Each kind of user needs something different from the same recordings.

- **An AI engineer building an agent or a RAG application** needs to regression-test the tool-use path the way unit tests cover ordinary code: offline, free, and the same on every run. When a request has no recording, they need to see the nearest one and what differs.
- **A reviewer on a pull request** needs to read what a prompt or model change did to the application's behaviour in under a minute, from the pull request itself.
- **A team evaluating a model upgrade** needs to re-record the suite against the new model and see exactly where behaviour moved.
- **An engineer testing failure handling** needs to edit a recording to produce a rate limit, a timeout or a malformed model response, and watch the application cope.

## Product Model and Scope

The product is one free, MIT-licensed Python package. There are no editions and no hosted service. It also serves as a portfolio piece for the owner, which shapes its example suite and its design documents but adds no feature.

`v1.0.0` means these four things are true:

- A team installs the package, records their application's model and tool interactions once, and runs that suite in CI with the network blocked and no API spend, getting the same result on every run.
- When a prompt, model or code change alters behaviour, a re-record tells a reviewer what changed in the tool calls and in the meaning of the outputs.
- The cassette format, the matching rules and the public API are stable under semantic versioning: a cassette recorded on 1.0 replays on any 1.x, for the same application and SDK versions.
- It is proven on at least one real application beyond its own examples.

What `v1.0.0` includes, drawn from what the peers treat as core plus the ground they leave open:

- Recording and replay inside pytest, with the record modes the domain already uses.
- Matching on the whole request body, with a documented list of ignored fields for the two wire formats that matter first, OpenAI-compatible and the Anthropic Messages API, and one hook where a team normalises volatile content of its own, such as a timestamp in a prompt.
- Redaction that is on by default, and a scan that finds a secret in a cassette before it is committed.
- A failing test when a recorded interaction is never played, so a stale recording cannot keep a test green.
- Cassettes a reviewer can read.
- Behavioural assertions: the sequence and arguments of tool calls, schema validity, and semantic similarity of text.
- A behavioural diff after a re-record, as plain text and as Markdown for a pull request.
- An example suite of two applications passing on the same harness: an agent built on LangGraph, and a RAG application on a bare SDK.

What the two kinds of check are for:

- **In replay,** the model's side of every exchange is fixed, so what a test exercises is the application: the requests it sends, in what order, and what it does with each response. A changed request is a miss, and a miss fails the test.
- **At a re-record,** the model's side can change. The behavioural assertions and the diff are what catch that, so they gate the re-record and document the behaviour the team reviewed.

Two further features are in `v1.0.0` as the owner's starting position, which the roadmap may move:

- Fault injection: a cassette a person edits simulates a rate limit, a timeout, a malformed tool call from the model, or a malformed result from a tool server reached over HTTP. A fault cassette is kept apart and never re-recorded.
- Recording MCP tool calls, limited to request-and-response calls over Streamable HTTP.

What comes later:

- More wire formats, such as Gemini and Bedrock.
- MCP servers that speak over stdio or push messages on a long-lived stream, and gRPC or WebSocket traffic.
- Checking recordings against the live API on a schedule.
- A port to a second language.

## Guarantees

The product never breaks these six. Each can be shown by a test, and each holds under the plugin's default settings.

1. **Replay never reaches the network.** In replay-only mode, which is the default, the plugin blocks outgoing connections for every test, whether or not it is marked for recording. A request with no matching recording fails the test and names the nearest recording, even when the application caught the error. The block covers Python sockets, which is what the supported HTTP clients use. One exception is known: on Windows, asyncio's default event loop connects without the socket method the block replaces, so an async test that is not marked for recording is not blocked there. A marked test is unaffected on every platform, because an unrecorded request is refused before any connection is made. [The replay guard](replay-guard.md#what-the-block-covers) lists what the block does not cover.
2. **No request credential is written.** A cassette contains none of the credential values its requests carried, in headers, query strings or bodies. If a known credential would survive redaction, or a body cannot be decoded to check, nothing is written. A known credential is a value of a credential header the plugin strips, or of an environment variable the team names.
3. **Replay is deterministic.** The same tests and the same cassettes replay the same responses on every run and every machine. Requests that are equal under the matcher are answered in recorded order.
4. **A recording answers only the request it was recorded for.** Two requests whose bodies differ in any field outside the documented ignore list never share a recording. A request in a format the plugin does not know is matched on its whole body.
5. **Assertions and the diff call no model API.** Every assertion, including the semantic ones, and the whole diff run with the network blocked and cost nothing. The semantic model is loaded from a local cache and never downloaded during a test.
6. **A cassette is stable data.** Loading one never executes code, and a cassette written by 1.0 replays in every 1.x.

Two limits are stated here so that the guarantees are not read as wider than they are. A secret that appears only in a response is caught by the pattern scan, which is a best effort and not a guarantee. A semantic similarity score can differ in its last digits between CPU architectures, so a score that close to its threshold is reported as marginal.

## Architecture and Data Model

The package is a pytest plugin layered on two existing libraries. It writes no HTTP interception of its own.

```mermaid
flowchart TB
    Test["A pytest test marked for recording"] --> App["The application under test"]
    App --> SDK["OpenAI or Anthropic SDK, directly or through LangChain"]
    SDK --> HTTP["httpx or httpx2 transport"]
    HTTP --> VCR["VCR.py, driven by pytest-recording"]
    VCR -- "record modes only" --> Provider["Provider API"]
    VCR <--> Cassette[("Cassette file in git")]

    subgraph Plugin["pytest-llm-recording"]
        Guard["Replay guard"]
        Matcher["Matcher"]
        Serializer["Serializer and redactor"]
        Readers["Wire readers"]
        Assertions["Assertions"]
        Diff["Diff command"]
    end

    Guard -. "blocks the network, checks every request was matched and every recording played" .-> VCR
    VCR -. "asks" .-> Matcher
    VCR -. "reads and writes through" .-> Serializer
    Assertions --> Readers
    Diff --> Readers
    Readers --> Cassette
```

What each part owns:

- **pytest-recording** owns the test-facing surface: the `vcr` mark, the `--record-mode` flag, where cassettes live, and the network-blocking mechanism.
- **VCR.py** owns interception and the cassette's life cycle. It patches the `httpx` and `httpx2` transports the SDKs use, so the provider is reached only in a record mode.
- **The replay guard** turns network blocking on for every test in replay-only mode, with loopback allowed where a team asks for it. At the end of a test it fails the test if any request went unmatched or any recorded interaction went unplayed. It enforces guarantee 1.
- **The matcher** is registered with VCR.py. It compares two requests by method, URL and parsed JSON body, leaving out a documented list of fields that change on every run, after the team's own normalising hook has run. It enforces guarantee 4.
- **The serializer** is registered with VCR.py and owns the file format: YAML with bodies stored as structured data, written and loaded with safe functions, carrying a format version. Redaction happens here, at the one point every write passes through, and a write that would still contain a known credential raises before the file is opened. It enforces guarantees 2 and 6.
- **Wire readers** turn a recorded request and response into an exchange. There is one per wire format, and they read JSON without importing any provider SDK. A streamed response is read as its sequence of events. Only the assertions and the diff use them, so improving a reader never changes which recording a request matches.
- **Assertions** read the exchanges a test played and check tool calls, schemas and semantic similarity. The semantic scorer is an optional extra that runs a small local model, which keeps guarantee 5.
- **The diff command** compares the cassettes in the working tree with the same files at a git ref, exchange by exchange. It runs after a re-record, outside pytest, and writes plain text and Markdown.

The main entities:

- **Cassette:** by default one file per test, holding a format version and an ordered list of interactions.
- **Interaction:** one request and its response, as recorded, after redaction.
- **Exchange:** a derived view of an interaction, never stored. It holds the wire format, the model, the messages, the tool definitions, the tool calls the model made, and the output text.
- **Behaviour change:** one entry in a diff. It records a tool call added, removed, reordered or called with different arguments, or a text output whose meaning drifted, with its similarity score.

A cassette holds what the provider sent and nothing the harness generated. The one thing that may differ from the provider's data is an edit a person made on purpose, to inject a fault.

## Non-Goals for `v1.0.0`

A reader could reasonably assume each of these is in scope. None is.

- A hosted eval platform, a dashboard or a leaderboard.
- Benchmarking models. The harness tests an application, not a model.
- Every provider. Two wire formats come first.
- An HTTP recorder of its own. Interception belongs to VCR.py.
- A mock server or proxy that an application is pointed at.
- Recordings that survive a prompt edit. A changed prompt needs a re-record.
- Replaying a stream with its original byte boundaries. A stream replays as the same events.
- Assertions judged by an LLM. They would cost money and break guarantee 5.
- Responses the harness generates. It never invents one; a fault is an edit a person makes.
- Languages other than Python.
- The AI gateway from the brief. It is not part of this project and not a dependency.

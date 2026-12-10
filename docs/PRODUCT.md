# llm-record-and-replay — Product Specification

`llm-record-and-replay` is a pytest plugin that lets a team building an LLM application record its model and tool calls once and replay them offline in CI, with assertions and a re-record diff that describe behaviour instead of bytes.

The name is a working title. The owner has not yet named the project.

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

## Target Users

Each kind of user needs something different from the same recordings.

- **An AI engineer building an agent or a RAG application** needs to regression-test the tool-use path the way unit tests cover ordinary code: offline, free, and the same on every run. When a request has no recording, they need to see the nearest one and what differs.
- **A reviewer on a pull request** needs to read what a prompt or model change did to the application's behaviour in under a minute, from the pull request itself.
- **A team evaluating a model upgrade** needs to re-record the suite against the new model and see exactly where behaviour moved.
- **An engineer testing failure handling** needs to edit a recording to produce a rate limit, a timeout or a malformed tool result, and watch the application cope.

## Product Model and Scope

The product is one free, MIT-licensed Python package. There are no editions and no hosted service. It also serves as a portfolio piece for the owner, which shapes its example suite and its design documents but adds no feature.

`v1.0.0` means these four things are true:

- A team installs the package, records their application's model and tool interactions once, and runs that suite in CI with the network blocked and no API spend, getting the same result on every run.
- When a prompt, model or code change alters behaviour, a re-record tells a reviewer what changed in the tool calls and in the meaning of the outputs.
- The cassette format and the public API are stable under semantic versioning: a cassette recorded on 1.0 replays on any 1.x.
- It is proven on at least one real application beyond its own examples.

What `v1.0.0` includes, drawn from what the peers treat as core plus the ground they leave open:

- Recording and replay inside pytest, with the record modes the domain already uses.
- Matching that understands the two wire formats that matter first: OpenAI-compatible and the Anthropic Messages API.
- Redaction that is on by default, and a scan that finds a secret in a cassette before it is committed.
- Cassettes a reviewer can read.
- Behavioural assertions: the sequence and arguments of tool calls, schema validity, and semantic similarity of text.
- A behavioural diff after a re-record, in the terminal and as Markdown for a pull request.
- An example suite of two applications passing on the same harness: an agent built on LangGraph, and a RAG application on a bare SDK.

Two further features are in `v1.0.0` as the owner's starting position, which the roadmap may move:

- Fault injection: an edited cassette simulates a rate limit, a timeout or a malformed tool result.
- Recording MCP tool calls that travel over HTTP.

What comes later:

- More wire formats, such as Gemini and Bedrock.
- MCP servers that speak over stdio, and gRPC or WebSocket traffic.
- Checking recordings against the live API on a schedule.
- A port to a second language.

## Guarantees

The product never breaks these six. Each can be shown by a test.

1. **Replay never reaches the network.** In replay-only mode, which is the default, no request leaves the process, and a request with no matching recording fails the test and names the nearest recording.
2. **No secret is written.** A cassette recorded with default settings contains none of the credential values its requests carried, in headers, query strings or bodies. If a known credential would survive redaction, nothing is written.
3. **Replay is deterministic.** The same tests and the same cassettes give the same result on every run and every machine.
4. **A recording answers only the request it was recorded for.** Two requests that differ in model, messages or tool definitions never share a recording.
5. **Assertions and the diff call no model API.** Every assertion, including the semantic ones, and the whole diff run with the network blocked and cost nothing.
6. **A cassette is stable data.** Loading one never executes code, and a cassette written by 1.0 loads in every 1.x.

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

    subgraph Plugin["llm-record-and-replay"]
        Matcher["Matcher"]
        Redactor["Redactor"]
        Serializer["Serializer"]
        Readers["Wire readers"]
        Assertions["Assertions"]
        Diff["Behavioural diff"]
    end

    VCR -. "asks" .-> Matcher
    VCR -. "passes each interaction to" .-> Redactor
    VCR -. "reads and writes through" .-> Serializer
    Matcher --> Readers
    Assertions --> Readers
    Diff --> Readers
    Readers --> Cassette
```

What each part owns:

- **pytest-recording** owns the test-facing surface: the `vcr` mark, the `--record-mode` flag, where cassettes live, and network blocking. CI runs with `--record-mode=none` and `--block-network`, which together enforce guarantee 1.
- **VCR.py** owns interception and the cassette's life cycle. It patches the `httpx` and `httpx2` transports the SDKs use, so the provider is reached only in a record mode.
- **Wire readers** turn a raw request and response into an exchange. There is one reader per wire format, and they read JSON without importing any provider SDK. A streamed response is read as its sequence of events.
- **The matcher** is registered with VCR.py as a custom matcher. It compares two requests by their exchange, ignoring fields that change on every run, which enforces guarantee 4.
- **The redactor** runs before anything is recorded, and refuses the write if a known credential value remains. It enforces guarantee 2.
- **The serializer** is registered with VCR.py and owns the file format: YAML with bodies stored as structured data, written and loaded with safe functions, carrying a format version. It enforces guarantee 6.
- **Assertions** read the exchanges a test played and check tool calls, schemas and semantic similarity. The semantic scorer is an optional extra that runs a small local model, which keeps guarantee 5.
- **The behavioural diff** compares two versions of a cassette, exchange by exchange, and reports to the terminal and to a Markdown file.

The main entities:

- **Cassette:** one file per test, holding a format version and an ordered list of interactions.
- **Interaction:** one request and its response, as recorded, after redaction.
- **Exchange:** a derived view of an interaction and never stored. It holds the wire format, the model, the messages, the tool definitions, the tool calls the model made, and the output text.
- **Behaviour change:** one entry in a diff. It records a tool call added, removed, reordered or called with different arguments, or a text output whose meaning drifted, with its similarity score.

Because an exchange is derived on demand, a cassette holds the provider's own data and nothing invented, and an improved wire reader gives better answers from old cassettes.

## Non-Goals for `v1.0.0`

A reader could reasonably assume each of these is in scope. None is.

- A hosted eval platform, a dashboard or a leaderboard.
- Benchmarking models. The harness tests an application, not a model.
- Every provider. Two wire formats come first.
- An HTTP recorder of its own. Interception belongs to VCR.py.
- A mock server or proxy that an application is pointed at.
- Replaying a stream with its original byte boundaries. A stream replays as the same events.
- Assertions judged by an LLM. They would cost money and break guarantee 5.
- Fake models that invent responses. Every replayed response was really recorded.
- Languages other than Python.
- The AI gateway from the brief. It is not part of this project and not a dependency.

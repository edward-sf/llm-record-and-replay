# pytest-llm-recording

Record an LLM application's model and tool calls once, then replay them offline in pytest.

> **Status:** pre-release. This repository holds the product specification, the stack decision, the roadmap and the first parts of `v0.1.0`: the [replay guard](docs/replay-guard.md), which blocks the network and fails a test whose request had no recording, and the [cassette format](docs/cassette-format.md), which stores bodies as readable YAML and loads without executing code. None of the capabilities below is complete yet.

## Why It Exists

LLM applications are non-deterministic and cost money to call, so most teams either skip tests or run live evals that are slow, costly and flaky. Generic HTTP recorders help, but they replay bytes: every model call is a POST to the same URL, so two different prompts can share one recording, an API key can end up in a committed file, and a re-recorded cassette shows a reviewer that bytes changed, not what the application now does differently.

`pytest-llm-recording` is for the engineer building an agent or a RAG application, the reviewer reading a pull request that changes a prompt, and the team weighing a model upgrade. It tests the application, not the model.

## Architecture

```mermaid
flowchart TB
    Test["A pytest test marked for recording"] --> App["The application under test"]
    App --> SDK["OpenAI or Anthropic SDK, directly or through LangChain"]
    SDK --> VCR["VCR.py, driven by pytest-recording"]
    VCR -- "record modes only" --> Provider["Provider API"]
    VCR <--> Cassette[("Cassette file in git")]
    Plugin["pytest-llm-recording: replay guard, matcher, redacting serializer"] -.-> VCR
    Cassette --> Readers["Wire readers"]
    Readers --> Assertions["Behavioural assertions"]
    Readers --> Diff["Diff command"]
```

The package is a pytest plugin layered on VCR.py, which does the recording, and it writes no HTTP interception of its own. It adds the parts that understand LLM traffic: a matcher, a serializer that redacts, a guard that keeps replay offline, and readers that turn a recording into tool calls and text for the assertions and the diff. The data model is in [docs/PRODUCT.md](docs/PRODUCT.md).

## Core Capabilities (`v1.0.0` Scope)

None of these is complete yet. This is what `v1.0.0` will do:

- **Record and replay in pytest:** a test will record its model calls once, with your own key, and replay them in CI with the network blocked and no API spend.
- **Matching that tells prompts apart:** a request will match a recording only when its whole body matches, apart from a documented list of fields that change on every run.
- **Redaction by default:** credentials will be removed before a cassette is written, and the write refused if one would survive.
- **Behavioural assertions:** tests will assert on the sequence and arguments of tool calls, on schema validity, and on the meaning of text, using a small local model.
- **A behavioural diff:** after a re-record, a command will report which tool calls changed and which outputs drifted in meaning, as plain text and as Markdown for a pull request.
- **Fault injection:** an edited cassette will simulate a rate limit or a malformed model response.
- **MCP tool calls:** request-and-response tool calls to an MCP server over HTTP will be recorded and replayed.

The six guarantees the product will never break are in [docs/PRODUCT.md](docs/PRODUCT.md#guarantees).

## Tech Stack

Python 3.11+, as a pytest plugin on top of `pytest-recording` and VCR.py. Cassettes are read and written with PyYAML, which VCR.py already installs. Schema checks will use `jsonschema`, and the optional semantic checks `fastembed`. The project is built with `uv` and hatchling and checked with `ruff`, `mypy` and `pytest`. The reasons, and the alternatives that were weighed, are in [ADR-0001](docs/adr/0001-pytest-plugin-on-vcrpy.md).

## Documentation

These documents describe the project as it stands:

- [Product specification](docs/PRODUCT.md)
- [Roadmap to `v1.0.0`](docs/ROADMAP.md)
- [Stack decision](docs/adr/0001-pytest-plugin-on-vcrpy.md)
- [The replay guard](docs/replay-guard.md): the network block, the loopback setting and the report for a request with no recording
- [The cassette format](docs/cassette-format.md): the layout, its version, what is replayed byte for byte, and what a load refuses
- [Agent guide](AGENTS.md)
- [Contributing](CONTRIBUTING.md) and [security policy](SECURITY.md)

## License

MIT. See [LICENSE](LICENSE).

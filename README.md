# pytest-llm-recording

Record an LLM application's model and tool calls once, then replay them offline in pytest.

> **Status:** `0.1.0` is the first release, and an early one. It holds the [replay guard](https://github.com/edward-sf/pytest-llm-recording/blob/main/docs/replay-guard.md), which blocks the network and fails a test whose request had no recording, and the [cassette format](https://github.com/edward-sf/pytest-llm-recording/blob/main/docs/cassette-format.md), which stores bodies as readable YAML and loads without executing code. Both are proven against the OpenAI and Anthropic Python SDKs. It does not yet redact credentials or match on the request body by default: read "What `0.1.0` leaves to you" below before you record.

## Why It Exists

LLM applications are non-deterministic and cost money to call, so most teams either skip tests or run live evals that are slow, costly and flaky. Generic HTTP recorders help, but they replay bytes: every model call is a POST to the same URL, so two different prompts can share one recording, an API key can end up in a committed file, and a re-recorded cassette shows a reviewer that bytes changed, not what the application now does differently.

`pytest-llm-recording` is for the engineer building an agent or a RAG application, the reviewer reading a pull request that changes a prompt, and the team weighing a model upgrade. It tests the application, not the model.

## Install

```bash
pip install pytest-llm-recording
```

It needs Python 3.11 or later, and installs `pytest-recording` and VCR.py, which do the recording. The plugin is active as soon as it is installed: pytest loads it through its entry point, and from then on the network is blocked for every test.

## Use

Mark a test with `vcr`, the mark `pytest-recording` provides:

```python
import pytest
from openai import OpenAI

PROMPT = "Count from one to five in words, separated by commas."


@pytest.mark.vcr
def test_counts_to_five():
    completion = OpenAI().chat.completions.create(
        model="gpt-5.4-mini",
        max_completion_tokens=64,
        messages=[{"role": "user", "content": PROMPT}],
    )
    assert "three" in completion.choices[0].message.content
```

Record it once, on your own machine and with your own key. This calls the provider and costs money:

```bash
pytest --record-mode=once
```

After that, plain `pytest` replays the cassette, in CI as well. The network stays blocked, and a request with no recording fails the test, in a report that names the cassette and what differs. The SDK still asks for a key when it builds its client, so give replay any placeholder, such as `OPENAI_API_KEY=replay`.

### What `0.1.0` leaves to you

Two protections the product is built around are not written yet. Until they are, set them up through VCR.py's own configuration:

```python
import pytest


@pytest.fixture(scope="module")
def vcr_config():
    return {
        # 0.1.0 does not redact. Without this, your API key is written to the cassette.
        "filter_headers": ["authorization", "x-api-key", "cookie"],
        # VCR.py ignores the body by default, and every prompt goes to the same URL.
        "match_on": ["method", "scheme", "host", "port", "path", "query", "body"],
    }
```

- **Credentials are not redacted.** The list above covers the request headers the OpenAI and Anthropic APIs carry a key in, and nothing else. Response headers can hold an organisation name and cookies. Read every cassette before you commit it. This repository's own tests go further and keep only a short list of named headers, as [`tests/test_sdk_replay.py`](https://github.com/edward-sf/pytest-llm-recording/blob/main/tests/test_sdk_replay.py) shows.
- **The request body is not matched by default.** With `body` in `match_on` the comparison is byte for byte, so a field that changes on every run breaks the match. The matcher that compares parsed JSON and ignores such fields is planned for `v0.2.0`.

## Architecture

The package is a pytest plugin layered on VCR.py, which does the recording, and it writes no HTTP interception of its own. It adds the parts that understand LLM traffic. Two exist in `0.1.0`: a guard that keeps replay offline, and a serializer that owns the cassette format. The rest are planned: a matcher, redaction inside the serializer, and readers that turn a recording into tool calls and text for the assertions and the diff. The diagram and the data model are in [docs/PRODUCT.md](https://github.com/edward-sf/pytest-llm-recording/blob/main/docs/PRODUCT.md#architecture-and-data-model).

## Core Capabilities (`v1.0.0` Scope)

None of these is complete in `0.1.0`. This is what `v1.0.0` will do:

- **Record and replay in pytest:** a test will record its model calls once, with your own key, and replay them in CI with the network blocked and no API spend.
- **Matching that tells prompts apart:** a request will match a recording only when its whole body matches, apart from a documented list of fields that change on every run.
- **Redaction by default:** credentials will be removed before a cassette is written, and the write refused if one would survive.
- **Behavioural assertions:** tests will assert on the sequence and arguments of tool calls, on schema validity, and on the meaning of text, using a small local model.
- **A behavioural diff:** after a re-record, a command will report which tool calls changed and which outputs drifted in meaning, as plain text and as Markdown for a pull request.
- **Fault injection:** an edited cassette will simulate a rate limit or a malformed model response.
- **MCP tool calls:** request-and-response tool calls to an MCP server over HTTP will be recorded and replayed.

The six guarantees the product will never break are in [docs/PRODUCT.md](https://github.com/edward-sf/pytest-llm-recording/blob/main/docs/PRODUCT.md#guarantees).

## Tech Stack

Python 3.11+, as a pytest plugin on top of `pytest-recording` and VCR.py. Cassettes are read and written with PyYAML, which VCR.py already installs. Schema checks will use `jsonschema`, and the optional semantic checks `fastembed`. The project is built with `uv` and hatchling and checked with `ruff`, `mypy` and `pytest`. The reasons, and the alternatives that were weighed, are in [ADR-0001](https://github.com/edward-sf/pytest-llm-recording/blob/main/docs/adr/0001-pytest-plugin-on-vcrpy.md).

## Documentation

These documents describe the project as it stands:

- [Product specification](https://github.com/edward-sf/pytest-llm-recording/blob/main/docs/PRODUCT.md)
- [Roadmap to `v1.0.0`](https://github.com/edward-sf/pytest-llm-recording/blob/main/docs/ROADMAP.md)
- [Stack decision](https://github.com/edward-sf/pytest-llm-recording/blob/main/docs/adr/0001-pytest-plugin-on-vcrpy.md)
- [The replay guard](https://github.com/edward-sf/pytest-llm-recording/blob/main/docs/replay-guard.md): the network block, the loopback setting and the report for a request with no recording
- [The cassette format](https://github.com/edward-sf/pytest-llm-recording/blob/main/docs/cassette-format.md): the layout, its version, what is replayed byte for byte, and what a load refuses
- [Changelog](https://github.com/edward-sf/pytest-llm-recording/blob/main/CHANGELOG.md)
- [Agent guide](https://github.com/edward-sf/pytest-llm-recording/blob/main/AGENTS.md)
- [Contributing](https://github.com/edward-sf/pytest-llm-recording/blob/main/CONTRIBUTING.md) and [security policy](https://github.com/edward-sf/pytest-llm-recording/blob/main/SECURITY.md)

## License

MIT. See [LICENSE](https://github.com/edward-sf/pytest-llm-recording/blob/main/LICENSE).

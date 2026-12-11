# Changelog

Every release of `pytest-llm-recording` has an entry here, and the release workflow publishes that entry as the GitHub release notes. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the versions follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html). Before `1.0.0`, a minor version may change the cassette format, the matching rules or the public API, and the entry says so when it does.

## Unreleased

## 0.1.0 - 2026-12-11

The first release, and an early one. It holds two parts of the plugin: the replay guard and the cassette format. Recording and replay themselves are done by [VCR.py](https://github.com/kevin1024/vcrpy) through [pytest-recording](https://github.com/kiwicom/pytest-recording), which this package installs and builds on.

### Added

- **The replay guard.** Installing the package blocks the network for every test. Only a test marked `vcr` that runs in a record mode reaches a provider. A test marked `vcr` whose request has no recording fails, even when the application catches the error, and the failure names the cassette file, the nearest recording and what differs. `--allow-loopback` lets a suite reach a service on the same machine. The [replay guard page](https://github.com/edward-sf/pytest-llm-recording/blob/main/docs/replay-guard.md) lists what the block covers and what it does not.
- **The cassette format, version 1.** Cassettes are written as YAML with JSON bodies stored as structured data and a streamed response stored as one block of text for each event, so a recording can be read in a pull request. They are loaded with a safe loader, so a cassette cannot execute code, and each carries a format version. The [cassette format page](https://github.com/edward-sf/pytest-llm-recording/blob/main/docs/cassette-format.md) describes the layout and what a load refuses.
- **Proof against the provider SDKs.** The repository's own tests replay recorded calls made through the OpenAI and Anthropic Python SDKs, streamed and not streamed, through the synchronous and the asynchronous client, with the network blocked. CI runs them three times and compares the results, and a daily job replays them against the newest release of each SDK and of VCR.py.

### Not in this release

- **Credentials are not redacted.** A cassette holds whatever VCR.py recorded, and an API key travels in a request header. Until redaction ships, remove credentials with VCR.py's own `filter_headers` or `before_record_request`, and read every cassette before committing it.
- **The request body is not matched by default.** VCR.py's default matching ignores the body, so two different prompts sent to the same URL can share one recording unless `match_on` includes `body`.
- **Behavioural assertions, the diff command, fault injection and MCP recording** are planned for later versions, as the [roadmap](https://github.com/edward-sf/pytest-llm-recording/blob/main/docs/ROADMAP.md) sets out.

### Known limits

- On Windows, asyncio's default event loop is not covered by the network block, so an async test with no cassette is not blocked there. A test marked `vcr` is unaffected.
- A cassette written by VCR.py without this plugin has no format version and is refused. Record it again with `--record-mode=rewrite`.
- Only recordings made through `httpx` and `httpx2`, the clients the OpenAI and Anthropic SDKs use, are proven.

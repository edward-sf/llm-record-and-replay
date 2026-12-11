# Security Policy

`pytest-llm-recording` records real traffic between an application and a model provider, made with real API keys, into files that are committed to git, and it loads those files on every test run. A flaw that lets a credential reach a cassette, lets a replay-only run reach the network, or lets a cassette execute code is a security issue.

## Supported Versions

During pre-`v1.0.0` development, security fixes for `pytest-llm-recording` reach `main` through pull requests like any change and ship in the next minor or patch release. Once `v1.0.0` is released, security patches will be supported for the latest `v1.x` release line.

## Reporting a Vulnerability

**Please do not report security vulnerabilities via public GitHub Issues.**

Instead, please report them privately using **GitHub Private Vulnerability Reporting** (under the repository's **Security** tab -> **Report a vulnerability**) or by contacting the maintainer directly.

Please include:
- A clear description of the vulnerability and affected component(s).
- Steps to reproduce or a minimal proof-of-concept.
- Potential security impact (e.g., data exposure, privilege escalation, secret disclosure).

You can expect an initial acknowledgment within **48 hours** and a remediation timeline once reproduced.

## Core Security Invariants in Scope

No feature code exists yet. These are the invariants the code is held to as it lands, and a way to break any of them is a vulnerability in scope.

- **Credentials stay out of cassettes:** no credential a request carried is written to a cassette, whether it travelled in a header, a query string or a body. The serializer redacts every write and refuses the write if a known credential would survive.
- **Replay stays offline:** in replay-only mode no test opens an outgoing connection through a Python socket. The replay guard blocks it and fails the test. One exception is known and documented: on Windows, asyncio's default event loop connects without the socket method the block replaces, so an async test that has no cassette is not blocked there. It is reported to `pytest-recording` as [issue 240](https://github.com/kiwicom/pytest-recording/issues/240), and [the replay guard](docs/replay-guard.md#what-the-block-covers) lists the block's other limits. A report of a documented limit is not a new vulnerability.
- **A cassette is data:** loading a cassette never executes code, whoever wrote the file. The serializer uses a safe loader and rejects object tags.
- **Diagnostics leak nothing:** error messages and the secret scan print where a secret is, never its value.
- **Secrets:** no credential is committed to the repository. API keys are read from the environment, and only when recording.
- **Synthetic test data:** cassettes, fixtures and examples in this repository never contain a real person's data.

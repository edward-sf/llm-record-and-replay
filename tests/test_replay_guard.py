"""The replay guard: guarantee 1, "replay never reaches the network".

Each test runs an inner pytest session with pytester, so the plugin is exercised with
its default settings and not with this repository's. The "provider" is an HTTP server
on loopback: no test here opens a connection to any other address, and the only
recording made is of that server, into pytester's temporary directory.
"""

import socket
import sys
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread

import pytest
from pytest_recording.network import is_host_in_allowed_hosts

from pytest_llm_recording.plugin import LOOPBACK_HOSTS

# The block around each test here also wraps its inner session, so it must let the
# inner session's recording run reach the loopback provider.
pytestmark = pytest.mark.block_network(allowed_hosts=[r"127\.0\.0\.1$"])

# Taken at import, before any test has blocked the network.
REAL_CONNECT = socket.socket.connect

# A known gap, measured on a Windows runner: pytest-recording's block replaces
# socket.socket.connect, and asyncio's default event loop on Windows connects through
# ConnectEx instead, so an async test that VCR.py does not patch is not blocked there.
# The mark is strict, so the Windows job fails on the day the block starts to hold.
EVERY_CLIENT = pytest.mark.parametrize(
    "suite",
    [
        "sync",
        pytest.param(
            "async",
            marks=pytest.mark.xfail(
                sys.platform == "win32",
                strict=True,
                reason="pytest-recording's block does not cover asyncio on Windows",
            ),
        ),
    ],
    indirect=True,
)

# The application under test. Its prompts and keys are invented, and the keys are
# planted to show that a miss report never prints one. PORT and CLIENT are filled in
# for each inner suite.
APP = """
import asyncio

import httpx2
import pytest

URL = "http://127.0.0.1:PORT/v1/messages"
recorded = pytest.mark.default_cassette("exchange")


def request(prompt, key="planted-key-recorded"):
    credential = {"params": {"key": key}, "headers": {"x-api-key": key}}
    return {**credential, "json": {"prompt": prompt}}


def send_sync(*args):
    with httpx2.Client(trust_env=False) as client:
        return client.post(URL, **request(*args))


def send_async(*args):
    async def main():
        async with httpx2.AsyncClient(trust_env=False) as client:
            return await client.post(URL, **request(*args))

    return asyncio.run(main())


send = send_CLIENT


def send_and_catch(*args):
    try:
        send(*args)
    except Exception:
        pass  # An application that falls back when its model call fails.


@pytest.fixture(scope="module")
def vcr_config():
    # VCR.py matches on neither headers nor body by default. The headers are here so
    # that a differing credential header is something a miss report has to describe.
    matchers = ["method", "scheme", "host", "port", "path", "query", "headers", "body"]
    return {"match_on": matchers}


def test_unmarked():
    send("Count to five.")


@recorded
@pytest.mark.vcr
def test_exchange():
    assert send("Count to five.").json() == {"reply": "one, two, three, four, five"}


@recorded
@pytest.mark.vcr
def test_changed_prompt():
    send("Count to nine.")


@recorded
@pytest.mark.vcr
def test_caught_miss():
    send_and_catch("Count to nine.", "planted-key-replayed")


@recorded
@pytest.mark.vcr
def test_caught_repeat():
    send("Count to five.")
    send_and_catch("Count to five.")


@pytest.mark.vcr
def test_caught_miss_without_cassette():
    send_and_catch("Count to five.")


@pytest.fixture
def farewell():
    yield
    send_and_catch("Goodbye.")


@recorded
@pytest.mark.vcr
def test_caught_miss_in_teardown(farewell):
    send("Count to five.")
"""


class Provider(HTTPServer):
    hits = 0


class Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        assert isinstance(self.server, Provider)
        self.server.hits += 1
        self.rfile.read(int(self.headers["content-length"]))
        body = b'{"reply": "one, two, three, four, five"}'
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        pass


@pytest.fixture
def provider() -> Iterator[Provider]:
    with Provider(("127.0.0.1", 0), Handler) as server:
        # shutdown() waits for one poll, so a short poll keeps each test fast.
        Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
        yield server
        server.shutdown()


@pytest.fixture(params=["sync", "async"])
def suite(
    request: pytest.FixtureRequest, pytester: pytest.Pytester, provider: Provider
) -> pytest.Pytester:
    """An inner test suite whose application uses the sync or the async client."""
    app = APP.replace("PORT", str(provider.server_port)).replace(
        "CLIENT", request.param
    )
    pytester.makepyfile(test_app=app)
    return pytester


def run(suite: pytest.Pytester, test: str, *args: str) -> pytest.RunResult:
    return suite.runpytest_inprocess(f"test_app.py::{test}", *args)


@pytest.fixture
def recorded(suite: pytest.Pytester, provider: Provider) -> pytest.Pytester:
    """The inner suite after one recording run against the loopback provider."""
    run(suite, "test_exchange", "--record-mode=once").assert_outcomes(passed=1)
    assert provider.hits == 1
    return suite


@EVERY_CLIENT
def test_unmarked_test_cannot_connect(
    suite: pytest.Pytester, provider: Provider
) -> None:
    result = run(suite, "test_unmarked")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(["*Network is disabled for host '127.0.0.1'*"])
    assert provider.hits == 0
    # The block is lifted when a test ends, a failing one included.
    assert socket.socket.connect is REAL_CONNECT


def test_allow_loopback_lets_a_local_service_through(
    suite: pytest.Pytester, provider: Provider
) -> None:
    run(suite, "test_unmarked", "--allow-loopback").assert_outcomes(passed=1)
    assert provider.hits == 1


@pytest.mark.parametrize(
    ("host", "allowed"),
    [
        ("127.0.0.1", True),
        ("127.8.4.2", True),
        ("::1", True),
        ("localhost", True),
        ("192.0.2.1", False),
        ("10.0.0.5", False),
        ("127.0.0.1.example.com", False),
        ("localhost.example.com", False),
        ("::1:2", False),
    ],
)
def test_allow_loopback_allows_only_loopback(host: str, allowed: bool) -> None:
    assert is_host_in_allowed_hosts(host, list(LOOPBACK_HOSTS)) is allowed


@EVERY_CLIENT
def test_record_mode_reaches_the_provider_from_a_marked_test_only(
    recorded: pytest.Pytester, provider: Provider
) -> None:
    assert recorded.path.joinpath("cassettes", "test_app", "exchange.yaml").exists()
    run(recorded, "test_unmarked", "--record-mode=once").assert_outcomes(failed=1)
    assert provider.hits == 1


def test_recorded_request_replays_offline(
    recorded: pytest.Pytester, provider: Provider
) -> None:
    run(recorded, "test_exchange").assert_outcomes(passed=1)
    assert provider.hits == 1


def test_miss_names_the_nearest_recording(
    recorded: pytest.Pytester, provider: Provider
) -> None:
    result = run(recorded, "test_changed_prompt")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(
        [
            "*CannotOverwriteExistingCassetteException*",
            "*unmatched requests*",
            "1 request had no recording in *exchange.yaml, which holds 1.",
            f"POST http://127.0.0.1:{provider.server_port}/v1/messages",
            "  nearest: recording 1 of 1, which differs in body",
            '    -  "prompt": "Count to five."',
            '    +  "prompt": "Count to nine."',
        ]
    )
    assert provider.hits == 1
    assert socket.socket.connect is REAL_CONNECT


def test_miss_the_application_caught_still_fails(
    recorded: pytest.Pytester, provider: Provider
) -> None:
    result = run(recorded, "test_caught_miss")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(
        [
            "1 request had no recording in *exchange.yaml, which holds 1.",
            f"POST http://127.0.0.1:{provider.server_port}/v1/messages",
            "  nearest: recording 1 of 1, which differs in query, headers and body",
            '    -  "prompt": "Count to five."',
            '    +  "prompt": "Count to nine."',
        ]
    )
    # The query string and the credential header differ, and neither value is printed.
    assert "planted-key" not in result.stdout.str()
    assert provider.hits == 1


def test_caught_repeat_of_a_played_request_fails(recorded: pytest.Pytester) -> None:
    result = run(recorded, "test_caught_repeat")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(
        ["  recording 1 of 1 matches it and was already played"]
    )


def test_caught_miss_without_a_cassette_fails(
    suite: pytest.Pytester, provider: Provider
) -> None:
    result = run(suite, "test_caught_miss_without_cassette")
    result.assert_outcomes(failed=1)
    result.stdout.fnmatch_lines(
        ["1 request had no recording in *test_caught_miss_without_cassette.yaml, *"]
    )
    assert provider.hits == 0


def test_caught_miss_during_teardown_fails(recorded: pytest.Pytester) -> None:
    result = run(recorded, "test_caught_miss_in_teardown")
    result.assert_outcomes(passed=1, errors=1)
    result.stdout.fnmatch_lines(["1 request had no recording in *exchange.yaml, *"])

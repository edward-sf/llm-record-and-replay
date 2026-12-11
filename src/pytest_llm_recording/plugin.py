"""The pytest plugin, loaded through the ``pytest11`` entry point.

It holds the replay guard, which keeps guarantee 1: replay never reaches the network.
The guard patches nothing that carries HTTP. It turns on the block pytest-recording
ships, and it reads what VCR.py refused to play from the test's own cassette.

It also gives VCR.py the serializer that owns the cassette format. That module is
imported only for a test that has a cassette, because it imports VCR.py, which takes
a third of a second that a run without cassettes should not pay.
"""

import warnings
from collections.abc import Generator, Iterator
from typing import Any

import pytest

# The hosts --allow-loopback lets through pytest-recording's block. pytest-recording
# applies each as a regex with re.match, so each is anchored at its end, and it splits
# its option on commas, so none may contain one.
LOOPBACK_HOSTS = (r"127\.\d+\.\d+\.\d+$", r"::1$", r"localhost$")

# The matchers whose VCR.py message a miss report prints. For any other matcher, such
# as query or headers, the report prints the name only: the values may be credentials.
_PRINTED_MATCHERS = frozenset(
    {"method", "scheme", "host", "port", "path", "body", "raw_body"}
)

# A miss is a request VCR.py refused, with the nearest recordings VCR.py found for it.
_Miss = tuple[Any, list[tuple[Any, list[str], list[tuple[str, str | None]]]]]
_GUARD = pytest.StashKey[tuple[Any, list[_Miss]]]()


class SerializerReplacedWarning(pytest.PytestWarning):
    """A test's cassette is not read and written by this plugin's serializer."""


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.getgroup("llm-recording").addoption(
        "--allow-loopback",
        action="store_true",
        default=False,
        help="Allow connections to loopback addresses while the network is blocked.",
    )


def pytest_configure(config: pytest.Config) -> None:
    # pytest-recording blocks the network only when asked, so ask for every test. It
    # still lets a test marked `vcr` through in a record mode, and no other test.
    config.option.block_network = True
    if config.option.allow_loopback:
        hosts = filter(None, [config.option.allowed_hosts, *LOOPBACK_HOSTS])
        config.option.allowed_hosts = ",".join(hosts)


# Before an ordinary hook, so that a serializer a team registers in its own hook
# replaces this one and the warning below says so. A team hook that also asks to run
# first runs before this one, and this serializer then replaces theirs.
@pytest.hookimpl(tryfirst=True)
def pytest_recording_configure(vcr: Any) -> None:
    from . import serializer

    vcr.register_serializer("yaml", serializer)
    vcr.register_persister(serializer.CassetteFiles(vcr.persister))


@pytest.fixture(autouse=True)
def _llm_recording_guard(
    request: pytest.FixtureRequest, vcr: Any, monkeypatch: pytest.MonkeyPatch
) -> Iterator[None]:
    """Note every request VCR.py refuses to play, so that the test fails for it."""
    if vcr is None:  # The test is not marked `vcr`, so it has no cassette.
        yield
        return
    from . import serializer

    # A `serializer` or a `persister` in the test's `vcr_config` or mark replaces the
    # plugin's without a word.
    # shortcut: VCR.py exposes neither attribute, so a release that renames one ends
    # this warning and not the test. Read a public name when VCR.py offers one.
    used = getattr(vcr, "_serializer", serializer)
    files = getattr(vcr, "_persister", None)
    if used is not serializer or not isinstance(files, serializer.CassetteFiles | None):
        warnings.warn(
            SerializerReplacedWarning(
                "The configuration of this test replaces the serializer or the "
                "persister of pytest-llm-recording, so its cassette format does not "
                f"apply to {vcr.path}."
            ),
            stacklevel=1,
        )
    misses: list[_Miss] = []
    find = vcr.find_requests_with_most_matches

    # VCR.py keeps no record of a request it refuses, and the application under test
    # may catch the error it raises. What VCR.py does do for every refusal is ask the
    # cassette for the nearest recordings, to build that error: note the question.
    def note(refused: Any) -> Any:
        nearest = find(refused)
        misses.append((refused, nearest))
        return nearest

    monkeypatch.setattr(vcr, "find_requests_with_most_matches", note)
    request.node.stash[_GUARD] = (vcr, misses)
    yield
    # A request refused after the test body, while its fixtures were torn down.
    if report := _take_report(request.node):
        pytest.fail(report, pytrace=False)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item: pytest.Item) -> Generator[None, None, None]:
    passed = False
    try:
        yield
        passed = True
    finally:
        report = _take_report(item)
        # A test that failed keeps its own error, and the report is shown beside it.
        if report and not passed:
            item.add_report_section("call", "unmatched requests", report)
    if report:
        # The test passed because the application caught the error the miss raised.
        pytest.fail(report, pytrace=False)


def _take_report(item: pytest.Item) -> str | None:
    """Describe the misses noted so far, and forget them so each is reported once."""
    if _GUARD not in item.stash:
        return None
    cassette, misses = item.stash[_GUARD]
    if not misses:
        return None
    recordings = cassette.requests
    total = len(recordings)
    plural = "" if len(misses) == 1 else "s"
    lines = [
        f"{len(misses)} request{plural} had no recording in {cassette.path}, "
        f"which holds {total}."
    ]
    for refused, nearest in misses:
        lines.append(_describe(refused))
        if not nearest:
            lines.append("  no recording is similar to it")
            continue
        recording, _, differing = nearest[0]
        number = next(n for n, r in enumerate(recordings, 1) if r is recording)
        if not differing:
            lines.append(
                f"  recording {number} of {total} matches it and was already played"
            )
            continue
        names = [name for name, _ in differing]
        differs_in = " and ".join(filter(None, [", ".join(names[:-1]), names[-1]]))
        lines.append(
            f"  nearest: recording {number} of {total}, which differs in {differs_in}"
        )
        for name, detail in differing:
            if name in _PRINTED_MATCHERS and detail:
                lines += [f"    {line}" for line in detail.splitlines()]
    lines.append(
        "Record the request with --record-mode=new_episodes, "
        "or record the test again with --record-mode=rewrite."
    )
    misses.clear()
    return "\n".join(lines)


def _describe(request: Any) -> str:
    """The method and URL of a VCR.py request, without its user info or query string."""
    url = request.parsed_uri
    host = url.hostname if url.port is None else f"{url.hostname}:{url.port}"
    return f"{request.method} {url.scheme}://{host}{url.path}"

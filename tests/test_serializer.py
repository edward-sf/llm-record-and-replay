"""The cassette format: the first half of guarantee 6, "a cassette is stable data".

The first tests hand the serializer what VCR.py would, with no file and no request.
The rest run an inner pytest session with pytester, as the replay guard's tests do,
against an HTTP server on loopback. Every prompt, reply and key here is invented.
"""

import gzip
import io
import json
from collections.abc import Callable, Iterator
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from typing import Any

import pytest
import yaml

from pytest_llm_recording import serializer
from pytest_llm_recording.serializer import CassetteError, CassetteFiles

# The block around each test here also wraps its inner session, so it must let the
# inner session's recording run reach the loopback provider.
pytestmark = pytest.mark.block_network(allowed_hosts=[r"127\.0\.0\.1$"])

PROMPT = '{"prompt":"Compte jusqu\'à cinq."}'
STREAM = (
    'event: start\ndata: {"text":"un"}\n\n'
    'event: delta\ndata: {"text":"it\'s 😀"}\n\n'
    "data: [DONE]\n\n"
)
INDENTED = '{\n  "reply": "un, deux — 😀",\n  "choices": [],\n  "score": 1.5\n}\n'
# Strings that YAML would read as something else if they were written carelessly.
AWKWARD = [
    "a\x85b",
    "a\x85b\n",
    "a\u2028b",
    "a\u2029b\n",
    "\ufeff",
    "a\r\nb\r\n",
    " lead",
    "trail \nnext",
    "x\n\n\n",
    "\n",
    "- a\n- b",
    "<<",
    "2026-12-10",
    "null",
    "~",
    "1:30",
    "yes",
    "\t",
    "a: b #c",
    "!!python/name:os.system",
]


def recording(
    body: Any, content_type: str = "application/json", asked: Any = PROMPT
) -> dict[str, Any]:
    """One interaction, as VCR.py hands it to a serializer."""
    request = {
        "method": "POST",
        "uri": "https://api.example.test/v1/messages",
        "body": asked,
        "headers": {"content-type": ["application/json"], "accept": ["*/*"]},
    }
    response = {
        "status": {"code": 200, "message": "OK"},
        "headers": {"content-type": [content_type]},
        "body": {"string": body},
    }
    return {"version": 1, "interactions": [{"request": request, "response": response}]}


def stored(cassette: dict[str, Any]) -> Any:
    """The response body of a recording as the cassette file holds it."""
    document = yaml.safe_load(serializer.serialize(cassette))
    return document["interactions"][0]["response"]["body"]


def test_a_cassette_has_this_layout() -> None:
    text = serializer.serialize(recording(INDENTED))
    assert text == serializer.serialize(recording(INDENTED))
    assert text == (
        "format_version: 1\n"
        "interactions:\n"
        "- request:\n"
        "    method: POST\n"
        "    uri: https://api.example.test/v1/messages\n"
        "    headers:\n"
        "      accept:\n"
        "      - '*/*'\n"
        "      content-type:\n"
        "      - application/json\n"
        "    body:\n"
        "      json:\n"
        "        prompt: Compte jusqu'à cinq.\n"
        "  response:\n"
        "    status:\n"
        "      code: 200\n"
        "      message: OK\n"
        "    headers:\n"
        "      content-type:\n"
        "      - application/json\n"
        "    body:\n"
        "      json:\n"
        "        reply: un, deux — 😀\n"
        "        choices: []\n"
        "        score: 1.5\n"
        "      layout: indented\n"
    )


def test_a_streamed_body_is_one_block_for_each_event() -> None:
    text = serializer.serialize(recording(STREAM, "text/event-stream; charset=utf-8"))
    assert text.endswith(
        "    body:\n"
        "      events:\n"
        "      - |-\n"
        "        event: start\n"
        '        data: {"text":"un"}\n'
        "      - |-\n"
        "        event: delta\n"
        '        data: {"text":"it\'s 😀"}\n'
        "      - |-\n"
        "        data: [DONE]\n"
    )


@pytest.mark.parametrize(
    ("body", "content_type", "kind"),
    [
        (
            '{"reply":"un","n":[1,2.5,null,true,-0.0,1e+100]}',
            "application/json",
            "json",
        ),
        ('{"reply":"deux\\nlignes","<<":{"2026-12-10":"~"}}', "text/plain", "json"),
        ("[]", "application/json", "json"),
        (INDENTED, "application/json", "json"),
        # JSON that neither layout writes again byte for byte is kept as text.
        ('{"reply": "un"}', "application/json", "text"),
        ('{"reply":"un","reply":"deux"}', "application/json", "text"),
        ('{"reply":"\\u00e9"}', "application/json", "text"),
        ('{"n":1e3,"zero":-0}', "application/json", "text"),
        ('{"reply":"un"}\n', "application/json", "text"),
        ('{"cut off":', "application/json", "text"),
        ("[" * 100_000, "application/json", "text"),
        ("[" * 100_000 + "]" * 100_000, "application/json", "text"),
        # One level deeper than is stored as data, and the deepest that is.
        ("[" * 101 + "]" * 101, "application/json", "text"),
        ('{"a":' * 99 + "[]" + "}" * 99, "application/json", "json"),
        (STREAM, "text/event-stream", "events"),
        ("\n\n", "text/event-stream", "events"),
        # A stream that does not end with a blank line, or uses other line endings.
        (STREAM[:-1], "text/event-stream", "text"),
        (STREAM.replace("\n", "\r\n"), "text/event-stream", "text"),
        (STREAM, "text/plain", "text"),
        ("", "text/plain", "text"),
        ("un, deux", "text/plain", "text"),
        (gzip.compress(b"un, deux"), "application/json", "bytes"),
        (b"\xff\x00{", "application/octet-stream", "bytes"),
        *[(text, "text/plain", "text") for text in AWKWARD],
        *[(f"{text}\n\n", "text/event-stream", "events") for text in AWKWARD],
        *[
            (
                json.dumps({text: [text]}, ensure_ascii=False, separators=(",", ":")),
                "",
                "json",
            )
            for text in AWKWARD
        ],
    ],
)
def test_a_body_is_read_back_as_it_was_recorded(
    body: str | bytes, content_type: str, kind: str
) -> None:
    for cassette in (recording(body, content_type), recording("", asked=body)):
        text = serializer.serialize(cassette)
        assert serializer.deserialize(text)["interactions"] == cassette["interactions"]
        assert "\r\n" not in text
    assert kind in stored(recording(body, content_type))


def test_a_json_body_is_stored_as_data() -> None:
    assert stored(recording('{"reply":"un","n":[1,2.5,null]}')) == {
        "json": {"reply": "un", "n": [1, 2.5, None]}
    }


def test_the_text_does_not_depend_on_two_values_being_one_object() -> None:
    cassette, shared = recording("un"), ["one list, used twice"]
    cassette["interactions"][0]["response"]["headers"] = {"a": shared, "b": shared}
    assert "&id" not in serializer.serialize(cassette)


def test_a_request_without_a_body_and_extra_fields_are_kept() -> None:
    cassette = recording("un", asked=None)
    cassette["interactions"][0]["response"]["url"] = "https://api.example.test/"
    cassette["metadata"] = {"recorded_with": "an invented tool"}
    written = serializer.deserialize(serializer.serialize(cassette))
    assert written == {key: cassette[key] for key in ("interactions", "metadata")}


@pytest.mark.parametrize(
    "unstorable",
    [
        lambda cassette: cassette["interactions"][0]["request"].update(
            body=io.BytesIO(b"planted-key")
        ),
        lambda cassette: cassette.update(metadata={"key": Path("planted-key")}),
        # A tuple is written as a list, so it would be read back as one.
        lambda cassette: cassette.update(metadata={"key": ("planted-key",)}),
        # Nested more deeply than PyYAML can write, on any supported Python.
        lambda cassette: cassette.update(
            metadata=json.loads("[" * 900 + '"planted-key"' + "]" * 900)
        ),
        lambda cassette: cassette["interactions"][0]["response"]["headers"].update(
            {"x-api-key": [b"planted-key"]}
        ),
        # What VCR.py records for aiohttp when a response has no body.
        lambda cassette: cassette["interactions"][0]["response"].update(body={}),
        # What VCR.py records for tornado.
        lambda cassette: cassette["interactions"][0]["response"].update(
            headers=[("x-api-key", ["planted-key"])]
        ),
    ],
)
def test_a_recording_that_cannot_be_stored_is_refused(
    unstorable: Callable[[dict[str, Any]], None],
) -> None:
    cassette = recording("un")
    unstorable(cassette)
    with pytest.raises(CassetteError) as refusal:
        serializer.serialize(cassette)
    assert "planted-key" not in str(refusal.value)


def edited(edit: Callable[[dict[str, Any]], Any]) -> str:
    """A cassette a person edited by hand, with a key planted where the edit is."""
    document = yaml.safe_load(serializer.serialize(recording(STREAM)))
    edit(document)
    return yaml.safe_dump(document)


def response(document: dict[str, Any]) -> dict[str, Any]:
    found: dict[str, Any] = document["interactions"][0]["response"]
    return found


def request(document: dict[str, Any]) -> dict[str, Any]:
    found: dict[str, Any] = document["interactions"][0]["request"]
    return found


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("", "it has no format_version"),
        ("- planted-key\n", "it has no format_version"),
        # What VCR.py's own serializer writes.
        ("interactions: []\nversion: 1\n", "it has no format_version"),
        ("format_version: 2\ninteractions: []\n", "its format_version is not 1"),
        ("format_version: 1\ninteractions: planted-key\n", "the cassette must have"),
        ("format_version: 1\n key: [planted-key\n", "line 2 is not YAML that a safe"),
        # A value meant as text that YAML reads as an alias or as a tag.
        ("format_version: 1\nkey: *planted-key\n", "line 2 is not YAML that a safe"),
        ("format_version: 1\nkey: !planted-key x\n", "line 2 is not YAML that a safe"),
        ("format_version: 1.0\ninteractions: []\n", "its format_version is not 1"),
        ("format_version: true\ninteractions: []\n", "its format_version is not 1"),
        ("format_version: 1\nkey: " + "[" * 2000 + "\n", "it is not YAML that a safe"),
        ("format_version: 1\nkey: \x00planted-key\n", "it is not YAML that a safe"),
        ("format_version: 1\n2026-99-99: planted-key\n", "it is not YAML that a safe"),
        (
            "format_version: 1\ninteractions:\n- !!python/object/apply:os.system\n"
            "  - planted-key\n",
            "line 3 has a Python object tag. A cassette is read with a safe load",
        ),
        (
            edited(lambda d: d["interactions"].append("planted-key")),
            "interaction 2 must have a request that is a mapping",
        ),
        (
            edited(lambda d: d["interactions"][0].update(response="planted-key")),
            "interaction 1 must have a response that is a mapping",
        ),
        (
            edited(lambda d: request(d).update(key="planted-key")),
            "request 1 must have a method, a uri, headers and a body, and no more",
        ),
        (
            edited(lambda d: request(d).update(method=["planted-key"])),
            "request 1 must have a method that is text",
        ),
        (
            edited(lambda d: request(d).update(body="planted-key")),
            "the body of request 1 must hold exactly one of",
        ),
        (
            edited(lambda d: response(d).pop("status")),
            "response 1 must have a status that is a mapping",
        ),
        (
            edited(lambda d: response(d)["status"].update(code="planted-key")),
            "the status of response 1 must have a code that is a whole number",
        ),
        (
            edited(lambda d: response(d).update(headers={"retry-after": 5})),
            "each header of response 1 must be a name with a list of text values",
        ),
        (
            edited(lambda d: response(d).update(headers={"x-api-key": [5]})),
            "each header of response 1 must be a name with a list of text values",
        ),
        (
            edited(lambda d: response(d).update(headers={5: ["planted-key"]})),
            "each header of response 1 must be a name with a list of text values",
        ),
        (
            edited(lambda d: response(d)["status"].update(code=True)),
            "the status of response 1 must have a code that is a whole number",
        ),
        (
            edited(lambda d: response(d).pop("body")),
            "the body of response 1 must hold exactly one of",
        ),
        (
            edited(lambda d: response(d)["body"].update(json="planted-key")),
            "the body of response 1 must hold exactly one of",
        ),
        (
            edited(lambda d: response(d).update(body={"text": "x", "key": "y"})),
            "the body of response 1 must hold exactly one of",
        ),
        (
            edited(lambda d: response(d).update(body={"text": "x", "layout": "y"})),
            "only a json body of response 1 can have a layout",
        ),
        (
            edited(lambda d: response(d).update(body={"json": {}, "layout": "x"})),
            "the layout of the body of response 1 must be compact or indented",
        ),
        (
            edited(lambda d: response(d).update(body={"json": {}, "layout": ["x"]})),
            "the layout of the body of response 1 must be compact or indented",
        ),
        (
            # An unquoted date is a date to YAML, and JSON has none.
            edited(lambda d: request(d).update(body={"json": [date(2026, 12, 10)]})),
            "the body of request 1 holds a value that JSON cannot express",
        ),
        (
            edited(lambda d: response(d).update(body={"events": "planted-key"})),
            "the body of response 1 must have a events that is a list",
        ),
        (
            edited(lambda d: response(d).update(body={"events": [b"planted-key"]})),
            "each event in the body of response 1 must be text",
        ),
        (
            edited(lambda d: response(d).update(body={"text": ["planted-key"]})),
            "the body of response 1 must have a text that is text",
        ),
        (
            edited(lambda d: response(d).update(body={"bytes": "planted-key"})),
            "the body of response 1 must have a bytes that is binary data",
        ),
    ],
)
def test_a_cassette_that_is_not_in_the_format_is_refused(
    text: str, problem: str
) -> None:
    with pytest.raises(CassetteError) as refusal:
        serializer.deserialize(text)
    assert problem in str(refusal.value)
    assert "planted-key" not in str(refusal.value)


def test_a_cassette_file_is_the_same_bytes_on_every_platform(tmp_path: Path) -> None:
    path = tmp_path / "made" / "on" / "demand" / "exchange.yaml"
    files = CassetteFiles(None)
    requests, responses, metadata = serializer_free_load(recording(INDENTED))
    cassette = {"requests": requests, "responses": responses, "metadata": metadata}
    files.save_cassette(str(path), cassette, serializer)
    written = path.read_bytes()
    assert b"\r" not in written
    assert "reply: un, deux — 😀\n".encode() in written
    assert written.decode("utf-8") == serializer.serialize(
        {**recording(INDENTED), "metadata": metadata}
    )


def serializer_free_load(cassette: dict[str, Any]) -> tuple[Any, Any, Any]:
    """What VCR.py holds in memory for a cassette, with one piece of metadata."""
    from vcr.serialize import deserialize  # type: ignore[import-untyped]

    text = serializer.serialize({**cassette, "metadata": {"note": "invented"}})
    loaded: tuple[Any, Any, Any] = deserialize(text, serializer)
    return loaded


def test_a_refused_write_names_the_file_and_leaves_it_alone(tmp_path: Path) -> None:
    path = tmp_path / "exchange.yaml"
    path.write_text("as it was")
    requests, responses, _ = serializer_free_load(recording("un"))
    responses[0]["headers"]["x-api-key"] = [Path("planted-key")]
    with pytest.raises(CassetteError) as refusal:
        CassetteFiles(None).save_cassette(
            path, {"requests": requests, "responses": responses}, serializer
        )
    assert str(refusal.value) == (
        f"Cannot write the cassette {path}: the recording holds a value that is not "
        "plain data."
    )
    assert path.read_text() == "as it was"


def test_a_cassette_that_is_not_utf8_is_refused_by_name(tmp_path: Path) -> None:
    path = tmp_path / "exchange.yaml"
    path.write_bytes(b"format_version: 1\nkey: planted-key-\xe9\n")
    with pytest.raises(CassetteError) as refusal:
        CassetteFiles(None).load_cassette(str(path), serializer)
    assert str(refusal.value) == f"Cannot load the cassette {path}: it is not UTF-8."


def test_a_cassette_that_cannot_be_read_is_not_treated_as_missing(
    tmp_path: Path,
) -> None:
    # A directory in the cassette's place cannot be read on any platform.
    path = tmp_path / "exchange.yaml"
    path.mkdir()
    with pytest.raises(CassetteError) as refusal:
        CassetteFiles(None).load_cassette(path, serializer)
    assert str(refusal.value).startswith(
        f"Cannot load the cassette {path}: reading it failed with "
    )


def test_the_cassettes_a_mark_adds_are_loaded_and_the_one_at_fault_is_named(
    tmp_path: Path,
) -> None:
    from pytest_recording._vcr import CombinedPersister

    good, bad = tmp_path / "good.yaml", tmp_path / "bad.yaml"
    good.write_text(serializer.serialize(recording("un")), encoding="utf-8")
    bad.write_text("interactions: []\n", encoding="utf-8")

    added = CassetteFiles(CombinedPersister([str(good), str(good)]))
    requests, responses = added.load_cassette(tmp_path / "missing.yaml", serializer)
    assert [request.uri for request in requests] == [
        "https://api.example.test/v1/messages"
    ]
    assert [response["body"]["string"] for response in responses] == [b"un"]

    with pytest.raises(CassetteError) as refusal:
        CassetteFiles(CombinedPersister([str(bad)])).load_cassette(good, serializer)
    assert str(refusal.value).startswith(
        f"Cannot load the cassette {bad}: it has no format_version"
    )


BODIES = {
    "/json": INDENTED.encode(),
    "/stream": STREAM.encode(),
    "/gzip": b"un, deux, trois, quatre, cinq",
    "/spaced": b'{"reply": "un"}',
}
CONTENT_TYPES = {"/stream": "text/event-stream"}

# The application under test. PORT, CLIENT and BODIES are filled in for each suite.
APP = """
import asyncio

import httpx2
import pytest

URL = "http://127.0.0.1:PORT"
ASKED = {"prompt": "Compte jusqu'à cinq."}


def send_sync(path):
    with httpx2.Client(trust_env=False) as client:
        return client.post(URL + path, json=ASKED)


def send_async(path):
    async def main():
        async with httpx2.AsyncClient(trust_env=False) as client:
            return await client.post(URL + path, json=ASKED)

    return asyncio.run(main())


@pytest.mark.vcr
@pytest.mark.default_cassette("exchange")
def test_exchange():
    for path, body in BODIES.items():
        assert send_CLIENT(path).content == body
"""


class Provider(HTTPServer):
    hits = 0


class Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        assert isinstance(self.server, Provider)
        self.server.hits += 1
        self.rfile.read(int(self.headers["content-length"]))
        body = BODIES[self.path.partition("?")[0]]
        self.send_response(200)
        self.send_header("content-type", CONTENT_TYPES.get(self.path, "text/plain"))
        if self.path == "/gzip":
            body = gzip.compress(body, mtime=0)
            self.send_header("content-encoding", "gzip")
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


@pytest.mark.parametrize("client", ["sync", "async"])
def test_a_recording_replays_the_bytes_it_recorded(
    client: str, pytester: pytest.Pytester, provider: Provider
) -> None:
    app = APP.replace("PORT", str(provider.server_port)).replace("CLIENT", client)
    pytester.makepyfile(test_app=app.replace("BODIES", repr(BODIES)))
    pytester.runpytest("--record-mode=once").assert_outcomes(passed=1)
    assert provider.hits == len(BODIES)

    written = (pytester.path / "cassettes" / "test_app" / "exchange.yaml").read_bytes()
    assert b"\r" not in written
    document = yaml.safe_load(written.decode("utf-8"))
    assert document["format_version"] == 1
    asked = [interaction["request"]["body"] for interaction in document["interactions"]]
    assert asked == [{"json": {"prompt": "Compte jusqu'à cinq."}}] * len(BODIES)
    answered = [it["response"]["body"] for it in document["interactions"]]
    assert answered == [
        {"json": json.loads(INDENTED), "layout": "indented"},
        {"events": STREAM[:-2].split("\n\n")},
        {"bytes": gzip.compress(BODIES["/gzip"], mtime=0)},
        {"text": '{"reply": "un"}'},
    ]

    # The default mode replays, and the inner test compares each body it is given.
    pytester.runpytest().assert_outcomes(passed=1)
    assert provider.hits == len(BODIES)
    cassette = pytester.path / "cassettes" / "test_app" / "exchange.yaml"
    assert cassette.read_bytes() == written


def test_a_cassette_with_metadata_replays(
    pytester: pytest.Pytester, provider: Provider
) -> None:
    app = APP.replace("PORT", str(provider.server_port)).replace("BODIES", "{}")
    pytester.makepyfile(
        test_app=app
        + """
@pytest.mark.vcr
def test_noted(vcr):
    assert send_sync("/json").status_code == 200
    # In replay VCR.py raises here unless the cassette's metadata was loaded.
    assert vcr.get_metadata("recorded_by", "someone") == "someone"
"""
    )
    recorded = pytester.runpytest("--record-mode=once", "-k", "test_noted")
    recorded.assert_outcomes(passed=1)
    pytester.runpytest("-k", "test_noted").assert_outcomes(passed=1)
    assert provider.hits == 1


def test_a_refused_write_shows_nothing_of_the_recording(
    pytester: pytest.Pytester, provider: Provider
) -> None:
    app = APP.replace("PORT", str(provider.server_port)).replace("BODIES", "{}")
    pytester.makepyfile(
        test_app=app
        + """
@pytest.mark.vcr
def test_refused(vcr):
    assert send_sync("/json?api_key=planted-key").status_code == 200
    # A tuple is written as a list, so the recording would not read back the same.
    vcr.get_metadata("recorded_by", ("someone",))
"""
    )

    result = pytester.runpytest("--record-mode=once", "-k", "test_refused")

    result.assert_outcomes(passed=1, errors=1)
    result.stdout.fnmatch_lines(
        [
            "*CassetteError: Cannot write the cassette *test_refused.yaml: the "
            "recording would not read back as it was made."
        ]
    )
    shown = result.stdout.str()
    assert "planted-key" not in shown and "un, deux" not in shown
    assert not (pytester.path / "cassettes").exists()


@pytest.mark.parametrize("mode", ["none", "new_episodes"])
def test_a_python_object_tag_is_refused_and_builds_nothing(
    mode: str, pytester: pytest.Pytester
) -> None:
    pytester.makepyfile(
        """
        import pytest

        @pytest.mark.vcr
        def test_exchange():
            pass
        """
    )
    made = pytester.path / "made-by-the-cassette"
    cassette = (
        pytester.path
        / "cassettes"
        / "test_a_python_object_tag_is_refused_and_builds_nothing"
        / "test_exchange.yaml"
    )
    cassette.parent.mkdir(parents=True)
    text = (
        "format_version: 1\n"
        "interactions:\n"
        f"- !!python/object/apply:os.mkdir ['{made.as_posix()}']\n"
    )
    cassette.write_text(text)

    result = pytester.runpytest(f"--record-mode={mode}")

    result.assert_outcomes(errors=1)
    result.stdout.fnmatch_lines(
        [
            "*CassetteError: Cannot load the cassette *test_exchange.yaml: line 3 has "
            "a Python object tag. A cassette is read with a safe load, which builds "
            "no Python object."
        ]
    )
    assert not made.exists()
    assert cassette.read_text() == text


REPLACEMENTS = {
    "a serializer in the mark": """
        import pytest

        @pytest.mark.vcr(serializer="json")
        def test_exchange():
            pass
        """,
    "a persister in vcr_config": """
        import pytest
        from vcr.persisters.filesystem import FilesystemPersister

        @pytest.fixture
        def vcr_config():
            return {"persister": FilesystemPersister}

        @pytest.mark.vcr
        def test_exchange():
            pass
        """,
    "a serializer registered by a hook": """
        import pytest
        from vcr.serializers import yamlserializer

        class Plugin:
            def pytest_recording_configure(self, vcr):
                vcr.register_serializer("yaml", yamlserializer)

        @pytest.fixture(autouse=True, scope="session")
        def team_plugin(pytestconfig):
            pytestconfig.pluginmanager.register(Plugin())

        @pytest.mark.vcr
        def test_exchange():
            pass
        """,
}


@pytest.mark.parametrize("source", REPLACEMENTS.values(), ids=REPLACEMENTS.keys())
def test_replacing_the_serializer_warns(source: str, pytester: pytest.Pytester) -> None:
    pytester.makepyfile(source)
    result = pytester.runpytest()
    result.assert_outcomes(passed=1, warnings=1)
    result.stdout.fnmatch_lines(
        ["*SerializerReplacedWarning: The configuration of this test replaces*"]
    )


def test_the_default_configuration_does_not_warn(pytester: pytest.Pytester) -> None:
    pytester.makepyfile(
        """
        import pytest

        @pytest.fixture
        def vcr_config():
            return {"serializer": "yaml", "record_mode": "none"}

        @pytest.mark.vcr
        def test_exchange():
            pass
        """
    )
    pytester.runpytest("-W", "error").assert_outcomes(passed=1)


def test_a_cassette_without_vcrpy_private_attributes_does_not_fail_the_test(
    pytester: pytest.Pytester,
) -> None:
    # The warning reads two attributes VCR.py does not expose, so it may rename them.
    pytester.makepyfile(
        """
        import pytest

        class Cassette:
            path, requests = "invented.yaml", []

            def find_requests_with_most_matches(self, request):
                return []

        @pytest.fixture
        def vcr():
            return Cassette()

        def test_exchange(vcr):
            pass
        """
    )
    pytester.runpytest("-W", "error").assert_outcomes(passed=1)

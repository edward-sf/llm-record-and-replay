"""The cassette format, and the one place a cassette file is read or written.

It keeps the first half of guarantee 6: a cassette is plain data, read with a safe
load, so loading one never executes code. The layout is in docs/cassette-format.md.

VCR.py is given this module as its serializer, and ``CassetteFiles`` as its persister.
"""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any, NoReturn

import yaml
from vcr.persisters.filesystem import (  # type: ignore[import-untyped]
    CassetteNotFoundError,
)
from vcr.serialize import (  # type: ignore[import-untyped]
    deserialize as _deserialize_with,
)
from vcr.serialize import serialize as _serialize_with

FORMAT_VERSION = 1


class CassetteError(Exception):
    """A cassette that cannot be read, or a recording that cannot be written."""


# How a JSON body was laid out on the wire. A body is stored as data only when one of
# these writes its exact bytes again, and a body that names no layout is compact.
_LAYOUTS: dict[str, Callable[[Any], str]] = {
    # What httpx sends, so what both provider SDKs send, and what Anthropic answers.
    "compact": lambda value: json.dumps(
        value, ensure_ascii=False, separators=(",", ":")
    ),
    # What OpenAI answers with when the response is not streamed.
    "indented": lambda value: json.dumps(value, ensure_ascii=False, indent=2) + "\n",
}
# JSON nested more deeply is stored as text. PyYAML recurses once for each level, and
# a fixed bound keeps the choice the same whatever the recursion limit of the Python.
_MAX_DEPTH = 100
_BODY_KINDS = {"json", "events", "text", "bytes"}
_YAML_NAMES = {dict: "a mapping", list: "a list", str: "text", int: "a whole number"}


class _Dumper(yaml.SafeDumper):
    """A safe dumper that writes text as a block wherever a block reads better."""

    def ignore_aliases(self, data: Any) -> bool:
        # No anchors: the text must not depend on two values being one object.
        return True


class _Block(str):
    """Text written as a block even when it is one line, so that it needs no quotes."""


def _represent_str(dumper: yaml.SafeDumper, text: str) -> yaml.ScalarNode:
    style = "|" if isinstance(text, _Block) or "\n" in text else None
    if any(character in text for character in "\x85\u2028\u2029"):
        # PyYAML reads these back as line breaks unless they are written as escapes.
        style = '"'
    return dumper.represent_scalar("tag:yaml.org,2002:str", str(text), style=style)


_Dumper.add_representer(str, _represent_str)
_Dumper.add_representer(_Block, _represent_str)


def serialize(cassette_dict: dict[str, Any]) -> str:
    """Lay out what VCR.py recorded as the text of a cassette file."""
    document: dict[str, Any] = {"format_version": FORMAT_VERSION, "interactions": []}
    for number, interaction in enumerate(cassette_dict["interactions"], 1):
        request, response = interaction["request"], interaction["response"]
        held = response.get("body")
        if not isinstance(response.get("headers"), dict) or not (
            isinstance(held, dict) and "string" in held
        ):
            # VCR.py's aiohttp stub records a response with no body as an empty
            # mapping, and its tornado stub records headers as a list of pairs.
            raise CassetteError(
                f"response {number} has a shape this release does not store. It "
                "stores what VCR.py records for httpx, and not everything it records "
                "for aiohttp or tornado"
            )
        extra = sorted(response.keys() - {"status", "headers", "body"})
        document["interactions"].append(
            {
                "request": {
                    "method": request["method"],
                    "uri": request["uri"],
                    "headers": dict(sorted(request["headers"].items())),
                    "body": _encode_body(request["body"], request["headers"]),
                },
                "response": {
                    "status": dict(sorted(response["status"].items())),
                    "headers": dict(sorted(response["headers"].items())),
                    "body": _encode_body(
                        response["body"]["string"], response["headers"]
                    ),
                    **{key: response[key] for key in extra},
                },
            }
        )
    if cassette_dict.get("metadata"):
        document["metadata"] = cassette_dict["metadata"]
    try:
        # The pure Python dumper, so that every platform writes the same bytes.
        text = yaml.dump(
            document,
            Dumper=_Dumper,
            allow_unicode=True,
            sort_keys=False,
            width=float("inf"),
        )
        written = deserialize(text)
    except yaml.YAMLError:
        # PyYAML's message prints the value it refused, so it is not repeated.
        raise CassetteError(
            "the recording holds a value that is not plain data"
        ) from None
    except RecursionError:
        raise CassetteError("the recording is nested too deeply to store") from None
    # Refuse a recording that would replay differently, whatever the cause.
    if any(written.get(key) != cassette_dict.get(key) for key in _CHECKED):
        raise CassetteError("the recording would not read back as it was made")
    return text


_CHECKED = ("interactions", "metadata")


def deserialize(cassette_string: str) -> dict[str, Any]:
    """Read the text of a cassette file into the dictionary VCR.py expects."""
    try:
        document = yaml.safe_load(cassette_string)
    except yaml.MarkedYAMLError as error:
        # Only the line number: PyYAML's reason can repeat a tag or an alias, and a
        # value that was meant to be text can start with the mark of either.
        line = error.problem_mark.line + 1 if error.problem_mark else "?"
        if "tag:yaml.org,2002:python/" in (error.problem or ""):
            raise CassetteError(
                f"line {line} has a Python object tag. A cassette is read with a "
                "safe load, which builds no Python object"
            ) from None
        raise CassetteError(f"line {line} is not YAML that a safe load reads") from None
    except (yaml.YAMLError, ValueError, RecursionError):
        # A character YAML does not allow, a date or a number that is not one, or
        # nesting too deep to read. No message is repeated: each can print a value.
        raise CassetteError("it is not YAML that a safe load reads") from None
    if not isinstance(document, dict) or "format_version" not in document:
        raise CassetteError(
            "it has no format_version, so pytest-llm-recording did not write it. "
            "Record it again with --record-mode=rewrite"
        )
    if repr(document["format_version"]) != repr(FORMAT_VERSION):
        raise CassetteError(
            f"its format_version is not {FORMAT_VERSION}, the only format this "
            "release of pytest-llm-recording reads"
        )
    cassette: dict[str, Any] = {"interactions": []}
    recorded = _field(document, "interactions", list, "the cassette")
    for number, interaction in enumerate(recorded, 1):
        request = _field(interaction, "request", dict, f"interaction {number}")
        response = _field(interaction, "response", dict, f"interaction {number}")
        asked, answered = f"request {number}", f"response {number}"
        if request.keys() != {"method", "uri", "headers", "body"}:
            raise CassetteError(
                f"{asked} must have a method, a uri, headers and a body, and no more"
            )
        status = _field(response, "status", dict, answered)
        _field(status, "code", int, f"the status of {answered}")
        _field(status, "message", str, f"the status of {answered}")
        cassette["interactions"].append(
            {
                "request": {
                    "method": _field(request, "method", str, asked),
                    "uri": _field(request, "uri", str, asked),
                    "body": _decode_body(request["body"], asked, optional=True),
                    "headers": _headers(request, asked),
                },
                "response": {
                    **response,
                    "headers": _headers(response, answered),
                    "body": {"string": _decode_body(response.get("body"), answered)},
                },
            }
        )
    if document.get("metadata"):
        cassette["metadata"] = document["metadata"]
    return cassette


def _encode_body(body: Any, headers: dict[str, list[str]]) -> dict[str, Any] | None:
    if body is None:
        return None
    if isinstance(body, bytes):
        # VCR.py turned every body that is UTF-8 into text, so this one is not.
        return {"bytes": body}
    if not isinstance(body, str):
        raise CassetteError(
            f"a body is a {type(body).__name__}, and a cassette stores text or bytes"
        )
    if body[:1] in ("{", "["):
        try:
            value = json.loads(body)
            layouts = [
                name
                for name, write in _LAYOUTS.items()
                if not _is_deeper(value, _MAX_DEPTH) and write(value) == body
            ]
        except (ValueError, RecursionError):
            layouts = []
        if layouts:
            named = {} if layouts[0] == "compact" else {"layout": layouts[0]}
            return {"json": value, **named}
    is_stream = any(
        name.lower() == "content-type" and "text/event-stream" in " ".join(values)
        for name, values in headers.items()
    )
    if is_stream and body.endswith("\n\n"):
        return {"events": [_Block(event) for event in body[:-2].split("\n\n")]}
    return {"text": _Block(body)}


def _is_deeper(value: Any, depth: int) -> bool:
    level = [value]
    for _ in range(depth):
        level = [
            child
            for item in level
            if isinstance(item, (dict, list))
            for child in (item.values() if isinstance(item, dict) else item)
        ]
        if not level:
            return False
    return True


def _decode_body(body: Any, where: str, optional: bool = False) -> str | bytes | None:
    if body is None and optional:
        return None
    kinds = body.keys() & _BODY_KINDS if isinstance(body, dict) else set()
    if len(kinds) != 1 or body.keys() - kinds - {"layout"}:
        raise CassetteError(
            f"the body of {where} must hold exactly one of json, events, text and bytes"
        )
    if "json" in body:
        layout = body.get("layout", "compact")
        if not isinstance(layout, str) or layout not in _LAYOUTS:
            names = " or ".join(_LAYOUTS)
            raise CassetteError(f"the layout of the body of {where} must be {names}")
        try:
            return _LAYOUTS[layout](body["json"])
        except (TypeError, ValueError):
            # A date or a binary value, which YAML can hold and JSON cannot.
            raise CassetteError(
                f"the body of {where} holds a value that JSON cannot express"
            ) from None
    if "layout" in body:
        raise CassetteError(f"only a json body of {where} can have a layout")
    if "events" in body:
        events = _field(body, "events", list, f"the body of {where}")
        if not all(isinstance(event, str) for event in events):
            raise CassetteError(f"each event in the body of {where} must be text")
        return "".join(f"{event}\n\n" for event in events)
    if "text" in body:
        return _field(body, "text", str, f"the body of {where}")  # type: ignore[no-any-return]
    return _field(body, "bytes", bytes, f"the body of {where}")  # type: ignore[no-any-return]


def _headers(part: dict[str, Any], where: str) -> dict[str, list[str]]:
    headers: dict[str, list[str]] = _field(part, "headers", dict, where)
    for name, values in headers.items():
        if not isinstance(values, list) or not all(
            isinstance(value, str) for value in [name, *values]
        ):
            raise CassetteError(
                f"each header of {where} must be a name with a list of text values, "
                "and a number among them needs quotes"
            )
    return headers


def _field(mapping: Any, key: str, kind: type, where: str) -> Any:
    """Return a field of a cassette, or say where it is missing or of the wrong kind."""
    found = mapping.get(key) if isinstance(mapping, dict) else None
    # YAML's true and false are whole numbers to Python, and no field is either.
    if not isinstance(found, kind) or isinstance(found, bool):
        name = _YAML_NAMES.get(kind, "binary data")
        raise CassetteError(f"{where} must have a {key} that is {name}")
    return found


def _refuse(action: str, paths: str, reason: str) -> NoReturn:
    # Raised from here so that the frame pytest prints the arguments of holds the
    # path and the reason, and not the recording or the text of the file.
    raise CassetteError(f"Cannot {action} the cassette {paths}: {reason}.") from None


class CassetteFiles:
    """The persister, which stands in for pytest-recording's for two reasons.

    An error names the cassette file at fault, and a cassette is read and written as
    UTF-8 with Unix line endings on every platform, where VCR.py would use the
    machine's own. It takes pytest-recording's persister for one thing only: the
    extra cassettes a ``vcr`` mark names, which are loaded after the test's own.
    """

    def __init__(self, inner: Any) -> None:
        self._inner = inner

    def load_cassette(self, cassette_path: Any, serializer: Any) -> Any:
        requests: list[Any] = []
        responses: list[Any] = []
        metadata: list[Any] = []
        extra = getattr(self._inner, "extra_paths", [])
        for path in dict.fromkeys(str(path) for path in [cassette_path, *extra]):
            try:
                text = Path(path).read_text(encoding="utf-8")
            except FileNotFoundError:
                continue
            except UnicodeDecodeError:
                _refuse("load", path, "it is not UTF-8")
            except OSError as error:
                # Not treated as missing: a record mode would call the provider again.
                _refuse("load", path, f"reading it failed with {type(error).__name__}")
            try:
                asked, answered, *noted = _deserialize_with(text, serializer)
            except CassetteError as error:
                _refuse("load", path, str(error))
            requests += asked
            responses += answered
            # Only the test's own cassette is written, so only its metadata is kept.
            if path == str(cassette_path):
                metadata = noted
        if not requests:
            raise CassetteNotFoundError
        return requests, responses, *metadata

    def save_cassette(
        self, cassette_path: Any, cassette_dict: dict[str, Any], serializer: Any
    ) -> None:
        try:
            # Serialized before the file is opened, so a refusal leaves it untouched.
            text = _serialize_with(cassette_dict, serializer)
        except CassetteError as error:
            _refuse("write", str(cassette_path), str(error))
        path = Path(cassette_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")

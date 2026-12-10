"""The proof ADR-0001 rests on: VCR.py records and replays both provider SDKs.

Each test replays a committed cassette and compares what the SDK returned with the
baseline saved beside the cassette by the run that recorded it. A streamed test
therefore fails unless replay yields the same sequence of SDK events as recording.

To record again, which costs money and is never done in CI: delete the test's
cassette and its ``.events.json`` baseline, set ``OPENAI_API_KEY`` and
``ANTHROPIC_API_KEY``, run this, and read every new cassette before committing it:

    uv run pytest tests/test_sdk_replay.py --record-mode=once
"""

import json
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from anthropic import Anthropic, AsyncAnthropic
from openai import AsyncOpenAI, OpenAI
from pydantic import BaseModel

pytestmark = pytest.mark.vcr

Events = list[dict[str, Any]]

# Invented, and small enough that recording costs a fraction of a cent.
PROMPT = "Count from one to five in words, separated by commas."
OPENAI_MODEL = "gpt-5.4-mini"
ANTHROPIC_MODEL = "claude-haiku-5-5"
MAX_TOKENS = 64

# The redacting serializer is a later sub-issue. Until it exists, a cassette keeps
# only the headers named here, so no credential, cookie or account id can reach it.
KEPT_REQUEST_HEADERS = {"accept", "anthropic-version", "content-type"}
KEPT_RESPONSE_HEADERS = {"content-encoding", "content-type"}


def _dump(model: BaseModel) -> dict[str, Any]:
    # Only the fields the response carried, so that an SDK release which adds an
    # optional field to one of its types does not change a baseline.
    return model.model_dump(mode="json", exclude_unset=True)


def _keep_request_headers(request: Any) -> Any:
    request.headers = {
        k: v for k, v in request.headers.items() if k.lower() in KEPT_REQUEST_HEADERS
    }
    return request


def _keep_response_headers(response: dict[str, Any]) -> dict[str, Any]:
    response["headers"] = {
        k: v
        for k, v in response["headers"].items()
        if k.lower() in KEPT_RESPONSE_HEADERS
    }
    return response


@pytest.fixture(scope="module")
def vcr_config() -> dict[str, Any]:
    return {
        "before_record_request": _keep_request_headers,
        "before_record_response": _keep_response_headers,
        "decode_compressed_response": True,
        # VCR.py ignores the body by default; a recording answers its own request only.
        "match_on": ["method", "scheme", "host", "port", "path", "query", "body"],
    }


@pytest.fixture
def key(record_mode: str) -> Callable[[str], str]:
    """Return a real key when recording. Replay reads nothing from the environment."""
    return lambda name: (
        "replay-needs-no-key" if record_mode == "none" else os.environ[name]
    )


@pytest.fixture
def check_baseline(
    vcr: Any, vcr_cassette_dir: str, default_cassette_name: str
) -> Callable[[Events], None]:
    path = Path(vcr_cassette_dir, f"{default_cassette_name}.events.json")

    def check(received: Events) -> None:
        assert received
        # Only the run that recorded the cassette writes the baseline, so a replay
        # can never overwrite what the SDK returned for the live response.
        if vcr.dirty:
            # VCR.py creates the cassette directory only when the test ends.
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(received, indent=2) + "\n", encoding="utf-8")
        assert received == json.loads(path.read_text(encoding="utf-8"))

    return check


# The base URLs are fixed so that replay does not depend on OPENAI_BASE_URL or
# ANTHROPIC_BASE_URL, and retries are off so that a failure is never recorded twice.
def _openai(key: Callable[[str], str]) -> OpenAI:
    return OpenAI(
        api_key=key("OPENAI_API_KEY"),
        base_url="https://api.openai.com/v1",
        max_retries=0,
    )


def _async_openai(key: Callable[[str], str]) -> AsyncOpenAI:
    return AsyncOpenAI(
        api_key=key("OPENAI_API_KEY"),
        base_url="https://api.openai.com/v1",
        max_retries=0,
    )


def _anthropic(key: Callable[[str], str]) -> Anthropic:
    return Anthropic(
        api_key=key("ANTHROPIC_API_KEY"),
        base_url="https://api.anthropic.com",
        max_retries=0,
    )


def _async_anthropic(key: Callable[[str], str]) -> AsyncAnthropic:
    return AsyncAnthropic(
        api_key=key("ANTHROPIC_API_KEY"),
        base_url="https://api.anthropic.com",
        max_retries=0,
    )


def test_openai_not_streamed(
    key: Callable[[str], str], check_baseline: Callable[[Events], None]
) -> None:
    completion = _openai(key).chat.completions.create(
        model=OPENAI_MODEL,
        max_completion_tokens=MAX_TOKENS,
        messages=[{"role": "user", "content": PROMPT}],
    )
    check_baseline([_dump(completion)])


def test_openai_streamed(
    key: Callable[[str], str], check_baseline: Callable[[Events], None]
) -> None:
    stream = _openai(key).chat.completions.create(
        model=OPENAI_MODEL,
        max_completion_tokens=MAX_TOKENS,
        messages=[{"role": "user", "content": PROMPT}],
        stream=True,
    )
    check_baseline([_dump(chunk) for chunk in stream])


def test_anthropic_not_streamed(
    key: Callable[[str], str], check_baseline: Callable[[Events], None]
) -> None:
    message = _anthropic(key).messages.create(
        model=ANTHROPIC_MODEL,
        max_tokens=MAX_TOKENS,
        thinking={"type": "disabled"},
        messages=[{"role": "user", "content": PROMPT}],
    )
    check_baseline([_dump(message)])


def test_anthropic_streamed(
    key: Callable[[str], str], check_baseline: Callable[[Events], None]
) -> None:
    stream = _anthropic(key).messages.create(
        model=ANTHROPIC_MODEL,
        max_tokens=MAX_TOKENS,
        thinking={"type": "disabled"},
        messages=[{"role": "user", "content": PROMPT}],
        stream=True,
    )
    check_baseline([_dump(event) for event in stream])


@pytest.mark.anyio
async def test_openai_not_streamed_async(
    key: Callable[[str], str], check_baseline: Callable[[Events], None]
) -> None:
    completion = await _async_openai(key).chat.completions.create(
        model=OPENAI_MODEL,
        max_completion_tokens=MAX_TOKENS,
        messages=[{"role": "user", "content": PROMPT}],
    )
    check_baseline([_dump(completion)])


@pytest.mark.anyio
async def test_openai_streamed_async(
    key: Callable[[str], str], check_baseline: Callable[[Events], None]
) -> None:
    stream = await _async_openai(key).chat.completions.create(
        model=OPENAI_MODEL,
        max_completion_tokens=MAX_TOKENS,
        messages=[{"role": "user", "content": PROMPT}],
        stream=True,
    )
    check_baseline([_dump(chunk) async for chunk in stream])


@pytest.mark.anyio
async def test_anthropic_not_streamed_async(
    key: Callable[[str], str], check_baseline: Callable[[Events], None]
) -> None:
    message = await _async_anthropic(key).messages.create(
        model=ANTHROPIC_MODEL,
        max_tokens=MAX_TOKENS,
        thinking={"type": "disabled"},
        messages=[{"role": "user", "content": PROMPT}],
    )
    check_baseline([_dump(message)])


@pytest.mark.anyio
async def test_anthropic_streamed_async(
    key: Callable[[str], str], check_baseline: Callable[[Events], None]
) -> None:
    stream = await _async_anthropic(key).messages.create(
        model=ANTHROPIC_MODEL,
        max_tokens=MAX_TOKENS,
        thinking={"type": "disabled"},
        messages=[{"role": "user", "content": PROMPT}],
        stream=True,
    )
    check_baseline([_dump(event) async for event in stream])

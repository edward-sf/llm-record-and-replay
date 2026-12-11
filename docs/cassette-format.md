# The Cassette Format

A cassette is a YAML file that holds what one test recorded. The plugin's serializer owns its layout, which keeps the first half of guarantee 6 of the [product specification](PRODUCT.md#guarantees): loading a cassette never executes code. The format is at **version 1**.

## What a cassette looks like

This cassette holds one streamed exchange. The content is invented.

```yaml
format_version: 1
interactions:
- request:
    method: POST
    uri: https://api.example.test/v1/messages
    headers:
      accept:
      - application/json
      content-type:
      - application/json
    body:
      json:
        model: example-model
        stream: true
        messages:
        - role: user
          content: Count from one to three.
  response:
    status:
      code: 200
      message: OK
    headers:
      content-type:
      - text/event-stream
    body:
      events:
      - |-
        event: delta
        data: {"text":"one, two, three"}
      - |-
        data: [DONE]
```

The parts of a cassette:

- **`format_version`** is the version of this layout. Every cassette has one, and it comes first.
- **`interactions`** lists each request with its response, in the order they were recorded.
- **A request** has a `method`, a `uri`, `headers` and a `body`, and nothing else. A request sent without a body has `body: null`.
- **A response** has a `status` with a `code` and a `message`, `headers` and a `body`. Any other field VCR.py recorded for the response is kept after these.
- **Headers** map each name to a list of text values, and are written sorted by name, capitals first.
- **`metadata`** appears at the end only when VCR.py holds some for the cassette. `pytest-recording` 0.15.0 cannot load such a cassette, as [Known limits](#known-limits) explains.

## How a body is stored

A body is stored under exactly one of four keys. The serializer picks the first that fits.

| Key | Used for | What the file holds |
| :--- | :--- | :--- |
| `json` | A JSON object or array in a layout the serializer knows | The data as YAML, with its keys in their original order |
| `events` | A `text/event-stream` response that ends with a blank line | A list with one block of text for each event |
| `text` | Any other body that is UTF-8 | The text as one block, or as one quoted line when a block cannot hold it |
| `bytes` | A body that is not UTF-8, such as a compressed one | The bytes in base64, under YAML's standard `!!binary` tag |

A block cannot hold a tab, a carriage return, a space at the end of a line or a control character. Text or an event that contains one is written as a single quoted line with escapes, and is still replayed exactly.

A `json` body is written again on replay from its data, so the serializer stores JSON as data only when that gives back the exact bytes. It knows two layouts:

- **`compact`** has no spaces and keeps characters outside ASCII as they are. `httpx` sends this, so both provider SDKs do, and Anthropic answers with it. A `json` body with no `layout` key is compact.
- **`indented`** has two spaces of indent and a final line break. OpenAI answers with it when a response is not streamed. Such a body carries `layout: indented`.

A JSON body in any other layout is stored as `text`. That covers other spacing, `\u` escapes, a repeated key, and a number written as `1e3` or `-0`. So is a JSON body nested more than 100 levels deep. Either is still replayed exactly; it is only less readable.

## What is replayed exactly

**Every body is replayed byte for byte,** whichever key holds it. Before a cassette is written, the serializer reads its own output back and compares it with the recording. If the two differ, it refuses the write.

Three things are not kept as they arrived:

- **Header order.** Headers are sorted by name. The values of a repeated header keep their order.
- **Whether two values were one object.** The file never uses a YAML anchor, so a value used twice is written twice.
- **The file-like form of a request body.** A request body that is a file object or an iterator cannot be stored, and the write is refused. `httpx` and `httpx2` hand over bytes, so neither provider SDK is affected.
- **Line endings and encoding of the file itself.** A cassette is written as UTF-8 with Unix line endings on every platform, so the same recording gives the same bytes on Windows as elsewhere.

The output does not depend on the clock, the platform, the Python version or the order of a set. The same recording always serializes to the same text.

## Safe loading

A cassette is read with PyYAML's safe load and written with its safe dump.

- **A tag that would build a Python object is refused.** A file containing `!!python/object/apply:os.system`, or any other tag outside standard YAML, fails to load, and nothing is built or called.
- **A cassette that is not in this format is refused.** Each part is checked when the file is loaded, so a mistake in a cassette edited by hand is reported before the test runs.
- **A cassette that cannot be loaded is not recorded over.** The error stops the test before any request is made. There are two exceptions, both in `pytest-recording`: `--record-mode=rewrite` deletes the cassette before it is read, and a file the process has no permission to read is treated as missing.

An error names the cassette file and what is wrong:

```text
CassetteError: Cannot load the cassette tests/cassettes/test_agent/test_plan.yaml: line 12 has a Python object tag. A cassette is read with a safe load, which builds no Python object.
```

The message gives a line number or a position such as `response 1`. It never repeats text from the file or a value from the recording, and the function that raises it holds neither, so pytest's default traceback does not print them either.

Safe loading has three edges, all PyYAML's own behaviour:

- **A repeated key is not an error.** The last one wins, as in most YAML readers.
- **A key in a `json` body that is not text is turned into text,** as JSON requires. `1: a` is replayed as `{"1":"a"}`.
- **Aliases are expanded.** A small file built from nested aliases can use a great deal of memory when it is loaded. This is a way to slow a test run down, not to execute code.

## Cassettes written by VCR.py alone

A cassette with no `format_version` was not written by this plugin, and it is refused with a message that says so. Record it again with `--record-mode=rewrite`.

Loading VCR.py's own layout was considered and left out. Those cassettes were written without redaction, and [ADR-0001](adr/0001-pytest-plugin-on-vcrpy.md) already has a team re-record them when it adopts the plugin.

## When a test replaces the serializer

A test can replace the plugin's serializer through its own configuration, and the cassette format then no longer applies to that test's cassette. The plugin warns with `SerializerReplacedWarning` when it sees any of these:

- a `serializer` other than `yaml` in `vcr_config` or in the `vcr` mark
- a `persister` in `vcr_config` or in the mark
- a `pytest_recording_configure` hook that registers another serializer under the name `yaml`, or another persister. A hook marked `tryfirst` runs before the plugin's, so the plugin's serializer replaces what it registered, and nothing warns

A suite that does this on purpose silences the warning in its pytest configuration:

```toml
[tool.pytest.ini_options]
filterwarnings = ["ignore::pytest_llm_recording.plugin.SerializerReplacedWarning"]
```

## Known limits

- **Only recordings made through `httpx` and `httpx2` are proven.** Those are the clients the OpenAI and Anthropic SDKs use. The response VCR.py builds for `aiohttp`, `tornado` or `boto3` has another shape in places, such as a response with no body or a header value in bytes, and the serializer fails on those instead of storing them.
- **`pytest-recording` 0.15.0 cannot load a cassette that has VCR.py metadata.** A test that calls the cassette's `get_metadata` records a cassette the serializer can read, and `pytest-recording` then fails on it with `ValueError: too many values to unpack`. The same happens with VCR.py's own serializer.
- **Reading is done in pure Python.** PyYAML's C loader is faster, but it is not installed everywhere, and one loader on every machine keeps replay the same on every machine. Measured on a 2026 laptop: a cassette of 0.9 MB made almost entirely of small JSON fields took half a second to read. A cassette of a few tens of kilobytes takes a few milliseconds.
- **A test that loads several cassettes gets all their names in an error.** `pytest-recording` reads the extra cassettes a `vcr` mark names, so the plugin cannot tell which file was at fault.
- **Credentials are not removed yet.** Redaction is a later sub-issue. It will run inside the serializer, which every write already passes through.

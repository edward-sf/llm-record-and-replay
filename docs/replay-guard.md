# The Replay Guard

The replay guard keeps guarantee 1 of the [product specification](PRODUCT.md#guarantees): replay never reaches the network. It is on as soon as the package is installed, and it does two things.

## It blocks the network for every test

The network is blocked for every test, whether or not the test is marked `vcr`. A test that opens an outgoing connection fails with `RuntimeError: Network is disabled for host ...`.

One case is let through: a test marked `vcr`, run in a record mode (`once`, `new_episodes`, `all` or `rewrite`, from `--record-mode`, `vcr_config` or the mark), reaches the provider so that it can be recorded. A test without the mark stays blocked in every record mode.

The block is the one `pytest-recording` ships as `--block-network`. The plugin turns it on, so that flag is no longer needed.

### What the block covers

**The block covers Python sockets.** It replaces `socket.socket.connect` and `connect_ex` while a test runs, and puts them back when the test ends, whether it passed or failed. A client built on Python's `socket` module connects that way. That includes `httpx2`, which the OpenAI and Anthropic SDKs use, through both its synchronous and its asynchronous client, except for asyncio on Windows, as described below. `pytest-recording` blocks `pycurl` as well.

The block does not cover:

- **asyncio on Windows.** asyncio's default event loop on Windows connects through `ConnectEx` and not through `socket.socket.connect`. Measured in CI on a Windows runner: an async test that is not marked `vcr` reached a local server with the block on. Synchronous clients are blocked on Windows, and a test marked `vcr` is unaffected, because VCR.py refuses an unrecorded request before any connection is made. It is reported to `pytest-recording`, with a fix, as [issue 240](https://github.com/kiwicom/pytest-recording/issues/240), and the Windows job in CI fails on the day the fix arrives. Until then, async tests on Windows are blocked if they run on `asyncio.SelectorEventLoop`, which connects through `socket.socket.connect`: the same connection was refused there on a Windows runner. How to select that loop depends on the async test plugin, and it does not support subprocesses on Windows.
- **A client with its own sockets,** written in C or Rust. `uvloop` connects in C and is expected to be in this group; it was not checked.
- **Connectionless UDP.** `sendto` on a socket that was never connected is not blocked.
- **DNS lookups.** A host name is still resolved; it is the connection that fails.
- **A subprocess.** The block lives in the test process.
- **A connection the application gives up on quietly.** A blocked connection raises an error. If the application catches it, the network is still not reached, but the test is not failed for it. The Anthropic SDK, for one, turns the error into its own `APIConnectionError`, which an application may catch in order to fall back; the OpenAI SDK lets it through unchanged. Only a request that reaches VCR.py and has no recording fails the test whatever the application does, as the next section describes.

### Allowing a local service

A suite that talks to a service on the same machine, such as a database or a stub server, allows loopback with one setting:

```toml
[tool.pytest.ini_options]
addopts = ["--allow-loopback"]
```

`--allow-loopback` lets connections through to `127.0.0.0/8`, `::1` and `localhost`, and to nothing else. Anything listening on loopback is then reachable, a local model server included.

It adds to `pytest-recording`'s own `--allowed-hosts`, and follows its rules: a `block_network(allowed_hosts=...)` mark on a test replaces both for that test, and `allowed_hosts` in `vcr_config` is ignored when either flag is given. `pytest-recording` also has `--allow-private-ips`, which is wider: it allows LAN and container addresses too.

## It fails a test whose request had no recording

In a test marked `vcr`, VCR.py raises an error for a request that matches no unplayed recording. An application often catches that error, as it would a failed model call, and carries on with a fallback. The guard fails the test anyway:

- If the test body passed, the test fails with the report below.
- If the test body failed, it keeps its own error, and the report is printed beside it under `unmatched requests`.
- If the request was sent while fixtures were torn down, the test gets an error at teardown.

The report names the cassette file, the request, the nearest recording by its position in the file, and what differs:

```text
1 request had no recording in tests/cassettes/test_agent/test_plan.yaml, which holds 2.
POST https://api.example.com/v1/messages
  nearest: recording 1 of 2, which differs in query, headers and body
    --- recorded
    +++ this request
    @@ -1,3 +1,3 @@
     {
    -  "prompt": "Count to five."
    +  "prompt": "Count to nine."
     }
Record the request with --record-mode=new_episodes, or record the test again with --record-mode=rewrite.
```

**The report prints no credential.** A URL is printed without its query string, and a difference in the query string or the headers is named and not shown. A difference in the method, the URL's other parts or the body is shown.

Three limits apply:

- **VCR.py's own error is not the guard's report.** When the application does not catch the error, pytest prints it. It contains the URL with its query string, the start of the body when the body is matched on, and the header values when `headers` is matched on. VCR.py's `filter_query_parameters` and `filter_post_data_parameters` do not change that, because they apply to what is recorded and not to this error. A key that a provider takes in the URL or the body therefore appears in the error on a machine that holds the real key. The OpenAI and Anthropic APIs carry their key in a header, which is not printed by default. Replay needs no real key, so CI should hold none.
- **Only the `vcr` mark's cassette is watched.** A cassette opened by calling `vcr.use_cassette` directly is not. This follows `pytest-recording`, which manages the mark's cassette and no other.
- **The report shows the body difference as VCR.py computes it.** The plugin's own matcher, which will name the differing field, is a later sub-issue.

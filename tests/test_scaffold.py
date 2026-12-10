import socket

import pytest


def test_plugin_is_loaded_through_its_entry_point(pytestconfig: pytest.Config) -> None:
    assert pytestconfig.pluginmanager.hasplugin("llm_recording")


def test_network_is_blocked() -> None:
    # 192.0.2.1 is a documentation address (RFC 5737): nothing answers there.
    with pytest.raises(RuntimeError, match="Network is disabled"):
        socket.create_connection(("192.0.2.1", 80), timeout=1)

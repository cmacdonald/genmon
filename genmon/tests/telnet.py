"""TCP connection check (historically called the "telnet" test)."""

from __future__ import annotations

import socket
from typing import Any, Mapping

from .base import (
    TestConfigError,
    TestContext,
    optional_int,
    require_str,
    timeout_for,
)


def test(options: Mapping[str, Any], context: TestContext) -> int:
    """Open a TCP connection to a host and port."""

    hostname = require_str(options, "hostname")
    port = optional_int(options, "port", minimum=1, maximum=65535)
    if port is None:
        raise TestConfigError("missing required option 'port'")
    timeout = timeout_for(options, context)

    try:
        with socket.create_connection((hostname, port), timeout=timeout):
            return 1
    except OSError:
        return 0

"""POP3 check."""

from __future__ import annotations

import poplib
from typing import Any, Mapping

from .base import (
    TestConfigError,
    TestContext,
    optional_int,
    require_str,
    timeout_for,
)


def test(options: Mapping[str, Any], context: TestContext) -> int:
    """Connect to a POP3 server, optionally logging in."""

    hostname = require_str(options, "hostname")
    port = optional_int(options, "port", 110, minimum=1, maximum=65535)
    timeout = timeout_for(options, context)

    mode = str(options.get("success", "connect")).strip().lower()
    if mode not in ("connect", "login"):
        raise TestConfigError(
            "pop3 option 'success' must be 'connect' or 'login'"
        )

    username = None
    password = None
    if mode == "login":
        username = require_str(options, "username")
        if "password" not in options:
            raise TestConfigError("missing required option 'password'")
        password = str(options.get("password") or "")

    try:
        client = poplib.POP3(hostname, port, timeout=timeout)
    except (OSError, poplib.error_proto):
        return 0

    try:
        if mode == "login":
            try:
                client.user(username)
                client.pass_(password)
            except (OSError, poplib.error_proto):
                return 0
        return 1
    finally:
        try:
            client.quit()
        except Exception:
            try:
                client.close()
            except Exception:
                pass

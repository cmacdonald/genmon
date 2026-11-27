"""FTP check."""

from __future__ import annotations

import ftplib
import re
from typing import Any, Mapping

from .base import (
    TestContext,
    optional_int,
    require_str,
    timeout_for,
)


def test(options: Mapping[str, Any], context: TestContext) -> int:
    """Connect to an FTP server, optionally logging in and listing paths."""

    hostname = require_str(options, "hostname")
    port = optional_int(options, "port", 21, minimum=1, maximum=65535)
    timeout = timeout_for(options, context)

    client = ftplib.FTP()
    try:
        try:
            client.connect(hostname, port, timeout=timeout)
        except ftplib.all_errors:
            return 0

        # The original Perl module only logged in (and only checked the
        # "exists" paths) when both a username and a password were supplied.
        if "username" in options and "password" in options:
            username = str(options.get("username") or "")
            password = str(options.get("password") or "")
            try:
                client.login(username, password)
            except ftplib.all_errors:
                return 0

            exists_keys = sorted(
                key
                for key in options
                if re.search(r"exists", str(key), re.IGNORECASE)
            )
            for key in exists_keys:
                path = str(options[key])
                try:
                    client.retrlines("LIST %s" % path, lambda _line: None)
                except ftplib.all_errors:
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

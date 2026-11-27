"""SMTP check."""

from __future__ import annotations

import re
import smtplib
from typing import Any, Mapping, Optional

from .base import (
    TestConfigError,
    TestContext,
    optional_int,
    require_str,
    timeout_for,
)


def _decode(value: Any) -> str:
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    return str(value)


def _banner_domain(message: Any) -> Optional[str]:
    """Extract the server's announced domain from its 220 greeting.

    Net::SMTP's ``domain`` method returns the first token of the greeting
    after the status code, so do the same here.
    """

    text = _decode(message).strip()
    if not text:
        return None
    first_line = text.splitlines()[0]
    first_line = re.sub(r"^\s*\d+[ -]?", "", first_line)
    parts = first_line.split()
    if not parts:
        return None
    return parts[0].rstrip(".")


def test(options: Mapping[str, Any], context: TestContext) -> int:
    """Connect to an SMTP server, optionally checking its banner domain."""

    hostname = require_str(options, "hostname")
    port = optional_int(options, "port", 25, minimum=1, maximum=65535)
    timeout = timeout_for(options, context)

    mode = str(options.get("success", "connect")).strip().lower()
    if mode not in ("connect", "domain"):
        raise TestConfigError(
            "smtp option 'success' must be 'connect' or 'domain'"
        )

    expected_domain = None
    if mode == "domain":
        expected_domain = require_str(options, "domain").lower().rstrip(".")

    client = smtplib.SMTP(timeout=timeout)
    try:
        try:
            code, message = client.connect(hostname, port)
        except (OSError, smtplib.SMTPException):
            return 0
        if code != 220:
            return 0

        domain = _banner_domain(message)

        # Net::SMTP sends EHLO (falling back to HELO) while connecting.
        try:
            code, _reply = client.ehlo()
            if code >= 400:
                code, _reply = client.helo()
                if code >= 400:
                    return 0
        except (OSError, smtplib.SMTPException):
            return 0

        if mode == "connect":
            return 1

        return 1 if domain and domain.lower() == expected_domain else 0
    finally:
        try:
            client.quit()
        except Exception:
            try:
                client.close()
            except Exception:
                pass

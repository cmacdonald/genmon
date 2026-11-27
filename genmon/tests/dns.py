"""DNS check.

The original Perl module used Net::DNS so that specific nameservers could be
queried.  This port uses dnspython for the same reason.  dnspython is
imported lazily so that the rest of Genmon still works without it.
"""

from __future__ import annotations

import re
import socket
from typing import Any, List, Mapping

from .base import TestConfigError, TestContext, require_str, timeout_for


def _nameservers(options: Mapping[str, Any]) -> List[str]:
    pairs = []
    for key, value in options.items():
        if re.search(r"nameserver\d*", str(key), re.IGNORECASE):
            text = str(value).strip()
            if text:
                pairs.append((str(key), text))
    pairs.sort(key=lambda item: item[0])

    nameservers = []
    for _key, value in pairs:
        try:
            nameservers.append(socket.gethostbyname(value))
        except OSError:
            # Let dnspython report the problem if it cannot use the value.
            nameservers.append(value)
    return nameservers


def _resolver(nameservers: List[str], timeout: float) -> Any:
    try:
        import dns.resolver
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise TestConfigError(
            "dnspython is required for dns tests (pip install dnspython)"
        ) from exc

    resolver = dns.resolver.Resolver(configure=not nameservers)
    if nameservers:
        resolver.nameservers = nameservers
    resolver.timeout = timeout
    resolver.lifetime = timeout
    return resolver


def test(options: Mapping[str, Any], context: TestContext) -> int:
    """Query a DNS server and optionally verify an A record's address."""

    mode = str(options.get("success", "connect")).strip().lower()
    if mode not in ("connect", "a-match"):
        raise TestConfigError(
            "dns option 'success' must be 'connect' or 'A-match'"
        )

    timeout = timeout_for(options, context)
    resolver = _resolver(_nameservers(options), timeout)

    try:
        import dns.exception
        import dns.resolver
    except ImportError as exc:  # pragma: no cover - depends on environment
        raise TestConfigError(
            "dnspython is required for dns tests (pip install dnspython)"
        ) from exc

    if mode == "connect":
        try:
            resolver.resolve("www.google.com", "A")
        except dns.resolver.NXDOMAIN:
            return 0
        except dns.resolver.NoAnswer:
            # The server answered, it simply had no A record.
            return 1
        except (dns.exception.DNSException, OSError):
            return 0
        return 1

    hostname = require_str(options, "hostname")
    ip = require_str(options, "ip")

    try:
        answer = resolver.resolve(hostname, "A")
    except (dns.exception.DNSException, OSError):
        return 0

    for record in answer:
        address = getattr(record, "address", None) or str(record)
        if str(address) == ip:
            return 1
    return 0

"""Registry of available checks."""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Mapping, Optional

from .base import TestConfigError, TestContext
from . import dns, ftp, http, loadavg, ping, pop3, smtp, telnet

TestFunction = Callable[[Mapping[str, Any], TestContext], int]

REGISTRY: Dict[str, TestFunction] = {
    "dns": dns.test,
    "ftp": ftp.test,
    "http": http.test,
    "loadavg": loadavg.test,
    "ping": ping.test,
    "pop3": pop3.test,
    "smtp": smtp.test,
    "telnet": telnet.test,
}


def get_test(test_type: str) -> Optional[TestFunction]:
    """Return the check function for a type, or None if it is unknown."""

    return REGISTRY.get(test_type.lower())


def available_types() -> List[str]:
    """Return the supported test type names in sorted order."""

    return sorted(REGISTRY)


__all__ = [
    "REGISTRY",
    "TestConfigError",
    "TestContext",
    "TestFunction",
    "available_types",
    "get_test",
]

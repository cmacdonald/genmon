"""ICMP ping check."""

from __future__ import annotations

import math
import platform
import subprocess
from typing import Any, List, Mapping

from .base import TestContext, require_str, timeout_for


def _ping_command(hostname: str, timeout: float) -> List[str]:
    system = platform.system().lower()

    if system == "windows":
        return [
            "ping",
            "-n",
            "1",
            "-w",
            str(max(1, int(timeout * 1000))),
            hostname,
        ]

    if system in ("darwin", "freebsd", "openbsd", "netbsd"):
        # On the BSDs -W is in milliseconds and -t is the overall timeout
        # in seconds.
        return [
            "ping",
            "-c",
            "1",
            "-W",
            str(max(1, int(timeout * 1000))),
            "-t",
            str(max(1, int(math.ceil(timeout)))),
            hostname,
        ]

    # Linux and most other Unix systems use seconds for -W.
    return [
        "ping",
        "-c",
        "1",
        "-W",
        str(max(1, int(math.ceil(timeout)))),
        hostname,
    ]


def test(options: Mapping[str, Any], context: TestContext) -> int:
    """Ping a host once using the platform's ping command."""

    hostname = require_str(options, "hostname")
    timeout = timeout_for(options, context)

    command = _ping_command(hostname, timeout)
    try:
        completed = subprocess.run(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=timeout + 5,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return 0

    return 1 if completed.returncode == 0 else 0

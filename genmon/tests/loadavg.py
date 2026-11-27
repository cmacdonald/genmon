"""System load average check."""

from __future__ import annotations

import os
from typing import Any, Mapping

from .base import (
    TestConfigError,
    TestContext,
    optional_int,
    require_float,
)


def test(options: Mapping[str, Any], context: TestContext) -> int:
    """Compare a load average against yellow and red thresholds."""

    red = require_float(options, "red")
    yellow = require_float(options, "yellow")
    index = optional_int(options, "load", 1, minimum=0, maximum=2)
    if index is None:
        raise TestConfigError("option 'load' must be 0, 1 or 2")

    try:
        loads = os.getloadavg()
    except (OSError, AttributeError):
        # Match the original behaviour when the load cannot be determined.
        loads = (0.0, 0.0, 0.0)

    load = loads[index]

    if load >= red:
        return 0
    if load >= yellow:
        return -1
    return 1

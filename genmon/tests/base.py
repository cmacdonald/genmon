"""Shared helpers for the individual checks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Optional


class TestConfigError(Exception):
    """Raised when a test's configuration is missing or invalid.

    The runner catches this exception, logs it, and records the test as
    down (0) so that one bad test does not stop the rest of the run.
    """


@dataclass(frozen=True)
class TestContext:
    """Global settings made available to every check."""

    timeout: float = 10.0
    proxy: Optional[str] = None


def require_str(options: Mapping[str, Any], key: str) -> str:
    """Return a non-empty string option, or raise TestConfigError."""

    value = options.get(key)
    if value is None:
        raise TestConfigError("missing required option %r" % key)
    text = str(value).strip()
    if not text:
        raise TestConfigError("option %r must not be empty" % key)
    return text


def optional_int(
    options: Mapping[str, Any],
    key: str,
    default: Optional[int] = None,
    minimum: Optional[int] = None,
    maximum: Optional[int] = None,
) -> Optional[int]:
    """Read an integer option with optional bounds checking."""

    if key not in options or options[key] is None:
        value = default
    else:
        try:
            value = int(options[key])
        except (TypeError, ValueError):
            raise TestConfigError("option %r must be an integer" % key)

    if value is not None:
        if minimum is not None and value < minimum:
            raise TestConfigError(
                "option %r must be at least %d" % (key, minimum)
            )
        if maximum is not None and value > maximum:
            raise TestConfigError(
                "option %r must be at most %d" % (key, maximum)
            )
    return value


def optional_float(
    options: Mapping[str, Any],
    key: str,
    default: Optional[float] = None,
) -> Optional[float]:
    """Read a floating-point option."""

    if key not in options or options[key] is None:
        return default
    try:
        return float(options[key])
    except (TypeError, ValueError):
        raise TestConfigError("option %r must be a number" % key)


def require_float(options: Mapping[str, Any], key: str) -> float:
    """Read a required floating-point option."""

    value = optional_float(options, key)
    if value is None:
        raise TestConfigError("missing required option %r" % key)
    return value


def timeout_for(options: Mapping[str, Any], context: TestContext) -> float:
    """Return the per-test timeout, falling back to the global timeout."""

    raw = options.get("timeout", context.timeout)
    try:
        timeout = float(raw)
    except (TypeError, ValueError):
        raise TestConfigError("option 'timeout' must be a number")
    if timeout <= 0:
        raise TestConfigError("option 'timeout' must be greater than zero")
    return timeout

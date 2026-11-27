"""Run configured checks, update logs, and render graphs."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import List, Optional

from .config import Config
from .graph import pillow_available, render_image
from .logstore import Entry, append_entry
from .tests import get_test
from .tests.base import TestConfigError, TestContext

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class TestResult:
    name: str
    type: str
    value: int
    error: Optional[str] = None


def _normalize(value: object) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return 0
    if number > 0:
        return 1
    if number < 0:
        return -1
    return 0


def run(
    config: Config,
    *,
    only: Optional[str] = None,
    verbose: bool = False,
    make_images: bool = True,
    now: Optional[int] = None,
) -> List[TestResult]:
    """Run all tests (or one named test) and return their results."""

    if now is None:
        now = int(time.time())
    else:
        now = int(now)

    if make_images and not pillow_available():
        LOGGER.warning("Pillow is not installed; skipping image generation")
        make_images = False

    context = TestContext(
        timeout=config.settings.timeout,
        proxy=config.settings.proxy,
    )
    results: List[TestResult] = []

    for name in sorted(config.tests):
        if only is not None and name != only:
            continue

        spec = config.tests[name]
        error = None
        function = get_test(spec.type)

        if function is None:
            error = "unknown test type %r" % spec.type
            LOGGER.warning("%s: %s", name, error)
            value = 0
        else:
            try:
                value = _normalize(function(spec.options, context))
            except TestConfigError as exc:
                error = str(exc)
                LOGGER.warning("%s (%s): %s", name, spec.type, exc)
                value = 0
            except Exception as exc:
                error = "%s: %s" % (type(exc).__name__, exc)
                LOGGER.warning("%s (%s) failed: %s", name, spec.type, exc)
                LOGGER.debug("test %s failed", name, exc_info=True)
                value = 0

        if verbose or only is not None:
            print("%s : %d" % (name, value))

        entry = Entry(timestamp=now, value=value)
        entries = [entry]
        try:
            entries = append_entry(
                config.settings.data_dir / ("%s.log" % name),
                entry,
                now=now,
                retention_seconds=config.settings.retention_seconds,
            )
        except Exception as exc:
            LOGGER.warning("%s: could not update log: %s", name, exc)
            LOGGER.debug("log update for %s failed", name, exc_info=True)

        if make_images:
            try:
                render_image(
                    config.settings.image_dir / ("%s.png" % name),
                    entries,
                    now=now,
                    width=config.graph.width,
                    height=config.graph.height,
                    minutes_per_pixel=config.graph.minutes_per_pixel,
                )
            except Exception as exc:
                LOGGER.warning("%s: could not create image: %s", name, exc)
                LOGGER.debug("image generation for %s failed", name, exc_info=True)

        results.append(
            TestResult(name=name, type=spec.type, value=value, error=error)
        )

    return results

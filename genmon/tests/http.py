"""HTTP/HTTPS check."""

from __future__ import annotations

import re
import urllib.error
import urllib.request
from typing import Any, Mapping

from .base import TestConfigError, TestContext, require_str, timeout_for

USER_AGENT = "genmon/0.2"


def test(options: Mapping[str, Any], context: TestContext) -> int:
    """Check that a URL responds, optionally matching a regular expression."""

    url = require_str(options, "url")
    mode = str(options.get("success", "connect")).strip().lower()
    if mode not in ("connect", "match"):
        raise TestConfigError(
            "http option 'success' must be 'connect' or 'match'"
        )

    regex = None
    if mode == "match":
        pattern = options.get("match")
        if pattern is None or str(pattern) == "":
            raise TestConfigError(
                "http success='match' requires a 'match' option"
            )
        try:
            regex = re.compile(str(pattern), re.IGNORECASE)
        except re.error as exc:
            raise TestConfigError(
                "invalid 'match' regular expression: %s" % exc
            ) from exc

    timeout = timeout_for(options, context)

    if context.proxy:
        opener = urllib.request.build_opener(
            urllib.request.ProxyHandler(
                {"http": context.proxy, "https": context.proxy}
            )
        )
    else:
        # build_opener() installs the default ProxyHandler, which honours
        # the usual http_proxy / https_proxy environment variables.
        opener = urllib.request.build_opener()

    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})

    try:
        with opener.open(request, timeout=timeout) as response:
            status = int(getattr(response, "status", 200))
            body = response.read()
            charset = response.headers.get_content_charset() or "utf-8"
    except (urllib.error.HTTPError, urllib.error.URLError, OSError, ValueError):
        return 0

    if not 200 <= status < 300:
        return 0

    if regex is not None:
        try:
            text = body.decode(charset, errors="replace")
        except LookupError:
            text = body.decode("utf-8", errors="replace")
        if regex.search(text) is None:
            return 0

    return 1

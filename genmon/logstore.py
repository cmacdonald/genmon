"""Per-test history logs.

The on-disk format is deliberately the same as the Perl version::

    timestamp:value
    timestamp:value

The newest entry is written first.  Files are replaced atomically so a web
server never sees a half-written log.
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import List


@dataclass(frozen=True)
class Entry:
    timestamp: int
    value: int


def read_entries(path: Path) -> List[Entry]:
    """Read valid entries from a log, ignoring malformed lines."""

    try:
        with path.open("r", encoding="utf-8", errors="replace") as handle:
            lines = handle.readlines()
    except FileNotFoundError:
        return []

    entries: List[Entry] = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        timestamp_text, separator, value_text = line.partition(":")
        if not separator:
            continue
        try:
            timestamp = int(timestamp_text)
            value = int(value_text)
        except ValueError:
            continue
        entries.append(Entry(timestamp=timestamp, value=value))
    return entries


def _write_entries(path: Path, entries: List[Entry]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=path.name + ".", suffix=".tmp", dir=str(path.parent)
    )
    try:
        with os.fdopen(
            descriptor, "w", encoding="utf-8", newline="\n"
        ) as handle:
            for entry in entries:
                handle.write("%d:%d\n" % (entry.timestamp, entry.value))
        os.replace(temporary_name, path)
    except BaseException:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise


def append_entry(
    path: Path,
    entry: Entry,
    *,
    now: int,
    retention_seconds: int,
) -> List[Entry]:
    """Prepend an entry, prune old entries, and return the new history."""

    cutoff = int(now) - int(retention_seconds)
    kept = [old for old in read_entries(path) if old.timestamp >= cutoff]
    entries = [entry] + kept
    _write_entries(path, entries)
    return entries

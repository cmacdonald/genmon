"""JSON configuration loading and validation."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Mapping, Optional

DEFAULT_TIMEOUT = 10.0
DEFAULT_WIDTH = 500
DEFAULT_HEIGHT = 60
DEFAULT_MINUTES_PER_PIXEL = 3.0

NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
TYPE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")

TOP_LEVEL_KEYS = {"settings", "graph", "tests"}


class ConfigError(Exception):
    """Raised when the configuration file is missing or invalid."""


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    image_dir: Path
    proxy: Optional[str]
    timeout: float
    retention_seconds: int


@dataclass(frozen=True)
class GraphSettings:
    width: int = int(DEFAULT_WIDTH)
    height: int = int(DEFAULT_HEIGHT)
    minutes_per_pixel: float = DEFAULT_MINUTES_PER_PIXEL


@dataclass(frozen=True)
class TestSpec:
    name: str
    type: str
    options: Mapping[str, Any]


@dataclass(frozen=True)
class Config:
    path: Path
    settings: Settings
    graph: GraphSettings
    tests: Mapping[str, TestSpec]


def _resolve_path(base: Path, value: Any, field: str) -> Path:
    if not isinstance(value, (str, Path)) or not str(value).strip():
        raise ConfigError("%s must be a non-empty path" % field)
    path = Path(str(value)).expanduser()
    if not path.is_absolute():
        path = base / path
    return path.resolve()


def _positive_float(value: Any, field: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ConfigError("%s must be a number" % field)
    if number <= 0:
        raise ConfigError("%s must be greater than zero" % field)
    return number


def _positive_int(value: Any, field: str, minimum: int = 1) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ConfigError("%s must be an integer" % field)
    if number < minimum:
        raise ConfigError("%s must be at least %d" % (field, minimum))
    return number


def _parse_graph(raw: Any) -> GraphSettings:
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ConfigError("'graph' must be an object")

    width = _positive_int(raw.get("width", DEFAULT_WIDTH), "graph.width", 1)
    height = _positive_int(raw.get("height", DEFAULT_HEIGHT), "graph.height", 20)
    minutes_per_pixel = _positive_float(
        raw.get("minutes_per_pixel", DEFAULT_MINUTES_PER_PIXEL),
        "graph.minutes_per_pixel",
    )
    return GraphSettings(
        width=width,
        height=height,
        minutes_per_pixel=minutes_per_pixel,
    )


def _parse_settings(
    raw: Any,
    base: Path,
    graph: GraphSettings,
    data_dir_override: Optional[Path],
    image_dir_override: Optional[Path],
) -> Settings:
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ConfigError("'settings' must be an object")

    data_dir = data_dir_override
    if data_dir is None:
        data_dir = _resolve_path(
            base, raw.get("data_dir", "data"), "settings.data_dir"
        )
    else:
        data_dir = _resolve_path(base, data_dir, "settings.data_dir")

    image_dir = image_dir_override
    if image_dir is None:
        image_dir = _resolve_path(
            base, raw.get("image_dir", "images"), "settings.image_dir"
        )
    else:
        image_dir = _resolve_path(base, image_dir, "settings.image_dir")

    proxy = raw.get("proxy")
    if proxy is not None and not str(proxy).strip():
        proxy = None
    elif proxy is not None:
        proxy = str(proxy).strip()

    timeout = _positive_float(
        raw.get("timeout", DEFAULT_TIMEOUT), "settings.timeout"
    )

    if "retention_seconds" in raw:
        retention_seconds = _positive_int(
            raw["retention_seconds"], "settings.retention_seconds", 1
        )
    else:
        # Keep enough history to fill the graph.  The original program used
        # exactly one day plus one hour, which is 500 * 3 * 60 seconds.
        retention_seconds = max(
            1, int(round(graph.width * graph.minutes_per_pixel * 60))
        )

    return Settings(
        data_dir=data_dir,
        image_dir=image_dir,
        proxy=proxy,
        timeout=timeout,
        retention_seconds=retention_seconds,
    )


def _parse_test(name: str, raw: Any) -> TestSpec:
    if not isinstance(name, str) or not NAME_RE.match(name):
        raise ConfigError(
            "invalid test name %r: use letters, digits, '.', '_' and '-'"
            % (name,)
        )
    if not isinstance(raw, dict):
        raise ConfigError("test %r must be an object" % name)

    test_type = raw.get("type")
    if test_type is None or not str(test_type).strip():
        raise ConfigError("test %r is missing a 'type'" % name)
    test_type = str(test_type).strip()
    if not TYPE_RE.match(test_type):
        raise ConfigError("test %r has an invalid type %r" % (name, test_type))
    test_type = test_type.lower()

    nested = raw.get("options")
    if nested is not None and not isinstance(nested, dict):
        raise ConfigError("test %r: 'options' must be an object" % name)

    options: Dict[str, Any] = {}
    for key, value in raw.items():
        if key in ("type", "options", "name"):
            continue
        options[str(key)] = value

    if nested:
        for key, value in nested.items():
            key = str(key)
            if key in options:
                raise ConfigError(
                    "test %r defines option %r both inline and in 'options'"
                    % (name, key)
                )
            options[key] = value

    if "name" in raw and str(raw["name"]) != name:
        raise ConfigError(
            "test %r has a conflicting 'name' value %r"
            % (name, raw["name"])
        )

    return TestSpec(name=name, type=test_type, options=options)


def load_config(
    path: Any,
    *,
    data_dir: Optional[Path] = None,
    image_dir: Optional[Path] = None,
) -> Config:
    """Load and validate a JSON configuration file."""

    config_path = Path(path).expanduser()
    try:
        config_path = config_path.resolve()
    except OSError as exc:
        raise ConfigError("cannot resolve %s: %s" % (config_path, exc))

    try:
        text = config_path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ConfigError("configuration file not found: %s" % config_path)
    except OSError as exc:
        raise ConfigError("cannot read %s: %s" % (config_path, exc))

    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ConfigError(
            "%s:%d:%d: invalid JSON: %s"
            % (config_path, exc.lineno, exc.colno, exc.msg)
        )

    if not isinstance(raw, dict):
        raise ConfigError("the configuration root must be an object")

    unknown = sorted(set(raw) - TOP_LEVEL_KEYS)
    if unknown:
        raise ConfigError(
            "unknown top-level key(s): %s" % ", ".join(repr(k) for k in unknown)
        )

    if "tests" not in raw:
        raise ConfigError("missing required top-level 'tests' object")
    tests_raw = raw["tests"]
    if not isinstance(tests_raw, dict):
        raise ConfigError("'tests' must be an object keyed by test name")

    base = config_path.parent
    graph = _parse_graph(raw.get("graph"))
    settings = _parse_settings(
        raw.get("settings"), base, graph, data_dir, image_dir
    )

    tests: Dict[str, TestSpec] = {}
    for name, spec_raw in tests_raw.items():
        tests[name] = _parse_test(name, spec_raw)

    return Config(
        path=config_path,
        settings=settings,
        graph=graph,
        tests=tests,
    )


def config_from_dict(
    raw: Mapping[str, Any],
    *,
    path: Optional[Path] = None,
    data_dir: Optional[Path] = None,
    image_dir: Optional[Path] = None,
) -> Config:
    """Build a Config from an already-parsed dictionary.

    This is mainly useful for tests and for embedding Genmon in another
    program.
    """

    base = Path(path).parent if path is not None else Path.cwd()
    config_path = Path(path) if path is not None else (base / "config.json")

    unknown = sorted(set(raw) - TOP_LEVEL_KEYS)
    if unknown:
        raise ConfigError(
            "unknown top-level key(s): %s" % ", ".join(repr(k) for k in unknown)
        )

    if "tests" not in raw:
        raise ConfigError("missing required top-level 'tests' object")
    tests_raw = raw["tests"]
    if not isinstance(tests_raw, dict):
        raise ConfigError("'tests' must be an object keyed by test name")

    graph = _parse_graph(raw.get("graph"))
    settings = _parse_settings(
        raw.get("settings"), base, graph, data_dir, image_dir
    )
    tests = {
        name: _parse_test(name, spec_raw)
        for name, spec_raw in tests_raw.items()
    }
    return Config(
        path=config_path,
        settings=settings,
        graph=graph,
        tests=tests,
    )

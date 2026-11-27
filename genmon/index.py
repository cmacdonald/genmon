"""Generate a static HTML index page for the configured tests."""

from __future__ import annotations

import argparse
import html
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Optional, Sequence, Tuple
from urllib.parse import quote

from . import __version__
from .config import Config, ConfigError, TestSpec, load_config
from .logstore import Entry, read_entries

STATUS_LABELS = {
    1: ("OK", "ok"),
    -1: ("Slow", "slow"),
    0: ("Down", "down"),
}
UNKNOWN_STATUS = ("No data", "unknown")


def _relative_url(target: Path, base: Path) -> str:
    """Return a browser-friendly relative URL for a local file."""

    try:
        relative = os.path.relpath(str(target), str(base))
    except ValueError:
        # Different drives on Windows.
        return target.as_uri()
    return quote(Path(relative).as_posix(), safe="/")


def _target(spec: TestSpec) -> str:
    options = spec.options

    if "url" in options:
        return str(options["url"])

    if spec.type == "dns":
        hostname = options.get("hostname")
        nameserver = options.get("nameserver1") or options.get("nameserver2")
        if hostname and nameserver:
            return "%s via %s" % (hostname, nameserver)
        if hostname:
            return str(hostname)
        return "DNS"

    hostname = options.get("hostname")
    if hostname:
        port = options.get("port")
        if port is not None:
            return "%s:%s" % (hostname, port)
        return str(hostname)

    if spec.type == "loadavg":
        return "local system"

    return ""


def _last_entry(path: Path) -> Optional[Entry]:
    try:
        entries = read_entries(path)
    except OSError:
        return None
    return entries[0] if entries else None


def _status(entry: Optional[Entry]) -> Tuple[str, str]:
    if entry is None:
        return UNKNOWN_STATUS
    return STATUS_LABELS.get(entry.value, ("Unknown", "unknown"))


def _last_check(entry: Optional[Entry]) -> str:
    if entry is None:
        return "No check recorded yet"
    return datetime.fromtimestamp(entry.timestamp).strftime("%Y-%m-%d %H:%M:%S")


def _card(
    spec: TestSpec,
    config: Config,
    output_dir: Path,
) -> str:
    image_path = config.settings.image_dir / ("%s.png" % spec.name)
    log_path = config.settings.data_dir / ("%s.log" % spec.name)
    entry = _last_entry(log_path)
    label, css_class = _status(entry)

    name = html.escape(spec.name)
    test_type = html.escape(spec.type)
    target = html.escape(_target(spec))
    last_check = html.escape(_last_check(entry))

    if image_path.is_file():
        image_url = html.escape(
            _relative_url(image_path, output_dir), quote=True
        )
        image_html = (
            '<a href="%s"><img src="%s" alt="%s history graph" '
            'width="%d" height="%d" loading="lazy"></a>'
            % (
                image_url,
                image_url,
                name,
                config.graph.width,
                config.graph.height,
            )
        )
    else:
        image_html = '<div class="missing">No graph yet</div>'

    target_html = (
        '<p class="target">%s</p>' % target if target else ""
    )

    return """\
      <article class="card">
        <div class="card-heading">
          <h2>%s</h2>
          <span class="badge %s">%s</span>
        </div>
        <p class="meta">%s</p>
        %s
        %s
        <p class="last">Last check: %s</p>
      </article>
""" % (
        name,
        css_class,
        html.escape(label),
        test_type,
        target_html,
        image_html,
        last_check,
    )


def render_html(config: Config, output_dir: Path, title: str) -> str:
    """Build the HTML document for a config."""

    cards = "".join(
        _card(config.tests[name], config, output_dir)
        for name in sorted(config.tests)
    )
    if not cards:
        cards = '<p class="empty">No tests are configured.</p>'

    generated = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return """\
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>%s</title>
  <style>
    :root {
      color-scheme: light;
      --bg: #f4f6f8;
      --card: #ffffff;
      --text: #1f2933;
      --muted: #66727f;
      --border: #d9e0e7;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      padding: 2rem 1.25rem 3rem;
      background: var(--bg);
      color: var(--text);
      font: 16px/1.5 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto,
            Helvetica, Arial, sans-serif;
    }
    header, main { max-width: 1180px; margin: 0 auto; }
    h1 { margin: 0 0 0.25rem; font-size: 1.7rem; }
    .generated { margin: 0 0 1.5rem; color: var(--muted); }
    .grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(520px, 1fr));
      gap: 1rem;
    }
    .card {
      background: var(--card);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 1rem 1.1rem 0.9rem;
      box-shadow: 0 1px 2px rgba(16, 24, 40, 0.04);
    }
    .card-heading {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 0.75rem;
    }
    h2 {
      margin: 0;
      font-size: 1rem;
      font-weight: 650;
      overflow-wrap: anywhere;
    }
    .meta, .target, .last {
      margin: 0.2rem 0 0;
      color: var(--muted);
      font-size: 0.82rem;
    }
    .target { overflow-wrap: anywhere; }
    .card img {
      display: block;
      width: auto;
      max-width: 100%%;
      height: auto;
      margin: 0.75rem 0 0.5rem;
      border: 1px solid var(--border);
      border-radius: 4px;
      image-rendering: pixelated;
      background: #fff;
    }
    .missing {
      margin: 0.75rem 0 0.5rem;
      padding: 1.5rem 1rem;
      border: 1px dashed var(--border);
      border-radius: 4px;
      color: var(--muted);
      text-align: center;
      font-size: 0.85rem;
    }
    .badge {
      flex: 0 0 auto;
      padding: 0.15rem 0.55rem;
      border-radius: 999px;
      font-size: 0.75rem;
      font-weight: 650;
    }
    .badge.ok { background: #e6f4ea; color: #0a7d32; }
    .badge.slow { background: #fff4cc; color: #7a5b00; }
    .badge.down { background: #fde8eb; color: #b00020; }
    .badge.unknown { background: #eef1f4; color: #5b6672; }
    .empty { color: var(--muted); }
    @media (max-width: 620px) {
      body { padding: 1.25rem 0.8rem 2rem; }
      .grid { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <header>
    <h1>%s</h1>
    <p class="generated">Generated %s</p>
  </header>
  <main class="grid">
%s  </main>
</body>
</html>
""" % (
        html.escape(title),
        html.escape(title),
        html.escape(generated),
        cards,
    )


def _write_atomic(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=path.name + ".", suffix=".tmp", dir=str(path.parent)
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
        os.replace(temporary_name, path)
    except BaseException:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise


def generate_index(
    config: Config,
    output: Optional[Path] = None,
    *,
    title: str = "Genmon status",
) -> Path:
    """Write the HTML index and return its path."""

    if output is None:
        output = config.settings.image_dir / "index.html"
    output = Path(output).expanduser()
    if not output.is_absolute():
        output = Path.cwd() / output
    output = output.resolve()

    content = render_html(config, output.parent, title)
    _write_atomic(output, content)
    return output


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="genmon-index",
        description=(
            "Generate a static HTML page showing the Genmon graphs for a "
            "JSON configuration."
        ),
    )
    parser.add_argument(
        "-c",
        "--config",
        type=Path,
        default=Path("config.json"),
        help="JSON configuration file (default: config.json)",
    )
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="output HTML file (default: <image_dir>/index.html)",
    )
    parser.add_argument(
        "-t",
        "--title",
        default="Genmon status",
        help="page title (default: Genmon status)",
    )
    parser.add_argument(
        "--version",
        action="version",
        version="%(prog)s " + __version__,
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        config = load_config(args.config)
    except ConfigError as exc:
        print("genmon-index: %s" % exc, file=sys.stderr)
        return 2

    try:
        output = generate_index(config, args.output, title=args.title)
    except OSError as exc:
        print("genmon-index: cannot write index: %s" % exc, file=sys.stderr)
        return 2

    print("wrote %s" % output)
    return 0

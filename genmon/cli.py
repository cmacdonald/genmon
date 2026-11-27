"""Command-line entry point."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Optional, Sequence

from . import __version__
from .config import ConfigError, load_config
from .runner import run


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="genmon",
        description=(
            "Run network service checks, append results to per-test logs, "
            "and render PNG history graphs."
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
        "--only",
        metavar="NAME",
        help="run only the named test and print its result",
    )
    parser.add_argument(
        "-v",
        "--verbose",
        action="store_true",
        help="print each test result",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="show debug messages and tracebacks",
    )
    parser.add_argument(
        "--no-images",
        action="store_true",
        help="do not write PNG graphs",
    )
    parser.add_argument(
        "--data-dir",
        type=Path,
        help="override settings.data_dir (relative to the config file)",
    )
    parser.add_argument(
        "--image-dir",
        type=Path,
        help="override settings.image_dir (relative to the config file)",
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

    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.WARNING,
        format="%(levelname)s: %(message)s",
    )

    try:
        config = load_config(
            args.config,
            data_dir=args.data_dir,
            image_dir=args.image_dir,
        )
    except ConfigError as exc:
        print("genmon: %s" % exc, file=sys.stderr)
        return 2

    if args.only is not None and args.only not in config.tests:
        print("genmon: unknown test %r" % args.only, file=sys.stderr)
        if config.tests:
            print(
                "available tests: %s" % ", ".join(sorted(config.tests)),
                file=sys.stderr,
            )
        return 2

    run(
        config,
        only=args.only,
        verbose=args.verbose,
        make_images=not args.no_images,
    )
    return 0

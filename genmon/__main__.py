"""Allow ``python -m genmon`` to behave like the ``genmon`` command."""

from .cli import main

if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

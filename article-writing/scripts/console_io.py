#!/usr/bin/env python3
"""Keep CLI output usable on consoles with limited character encodings."""

from __future__ import annotations

import sys


def configure_standard_streams() -> None:
    """Escape unsupported characters instead of crashing while printing them."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(errors="backslashreplace")

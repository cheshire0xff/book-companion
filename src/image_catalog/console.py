"""The light command-line helpers every command shares, kept apart from image_catalog.cli
so that commands without images, such as book-search, don't load the image pipeline."""

from __future__ import annotations

import argparse
import sys

FORMATTER = argparse.RawDescriptionHelpFormatter


def utf8_streams() -> None:
    """Print UTF-8 whatever the console's code page, replacing what cannot be encoded."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

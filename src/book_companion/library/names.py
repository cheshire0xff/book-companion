"""Library check: folder names are readable, lowercase, hyphen-separated slugs."""

from __future__ import annotations

from pathlib import Path

from book_companion.core.layout import volume_slug
from book_companion.library.findings import IMAGE_RULES, Finding
from image_catalog import check


def check_slug(folder: Path, *, volume: bool = False) -> list[Finding]:
    """A folder named other than a slug; for a volume, the name after its number prefix."""
    return check.check_slug(folder, IMAGE_RULES, volume_slug(folder) if volume else None)

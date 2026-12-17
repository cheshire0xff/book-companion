"""The library's layout: the folder and file names the tools and skills agree on.

plugins/book-companion/skills/book-companion/library.md describes the same layout for agents.
The names every image catalogue shares (pics/, _incoming/, _rejected/, favorite.txt, the
sidecars' suffix and slugs) come from image_catalog.layout.
"""

from __future__ import annotations

import re
from pathlib import Path

from image_catalog.layout import DESCRIPTION_FILE as DESCRIPTION_FILE
from image_catalog.layout import FAVORITE_FILE as FAVORITE_FILE
from image_catalog.layout import IMAGE_SUFFIXES as IMAGE_SUFFIXES
from image_catalog.layout import INCOMING as INCOMING
from image_catalog.layout import INCOMING_IMAGES as INCOMING_IMAGES
from image_catalog.layout import PICS as PICS
from image_catalog.layout import PROMPT_SUFFIX as PROMPT_SUFFIX
from image_catalog.layout import REJECTED as REJECTED
from image_catalog.layout import REJECTED_PROMPT as REJECTED_PROMPT
from image_catalog.layout import SLUG as SLUG
from image_catalog.layout import slugify as slugify
from image_catalog.layout import subdirs as subdirs

BOOKS = "books"  # in the library root: books/<author>/<series>/ and books/<author>/standalone/
INCOMING_EPUBS = "epubs"  # in _incoming/, beside images/
STANDALONE = "standalone"
VOLUMES = "volumes"  # in a series: volumes/<volume>-<book-slug>/
ENTITIES = "entities"  # in a standalone book: entities/<category>/<entity>/

PROGRESS_FILE = "reading-progress.md"  # one per series, or per standalone book
SERIES_NOTE = "series.md"
SOURCE_EPUB = "source.epub"
BOOK_TXT = "book.txt"
BOOK_HTML = "book-html"
METADATA_FILE = "metadata.md"
REVIEW_FILE = "review.md"
MEMORY_FILES = ("chapters.md", "chapters-condensed.md", "reference.md")  # finished books only

_VOLUME_PREFIX = re.compile(r"^(\d+)-")


def volume_number(path: Path) -> int | None:
    """The volume number from a volume folder's prefix (01-empire-of-silence is 1)."""
    prefix = _VOLUME_PREFIX.match(path.name)
    return int(prefix.group(1)) if prefix else None


def volume_slug(path: Path) -> str:
    """A volume folder's name without its number prefix."""
    return _VOLUME_PREFIX.sub("", path.name, count=1)


def volume_dirs(series_dir: Path) -> list[Path]:
    """Every folder in a series' volumes/, sorted; book-search loads them all, so none is
    skipped (unlike subdirs)."""
    volumes = series_dir / VOLUMES
    return sorted(path for path in volumes.iterdir() if path.is_dir()) if volumes.is_dir() else []

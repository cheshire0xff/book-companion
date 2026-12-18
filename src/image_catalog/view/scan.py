"""What a folder with pics/ holds, as every catalogue's viewer shows it: its images, its
favorite, the prompts still waiting for an image, and the rejected images in _rejected/.

The scan reads only folder listings, favorite.txt and the first lines of notes, and to
order images by when they were prepared, their sidecars' header fields. The pages also
read each image's size from its header, and its whole sidecar; all of these are read
again only when the file changes.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date
from functools import lru_cache
from itertools import takewhile
from pathlib import Path

from PIL import Image as Pillow

from image_catalog.catalog import Catalog
from image_catalog.layout import (
    FAVORITE_FILE,
    IMAGE_SUFFIXES,
    PICS,
    PROMPT_SUFFIX,
    REJECTED_PROMPT,
)
from image_catalog.sidecar import Sidecar, parse


@dataclass
class Image:
    path: Path
    prompt: Path | None  # the <stem>.prompt.md sidecar


@dataclass
class Pics:
    """What a folder's pics/ holds."""

    images: list[Image]  # the favorite first, then newest first
    favorite: str | None  # the filename in favorite.txt
    pending: list[Path]  # prompt sidecars that have no image yet


def link_path(root: Path, path: Path, directory: bool = False) -> str:
    """The URL path (unquoted) that shows a file or folder of the catalogue."""
    relative = path.relative_to(root).as_posix()
    return f"/{relative}/" if directory else f"/{relative}"


def slug_title(slug: str) -> str:
    return " ".join(word.capitalize() for word in re.split(r"[-_\s]+", slug) if word)


def fields(lines: Iterable[str]) -> dict[str, str]:
    """The '- Key: value' lines, by lowercase key; the first value of a key counts."""
    values: dict[str, str] = {}
    for line in lines:
        if match := re.fullmatch(r"\s*[-*]\s+([^:]+?):\s*(.+?)\s*", line):
            values.setdefault(match.group(1).strip().lower(), match.group(2))
    return values


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def heading(path: Path) -> str | None:
    """A note's first heading, such as the name in a description's "# Name"."""
    for line in read_text(path).splitlines():
        if match := re.fullmatch(r"#\s+(.+?)\s*#*\s*", line):
            return match.group(1)
    return None


type Order = Callable[[Iterable[Image]], list[Image]]  # newest first, by some measure


def pics(directory: Path, order: Order | None = None) -> Pics:
    """The images and prompts in a folder's pics/, and its favorite. The images are in
    `order` (by default newest_first), with the favorite moved first."""
    folder = directory / PICS
    files = sorted((p for p in folder.iterdir() if p.is_file()), reverse=True) \
        if folder.is_dir() else []
    images: list[Image] = []
    for path in files:
        if path.suffix.lower() in IMAGE_SUFFIXES:
            prompt = path.with_name(path.stem + PROMPT_SUFFIX)
            images.append(Image(path, prompt if prompt.is_file() else None))
    images = (order or newest_first)(images)
    chosen = favorite(directory)
    images.sort(key=lambda image: image.path.name != chosen)  # the others keep their order
    with_image = {image.prompt for image in images}
    pending = [path for path in files
               if path.name.endswith(PROMPT_SUFFIX) and path not in with_image]
    return Pics(images, chosen, pending)


def favorite(directory: Path) -> str | None:
    """The filename in favorite.txt; None if the file is missing or can't be read."""
    try:
        return read_text(directory / FAVORITE_FILE).strip()
    except (OSError, UnicodeDecodeError):  # such as UTF-16, if it was edited by hand
        return None


def newest_first(images: Iterable[Image]) -> list[Image]:
    """The images by file date; with the same date, the last filename comes first."""
    return sorted(images, key=lambda image: (image.path.stat().st_mtime_ns, image.path),
                  reverse=True)


def prepared(image: Image) -> date | None:
    """The day the image's sidecar says its prompt was prepared, if it says one."""
    if image.prompt is None:
        return None
    try:
        status = image.prompt.stat()
    except OSError:
        return None
    return _prepared(image.prompt, status.st_mtime_ns, status.st_size)


@lru_cache(maxsize=65536)
def _prepared(prompt: Path, mtime_ns: int, size: int) -> date | None:
    """A sidecar's Prepared date, kept until its file date or size changes, since the
    viewer orders every image again on each request."""
    try:
        lines = read_text(prompt).splitlines()
    except (OSError, UnicodeDecodeError):
        return None
    value = fields(takewhile(lambda line: not line.startswith("## "), lines)).get("prepared")
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:  # such as "unknown"
        return None


def by_prepared(image: Image) -> tuple[date, int, Path]:
    """A sort key: its sidecar's Prepared date (the earliest date without one), then, for
    images prepared the same day, its file date, then its path."""
    try:
        made = image.path.stat().st_mtime_ns
    except OSError:
        made = 0
    return prepared(image) or date.min, made, image.path


def newest_prepared(images: Iterable[Image]) -> list[Image]:
    """The images by their sidecars' Prepared dates, which neither a clone nor an import
    changes, unlike file dates; those without one last. With the same date, the newest
    file comes first."""
    return sorted(images, key=by_prepared, reverse=True)


def rejected_image(folder: Path) -> Image | None:
    """The image in its own folder in _rejected/, where its sidecar has a fixed name."""
    path = next((p for p in sorted(folder.iterdir())
                 if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES), None)
    if path is None:
        return None
    prompt = folder / REJECTED_PROMPT
    return Image(path, prompt if prompt.is_file() else None)


def image_size(path: Path) -> tuple[int, int] | None:
    """An image's width and height in pixels, from its header; None if it can't be read."""
    try:
        status = path.stat()
    except OSError:
        return None
    return _size(path, status.st_mtime_ns, status.st_size)


@lru_cache(maxsize=65536)
def _size(path: Path, mtime_ns: int, size: int) -> tuple[int, int] | None:
    try:
        with Pillow.open(path) as opened:  # reads the header only
            return opened.size
    except (OSError, ValueError, Pillow.DecompressionBombError):
        return None


@dataclass(frozen=True)
class ReadSidecar:
    """A sidecar as the pages show it."""

    text: str
    title: str | None  # from its "# Image prompt: ..." line
    sidecar: Sidecar  # its fields and sections, read with the catalogue's template


def read_sidecar(path: Path, catalog: Catalog) -> ReadSidecar | None:
    """A sidecar's text, title, fields and sections; None if it can't be read."""
    try:
        status = path.stat()
    except OSError:
        return None
    return _read_sidecar(path, status.st_mtime_ns, status.st_size, catalog)


@lru_cache(maxsize=65536)
def _read_sidecar(path: Path, mtime_ns: int, size: int,
                  catalog: Catalog) -> ReadSidecar | None:
    try:
        text = read_text(path)
    except (OSError, UnicodeDecodeError):
        return None
    title = next((match.group(1) for line in text.splitlines()
                  if (match := re.fullmatch(r"#\s+(?:Image prompt:\s*)?(.+?)\s*#*\s*", line))),
                 None)
    return ReadSidecar(text, title, parse(text, catalog))

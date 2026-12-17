"""What a folder with pics/ holds, as every catalogue's viewer shows it: its images, its
favorite, the prompts still waiting for an image, and the rejected images in _rejected/.

The scan reads only folder listings, favorite.txt and the first lines of notes.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from image_catalog.layout import (
    FAVORITE_FILE,
    IMAGE_SUFFIXES,
    PICS,
    PROMPT_SUFFIX,
    REJECTED_PROMPT,
)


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


def pics(directory: Path) -> Pics:
    """The images and prompts in a folder's pics/, and its favorite."""
    folder = directory / PICS
    files = sorted((p for p in folder.iterdir() if p.is_file()), reverse=True) \
        if folder.is_dir() else []
    images: list[Image] = []
    for path in files:
        if path.suffix.lower() in IMAGE_SUFFIXES:
            prompt = path.with_name(path.stem + PROMPT_SUFFIX)
            images.append(Image(path, prompt if prompt.is_file() else None))
    images = newest_first(images)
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


def rejected_image(folder: Path) -> Image | None:
    """The image in its own folder in _rejected/, where its sidecar has a fixed name."""
    path = next((p for p in sorted(folder.iterdir())
                 if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES), None)
    if path is None:
        return None
    prompt = folder / REJECTED_PROMPT
    return Image(path, prompt if prompt.is_file() else None)

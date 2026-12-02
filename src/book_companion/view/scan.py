"""What book-view shows: the series, books, entities and images found in a library.

The scan reads only folder listings, the first lines of notes and the front matter
of reading-progress.md. It never opens book.txt or book-html/, and everything the
viewer serves is something this scan found. It looks in _rejected/ only when asked.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from itertools import takewhile
from pathlib import Path

from book_companion.core.errors import BookError
from book_companion.core.layout import (
    BOOK_HTML,
    BOOKS,
    DESCRIPTION_FILE,
    ENTITIES,
    FAVORITE_FILE,
    IMAGE_SUFFIXES,
    METADATA_FILE,
    PICS,
    PROGRESS_FILE,
    PROMPT_SUFFIX,
    REJECTED,
    REJECTED_PROMPT,
    REVIEW_FILE,
    SERIES_NOTE,
    STANDALONE,
    VOLUMES,
    subdirs,
    volume_number,
)
from book_companion.core.progress import Progress, parse_progress

# the notes a book's page links to, in this order
NOTE_FILES =(METADATA_FILE, REVIEW_FILE, "reference.md", "chapters.md", "chapters-condensed.md")
SAFE_NOTES = frozenset({METADATA_FILE})  # bibliographic facts and the memory log, never a spoiler
NOT_CATEGORIES = frozenset({VOLUMES, ENTITIES, BOOK_HTML})


@dataclass
class Image:
    path: Path
    prompt: Path | None  # the <stem>.prompt.md sidecar


@dataclass
class Entity:
    path: Path
    category: str
    name: str
    description: Path | None
    images: list[Image]  # the favorite first, then newest first
    favorite: str | None  # the filename in favorite.txt
    pending: list[Path]  # prompt sidecars that have no image yet


@dataclass
class Volume:
    path: Path
    number: int | None  # from the folder prefix, e.g. 01-; None for a standalone book
    title: str
    notes: list[Path]
    read: bool  # fully read, so its memory notes are not spoilers


@dataclass
class Series:
    """A series directory, or a standalone book (a series of one)."""

    path: Path
    title: str
    author: str
    standalone: bool
    progress: Progress | None
    progress_error: str | None
    volumes: list[Volume]
    categories: dict[str, list[Entity]]
    note: Path | None  # series.md

    @property
    def entities(self) -> list[Entity]:
        return [entity for group in self.categories.values() for entity in group]


@dataclass
class RejectedEntity:
    path: Path  # in _rejected/
    category: str
    name: str
    entity: Entity | None  # the one in books/; None if it was renamed or removed
    images: list[Image]


@dataclass
class RejectedSeries:
    """The rejected images of a series or standalone book."""

    path: Path  # in _rejected/
    title: str
    author: str
    series: Series | None  # the one in books/; None if it was renamed or removed
    categories: dict[str, list[RejectedEntity]]

    @property
    def entities(self) -> list[RejectedEntity]:
        return [entity for group in self.categories.values() for entity in group]

    @property
    def image_count(self) -> int:
        return sum(len(entity.images) for entity in self.entities)


@dataclass
class Library:
    root: Path
    series: list[Series]
    rejected: list[RejectedSeries] | None = None  # None unless the scan was asked for them


def link_path(root: Path, path: Path, directory: bool = False) -> str:
    """The URL path (unquoted) that shows a file or folder of the library."""
    relative = path.relative_to(root).as_posix()
    return f"/{relative}/" if directory else f"/{relative}"


def slug_title(slug: str) -> str:
    return " ".join(word.capitalize() for word in re.split(r"[-_\s]+", slug) if word)


def is_spoiler(volume: Volume, note: Path) -> bool:
    return not volume.read and note.name not in SAFE_NOTES


def fields(lines: Iterable[str]) -> dict[str, str]:
    """The '- Key: value' lines, by lowercase key; the first value of a key counts."""
    values: dict[str, str] = {}
    for line in lines:
        if match := re.fullmatch(r"\s*[-*]\s+([^:]+?):\s*(.+?)\s*", line):
            values.setdefault(match.group(1).strip().lower(), match.group(2))
    return values


def scan(root: Path, rejected: bool = False) -> Library:
    found: list[Series] = []
    for directory, standalone in _series_dirs(root / BOOKS):
        marker = (directory / METADATA_FILE).is_file() if standalone \
            else (directory / VOLUMES).is_dir()
        if marker or (directory / PROGRESS_FILE).is_file():
            found.append(_series(directory, standalone))
    found.sort(key=lambda s: (s.author.casefold(), s.title.casefold()))
    return Library(root, found, _rejected(root, found) if rejected else None)


def _series_dirs(base: Path) -> Iterator[tuple[Path, bool]]:
    """Each folder where a series or standalone book can be, and whether it's standalone."""
    for author in subdirs(base):
        for directory in subdirs(author):
            if directory.name == STANDALONE:
                for book in subdirs(directory):
                    yield book, True
            else:
                yield directory, False


def _entity_dirs(series_dir: Path) -> Iterator[tuple[str, Path]]:
    """Each folder where an entity can be, and its category."""
    for base in (series_dir, series_dir / ENTITIES):
        for category in subdirs(base):
            if category.name not in NOT_CATEGORIES:
                for directory in subdirs(category):
                    yield category.name, directory


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def _metadata(book_dir: Path) -> dict[str, str]:
    """The '- Key: value' lines of metadata.md, before its first '##' section."""
    path = book_dir / METADATA_FILE
    if not path.is_file():
        return {}
    return fields(takewhile(lambda line: not line.startswith("## "), _read(path).splitlines()))


def _heading(path: Path) -> str | None:
    for line in _read(path).splitlines():
        if match := re.fullmatch(r"#\s+(.+?)\s*#*\s*", line):
            return match.group(1)
    return None


def _volume(book_dir: Path, number: int | None, progress: Progress | None,
            standalone: bool) -> Volume:
    title = _metadata(book_dir).get("title") or slug_title(re.sub(r"^\d+-", "", book_dir.name))
    notes = [book_dir / name for name in NOTE_FILES if (book_dir / name).is_file()]
    read = progress is not None and progress.read_in_full(number, standalone=standalone)
    return Volume(book_dir, number, title, notes, read)


def _series(path: Path, standalone: bool) -> Series:
    try:
        progress, error = parse_progress(path / PROGRESS_FILE), None
    except BookError as exc:
        progress, error = None, str(exc)

    if standalone:
        volumes = [_volume(path, None, progress, standalone=True)]
    else:
        volumes = []
        for book_dir in subdirs(path / VOLUMES):
            volumes.append(_volume(book_dir, volume_number(book_dir), progress, standalone=False))
        volumes.sort(key=lambda v: (v.number is None, v.number or 0, v.path.name))

    metadata = next((m for v in volumes if (m := _metadata(v.path))), {})
    if standalone:
        title = volumes[0].title
    else:
        title = metadata.get("series") or slug_title(path.name)
    author = metadata.get("author(s)") or metadata.get("author") or slug_title(
        path.parent.parent.name if standalone else path.parent.name)
    note = path / SERIES_NOTE
    return Series(path, title, author, standalone, progress, error, volumes,
                  _categories(path), note if note.is_file() else None)


def _categories(series_dir: Path) -> dict[str, list[Entity]]:
    return _by_category(entity for category, directory in _entity_dirs(series_dir)
                        if (entity := _entity(directory, category)))


def _by_category[E: (Entity, RejectedEntity)](entities: Iterable[E]) -> dict[str, list[E]]:
    """The entities of each category, sorted by name."""
    categories: dict[str, list[E]] = {}
    for entity in entities:
        categories.setdefault(entity.category, []).append(entity)
    for group in categories.values():
        group.sort(key=lambda e: e.name.casefold())
    return categories


def _entity(directory: Path, category: str) -> Entity | None:
    description = directory / DESCRIPTION_FILE
    pics = directory / PICS
    if not description.is_file() and not pics.is_dir():
        return None
    files = sorted((p for p in pics.iterdir() if p.is_file()), reverse=True) \
        if pics.is_dir() else []
    images: list[Image] = []
    for path in files:
        if path.suffix.lower() in IMAGE_SUFFIXES:
            prompt = path.with_name(path.stem + PROMPT_SUFFIX)
            images.append(Image(path, prompt if prompt.is_file() else None))
    images = _newest_first(images)
    favorite = _favorite(directory)
    images.sort(key=lambda image: image.path.name != favorite)  # the others keep their order
    with_image = {image.prompt for image in images}
    pending = [path for path in files
               if path.name.endswith(PROMPT_SUFFIX) and path not in with_image]
    name = (_heading(description) if description.is_file() else None) or slug_title(directory.name)
    return Entity(directory, category, name, description if description.is_file() else None,
                  images, favorite, pending)


def _favorite(directory: Path) -> str | None:
    """The filename in favorite.txt; None if the file is missing or can't be read."""
    try:
        return _read(directory / FAVORITE_FILE).strip()
    except (OSError, UnicodeDecodeError):  # such as UTF-16, if it was edited by hand
        return None


def _newest_first(images: Iterable[Image]) -> list[Image]:
    """The images by file date; with the same date, the last filename comes first."""
    return sorted(images, key=lambda image: (image.path.stat().st_mtime_ns, image.path),
                  reverse=True)


def _rejected(root: Path, found: list[Series]) -> list[RejectedSeries]:
    """The rejected images, matched with the series and entities they were made for."""
    all_series = {series.path: series for series in found}
    rejected: list[RejectedSeries] = []
    for path, standalone in _series_dirs(root / REJECTED):
        series = all_series.get(_in_books(root, path))
        categories = _by_category(_rejected_entities(root, path, series))
        if not categories:
            continue
        author = path.parent.parent if standalone else path.parent
        rejected.append(RejectedSeries(
            path, series.title if series else slug_title(path.name),
            series.author if series else slug_title(author.name), series, categories))
    rejected.sort(key=lambda s: (s.author.casefold(), s.title.casefold()))
    return rejected


def _rejected_entities(root: Path, series_dir: Path,
                       series: Series | None) -> Iterator[RejectedEntity]:
    known = {entity.path: entity for entity in series.entities} if series else {}
    for category, path in _entity_dirs(series_dir):
        images = _newest_first(image for folder in subdirs(path)
                               if (image := _rejected_image(folder)))
        if images:
            entity = known.get(_in_books(root, path))
            name = entity.name if entity else slug_title(path.name)
            yield RejectedEntity(path, category, name, entity, images)


def _rejected_image(folder: Path) -> Image | None:
    """The image in its own folder in _rejected/, where its sidecar has a fixed name."""
    path = next((p for p in sorted(folder.iterdir())
                 if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES), None)
    if path is None:
        return None
    prompt = folder / REJECTED_PROMPT
    return Image(path, prompt if prompt.is_file() else None)


def _in_books(root: Path, path: Path) -> Path:
    """Where a folder in _rejected/ belongs in books/."""
    return root / BOOKS / path.relative_to(root / REJECTED)

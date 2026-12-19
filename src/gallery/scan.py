"""What gallery view shows: the collections, subjects and images found in a gallery.

The scan reads only folder listings, favorite.txt, the titles of descriptions and the
sidecars' header fields. Everything the viewer serves is something this scan found. It
looks in _rejected/ only when asked. Images come newest first by their sidecars' Prepared
dates, which a clone or an import doesn't change, unlike file dates; a subject's favorite
comes first on its page.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from gallery.catalog import CONTENT
from image_catalog.layout import DESCRIPTION_FILE, PICS, REJECTED, subdirs
from image_catalog.view.scan import (
    Image,
    by_prepared,
    heading,
    newest_prepared,
    pics,
    rejected_image,
    slug_title,
)


@dataclass
class Subject:
    path: Path
    name: str
    description: Path | None
    images: list[Image]  # the favorite first, then newest first
    favorite: str | None  # the filename in favorite.txt
    pending: list[Path]  # prompt sidecars that have no image yet


@dataclass
class Collection:
    path: Path
    name: str
    description: Path | None
    subjects: list[Subject]

    @property
    def image_count(self) -> int:
        return sum(len(subject.images) for subject in self.subjects)


@dataclass
class RejectedSubject:
    path: Path  # in _rejected/
    name: str
    subject: Subject | None  # the one in gallery/; None if it was renamed or removed
    images: list[Image]


@dataclass
class RejectedCollection:
    path: Path  # in _rejected/
    name: str
    collection: Collection | None  # the one in gallery/; None if it was renamed or removed
    subjects: list[RejectedSubject]

    @property
    def image_count(self) -> int:
        return sum(len(subject.images) for subject in self.subjects)


@dataclass
class Gallery:
    root: Path
    collections: list[Collection]
    rejected: list[RejectedCollection] | None = None  # None unless the scan was asked for them

    def subjects(self) -> Iterator[tuple[Collection, Subject]]:
        for collection in self.collections:
            for subject in collection.subjects:
                yield collection, subject

    def newest(self, count: int | None = None) -> list[tuple[Collection, Subject, Image]]:
        """The kept images of the whole gallery, newest first by their Prepared dates; only
        the first `count`, if given."""
        every = [(collection, subject, image) for collection, subject in self.subjects()
                 for image in subject.images]
        return sorted(every, key=lambda found: by_prepared(found[2]), reverse=True)[:count]


def scan(root: Path, rejected: bool = False) -> Gallery:
    collections = [_collection(path) for path in subdirs(root / CONTENT) if path.name != PICS]
    collections.sort(key=lambda collection: collection.name.casefold())
    return Gallery(root, collections, _rejected(root, collections) if rejected else None)


def _named(folder: Path) -> tuple[str, Path | None]:
    """A folder's name, from its description's title or its own name, and the
    description."""
    description = folder / DESCRIPTION_FILE
    if not description.is_file():
        return slug_title(folder.name), None
    return heading(description) or slug_title(folder.name), description


def _collection(path: Path) -> Collection:
    name, description = _named(path)
    subjects = [subject for folder in subdirs(path)
                if folder.name != PICS and (subject := _subject(folder))]
    subjects.sort(key=lambda subject: subject.name.casefold())
    return Collection(path, name, description, subjects)


def _subject(path: Path) -> Subject | None:
    name, description = _named(path)
    if description is None and not (path / PICS).is_dir():
        return None
    found = pics(path, newest_prepared)
    return Subject(path, name, description, found.images, found.favorite, found.pending)


def _rejected(root: Path, collections: list[Collection]) -> list[RejectedCollection]:
    """The rejected images, matched with the collections and subjects they were made for."""
    kept = {collection.path: collection for collection in collections}
    found: list[RejectedCollection] = []
    for path in subdirs(root / REJECTED):
        collection = kept.get(_in_gallery(root, path))
        subjects = list(_rejected_subjects(root, path, collection))
        if subjects:
            subjects.sort(key=lambda subject: subject.name.casefold())
            found.append(RejectedCollection(
                path, collection.name if collection else slug_title(path.name), collection,
                subjects))
    found.sort(key=lambda collection: collection.name.casefold())
    return found


def _rejected_subjects(root: Path, collection_dir: Path,
                       collection: Collection | None) -> Iterator[RejectedSubject]:
    known = {subject.path: subject for subject in collection.subjects} if collection else {}
    for path in subdirs(collection_dir):
        images = newest_prepared(image for folder in subdirs(path)
                                 if (image := rejected_image(folder)))
        if images:
            subject = known.get(_in_gallery(root, path))
            name = subject.name if subject else slug_title(path.name)
            yield RejectedSubject(path, name, subject, images)


def _in_gallery(root: Path, path: Path) -> Path:
    """Where a folder in _rejected/ belongs in gallery/."""
    return root / CONTENT / path.relative_to(root / REJECTED)

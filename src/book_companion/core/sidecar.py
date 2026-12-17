"""The library's prompt sidecars: the book template, for image_catalog's sidecar format.

The book-images skill (section 2 of its SKILL.md) describes the template for agents.
Besides the fields and sections every catalogue's sidecar has (image_catalog.catalog),
a book image's sidecar records the entity, the story point it depicts and the reading
progress, and keeps the details taken from the books apart from the inferences.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from enum import StrEnum
from pathlib import Path

from book_companion.core.layout import BOOKS
from book_companion.core.progress import Progress, Status
from image_catalog import sidecar as shared
from image_catalog.catalog import NO_KEYWORDS as NO_KEYWORDS
from image_catalog.catalog import Catalog
from image_catalog.sidecar import CODEX_FIELDS as CODEX_FIELDS
from image_catalog.sidecar import NEW_FIELDS as NEW_FIELDS
from image_catalog.sidecar import Problem as Problem
from image_catalog.sidecar import Reference as Reference
from image_catalog.sidecar import Sidecar as Sidecar


class Field(StrEnum):
    """The header fields, in the template's order."""

    ENTITY = "Entity"
    DEPICTS = "Depicts"
    KEYWORDS = "Keywords"
    PROGRESS = "Reading progress at preparation"
    PREPARED = "Prepared"
    PROMPT_MODEL = "Prompt model"
    IMAGE_MODEL = "Image model"
    COST = "Cost"


class Keyword(StrEnum):
    """The book-images keywords a request can use, which change what its images show."""

    MODERN = "modern"  # fan art in present-day clothes, not canon
    SKIMPY = "skimpy"  # a revealing outfit


class Heading(StrEnum):
    """The "## " sections, in the template's order."""

    SOURCE = "Source-backed details"
    INFERENCES = "Inferences"
    CREATIVE = "Creative choices"
    PROMPT = "Prompt"
    REFERENCES = "Reference pictures"
    NOTES = "Notes"


LIBRARY = Catalog(name="library", content=BOOKS, item="entity", fields=tuple(Field),
                  headings=tuple(Heading), keywords=tuple(Keyword))


def parse(text: str) -> Sidecar:
    """Read a sidecar's text and find what is wrong with its form."""
    return shared.parse(text, LIBRARY)


def read(path: Path) -> Sidecar:
    return shared.read(path, LIBRARY)


def check(sidecar: Sidecar, root: Path) -> list[Problem]:
    """Every problem with the sidecar, including reference pictures not in the library."""
    return shared.check(sidecar, root, LIBRARY)


def library_root(path: Path) -> Path | None:
    """The library folder a path is in: the nearest folder above it that holds books/."""
    return LIBRARY.root(path)


# -- new sidecars -----------------------------------------------------------------

def progress_line(progress: Progress) -> str:
    """The reading progress as a sidecar records it, e.g.
    "volume 1, chapter 72 (status: reading, updated 2026-11-07)"."""
    place = [f"{name} {value}" for name, value in (
        ("volume", progress.volume), ("part", progress.part), ("chapter", progress.chapter),
        ("section", progress.section)) if value is not None]
    if place:
        where = ", ".join(place)
    else:
        where = {Status.FINISHED: "the whole book",
                 Status.NOT_STARTED: "nothing read yet"}.get(progress.status,
                                                             "no chapter recorded")
    updated = f", updated {progress.updated.isoformat()}" if progress.updated else ""
    return f"{where} (status: {progress.status}{updated})"


def keywords_line(keywords: Iterable[Keyword]) -> str:
    """What Keywords says for these keywords, such as "modern, skimpy", or "none"."""
    return shared.keywords_line(keywords, LIBRARY)


def template(*, title: str, entity: str, depicts: str, progress: str, prepared: date,
             prompt_model: str, codex: bool, notes: list[str],
             keywords: Iterable[Keyword] = ()) -> str:
    """A new sidecar: the fields the tools know filled in, the agent's sections empty.
    With `codex`, its image is to be made with Codex."""
    return shared.template(
        LIBRARY, title=title,
        values={Field.ENTITY: entity, Field.DEPICTS: depicts, Field.PROGRESS: progress},
        prepared=prepared, prompt_model=prompt_model, codex=codex, notes=notes,
        keywords=keywords)

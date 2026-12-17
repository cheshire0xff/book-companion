"""book-library sidecar new: create the prompt sidecar of an entity's next image.

It fills in what the library already knows (the next free version, the entity, the
reading progress and today's date) and leaves the sections only an agent can write empty.
Checking sidecars, and making, importing and rejecting their images, work the same in
every catalogue (image_catalog).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from book_companion.core import sidecar
from book_companion.core.errors import BookError
from book_companion.core.layout import BOOKS, DESCRIPTION_FILE, PICS, PROGRESS_FILE, SLUG
from book_companion.core.progress import parse_progress
from image_catalog.sidecars import VERSIONED, set_note, write_new


@dataclass(frozen=True)
class NewSidecar:
    title: str
    depicts: str = ""
    prompt_model: str = "unknown"
    in_set: str | None = None  # "2/5": the second of five images made together
    codex: bool = False  # the image is to be made with Codex
    keywords: tuple[sidecar.Keyword, ...] = ()  # the request's keywords, such as skimpy


def create(entity: Path, name: str, details: NewSidecar, today: date | None = None) -> Path:
    """Write a new sidecar for the next version of `name` in the entity's pics/."""
    today = today or date.today()
    entity = Path(os.path.abspath(entity))
    root = sidecar.library_root(entity)
    if root is None or not entity.is_dir():
        raise BookError(f"{entity} isn't an entity folder in a library's {BOOKS}/.")
    if entity.name == PICS:
        raise BookError(f"give the entity's folder, not its {PICS}/: {entity.parent}")
    if not SLUG.fullmatch(name) or VERSIONED.search(name):
        raise BookError(f"{name!r} must be a lowercase, hyphen-separated name without a "
                        "version, such as valka-portrait; the version is added for you.")
    if not details.title.strip():
        raise BookError("the title is empty.")
    notes = [] if details.in_set is None else [set_note(details.in_set, today)]

    progress_file = _progress_file(root, entity)
    text = sidecar.template(
        title=details.title.strip(), entity=_entity_name(entity), depicts=details.depicts.strip(),
        progress=sidecar.progress_line(parse_progress(progress_file)), prepared=today,
        prompt_model=details.prompt_model.strip() or "unknown", codex=details.codex,
        notes=notes, keywords=details.keywords)
    return write_new(root, entity / PICS, name, text)


def _progress_file(root: Path, entity: Path) -> Path:
    """The reading-progress.md of the series or standalone book the entity belongs to."""
    for folder in entity.parents:
        if folder == root / BOOKS:
            break
        if (folder / PROGRESS_FILE).is_file():
            return folder / PROGRESS_FILE
    raise BookError(f"{entity} isn't in a series or standalone book with a {PROGRESS_FILE}.")


def _entity_name(entity: Path) -> str:
    """The name in the profile's title, or the folder's name."""
    description = entity / DESCRIPTION_FILE
    if description.is_file():
        lines = description.read_text(encoding="utf-8-sig").splitlines()
        if lines and lines[0].startswith("# ") and lines[0][2:].strip():
            return lines[0][2:].strip()
    return entity.name

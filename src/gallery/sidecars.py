"""gallery sidecar new: create the prompt sidecar of a subject's next image.

It fills in what the gallery already knows (the next free version and today's date),
creates the collection's and the subject's folders if they are missing, and leaves the
sections only an agent can write empty. Checking sidecars, and making, importing and
rejecting their images, work the same in every catalogue (image_catalog).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from gallery.catalog import CONTENT, GALLERY, Keyword
from image_catalog.errors import CatalogError
from image_catalog.layout import PICS, SLUG, slugify
from image_catalog.sidecar import template
from image_catalog.sidecars import VERSIONED, set_note, write_new

EXAMPLE = f"{CONTENT}/dragons/ember-wyrm"


@dataclass(frozen=True)
class NewSidecar:
    title: str
    prompt_model: str = "unknown"
    in_set: str | None = None  # "2/5": the second of five images made together
    codex: bool = False  # the image is to be made with Codex
    keywords: tuple[Keyword, ...] = ()  # the request's keywords, such as skimpy


def subject_folder(path: Path) -> tuple[Path, Path]:
    """A subject's folder, gallery/<collection>/<subject>, which needn't exist yet, and the
    root of the gallery it's in."""
    path = Path(os.path.abspath(path))
    root = GALLERY.root(path)
    if root is None:
        raise CatalogError(f"{path} isn't in a gallery: no folder above it holds {CONTENT}/.")
    parts = path.relative_to(root / CONTENT).parts
    if len(parts) == 3 and parts[2] == PICS:
        raise CatalogError(f"give the subject's folder, not its {PICS}/: {path.parent}")
    if len(parts) != 2:
        raise CatalogError(f"{path} isn't a subject's folder: give {CONTENT}/<collection>/"
                           f"<subject>, such as {EXAMPLE}.")
    for part in parts:
        if part == PICS:
            raise CatalogError(f"{PICS} is the name of a subject's image folder; choose "
                               "another name.")
        if not SLUG.fullmatch(part):
            raise CatalogError(f"{part!r} must be a lowercase, hyphen-separated name, such "
                               f"as {slugify(part) or 'ember-wyrm'}.")
    if path.exists() and not path.is_dir():
        raise CatalogError(f"{path} isn't a folder.")
    return path, root


def create(subject: Path, name: str, details: NewSidecar, today: date | None = None) -> Path:
    """Write a new sidecar for the next version of `name` in the subject's pics/, creating
    the subject's folder and its collection's if they are missing."""
    today = today or date.today()
    subject, root = subject_folder(subject)
    if not SLUG.fullmatch(name) or VERSIONED.search(name):
        raise CatalogError(f"{name!r} must be a lowercase, hyphen-separated name without a "
                           "version, such as ember-wyrm-portrait; the version is added for "
                           "you.")
    if not details.title.strip():
        raise CatalogError("the title is empty.")
    notes = [] if details.in_set is None else [set_note(details.in_set, today)]
    text = template(GALLERY, title=details.title.strip(), values={}, prepared=today,
                    prompt_model=details.prompt_model.strip() or "unknown",
                    codex=details.codex, notes=notes, keywords=details.keywords)
    subject.mkdir(parents=True, exist_ok=True)
    return write_new(root, subject / PICS, name, text)

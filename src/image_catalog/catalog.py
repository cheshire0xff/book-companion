"""How a catalogue describes itself to the shared code: its words, its content folder and
its sidecars' template.

Every catalogue's sidecar has the header fields in `Field` and the sections in `Heading`;
each adds its own, in the order of its template.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path


class Field(StrEnum):
    """The header fields every catalogue's sidecar has."""

    KEYWORDS = "Keywords"
    PREPARED = "Prepared"
    PROMPT_MODEL = "Prompt model"
    IMAGE_MODEL = "Image model"
    COST = "Cost"


class Heading(StrEnum):
    """The "## " sections every catalogue's sidecar has."""

    PROMPT = "Prompt"
    REFERENCES = "Reference pictures"
    NOTES = "Notes"


NO_KEYWORDS = "none"  # what Keywords says for an image made without any


@dataclass(frozen=True)
class Catalog:
    name: str  # what messages call the catalogue, such as "library"
    content: str  # the folder in the root that holds what is catalogued, such as "books"
    item: str  # what messages call a folder with pics/, such as "entity"
    fields: tuple[str, ...]  # its sidecars' header fields, in the template's order
    headings: tuple[str, ...]  # its sidecars' sections, in the template's order
    keywords: tuple[str, ...]  # what Keywords may list, in the order it lists them

    def __post_init__(self) -> None:
        missing = [*(set(Field) - set(self.fields)), *(set(Heading) - set(self.headings))]
        if missing:
            raise ValueError(f"the {self.name}'s sidecar template lacks {missing}")

    @property
    def an_item(self) -> str:
        """The item with its article, such as "an entity"."""
        return f"{'an' if self.item[:1] in 'aeiou' else 'a'} {self.item}"

    def root(self, path: Path) -> Path | None:
        """The catalogue's root a path is in: the nearest folder above it that holds the
        content folder, with the path inside that."""
        path = Path(os.path.abspath(path))  # not resolve(), which changes mapped drives
        for folder in path.parents:
            if (folder / self.content).is_dir() and path.is_relative_to(folder / self.content):
                return folder
        return None

"""Library check: entity profiles and their pictures (characters/, locations/, ...).

What an entity's pics/ holds is checked as in every catalogue (image_catalog.check).
"""

from __future__ import annotations

from pathlib import Path

from book_companion.core.layout import DESCRIPTION_FILE, PICS, subdirs
from book_companion.library.findings import IMAGE_RULES, Code, Finding
from book_companion.library.names import check_slug
from image_catalog.check import check_pics


def check_entities(root: Path, categories: list[Path]) -> list[Finding]:
    """Every entity folder in these category folders (characters/, locations/, ...)."""
    found: list[Finding] = []
    for category in categories:
        for entity in subdirs(category):
            found += _entity(root, entity)
    return found


def _entity(root: Path, entity: Path) -> list[Finding]:
    found = check_slug(entity)
    if not (entity / DESCRIPTION_FILE).is_file():
        found.append(Finding(
            Code.NO_DESCRIPTION, entity, f"has no {DESCRIPTION_FILE}.",
            "Write its profile from source-backed details only (book-companion section 2), "
            "or leave it until research or a prompt sidecar provides them."))
    if (entity / PICS).is_dir():
        found += check_pics(root, entity / PICS, IMAGE_RULES)
    return found

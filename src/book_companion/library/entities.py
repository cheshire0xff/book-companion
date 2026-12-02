"""Library check: entity profiles and their pictures (characters/, locations/, ...)."""

from __future__ import annotations

from pathlib import Path

from book_companion.core import sidecar
from book_companion.core.errors import BookError
from book_companion.core.layout import (
    DESCRIPTION_FILE,
    IMAGE_SUFFIXES,
    PICS,
    PROMPT_SUFFIX,
    subdirs,
)
from book_companion.library.findings import Code, Finding
from book_companion.library.names import check_slug

SIDECAR_FIX = ("Correct it following the template in book-images section 2; "
               "book-library sidecar check lists every problem.")
REFERENCE_FIX = ("If the picture was moved or renamed, correct its path in "
                 "'## Reference pictures'; if it's gone, ask the user.")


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
        found += _pics(root, entity / PICS)
    return found


def _pics(root: Path, pics: Path) -> list[Finding]:
    files = sorted(path for path in pics.iterdir()
                   if path.is_file() and not path.name.startswith("."))
    image_stems = {path.stem for path in files if path.suffix.lower() in IMAGE_SUFFIXES}
    prompt_stems = {path.name.removesuffix(PROMPT_SUFFIX) for path in files
                    if path.name.endswith(PROMPT_SUFFIX)}
    found = []
    for path in files:
        if path.suffix.lower() in IMAGE_SUFFIXES:
            if path.stem not in prompt_stems:
                found.append(Finding(
                    Code.IMAGE_WITHOUT_PROMPT, path, f"has no {path.stem}{PROMPT_SUFFIX} sidecar.",
                    "Write one from the information available, marking unknowns as unknown "
                    "(book-images, importing step 3)."))
        elif path.name.endswith(PROMPT_SUFFIX):
            found += _sidecar(root, path)
            if path.name.removesuffix(PROMPT_SUFFIX) not in image_stems:
                found.append(Finding(
                    Code.PENDING_PROMPT, path, "a prompt prepared; its image is not imported yet.",
                    "Generate the image from it, save it in _incoming/images/ and import it "
                    "with book-images."))
        else:
            found.append(Finding(Code.STRAY_FILE, path,
                                 f"neither an image nor a {PROMPT_SUFFIX} sidecar.",
                                 f"Move it out of {PICS}/."))
    return found


def _sidecar(root: Path, path: Path) -> list[Finding]:
    """Each problem with a sidecar's form, never with what it says."""
    try:
        problems = sidecar.check(sidecar.read(path), root)
    except BookError as exc:
        return [Finding(Code.BAD_SIDECAR, path, str(exc).removeprefix(f"{path} "), SIDECAR_FIX)]
    return [Finding(Code.MISSING_REFERENCE, path, problem.text, REFERENCE_FIX)
            if problem.missing_picture
            else Finding(Code.BAD_SIDECAR, path, problem.text, SIDECAR_FIX)
            for problem in problems]

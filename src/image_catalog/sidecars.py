"""What sidecar check, new and import do in any catalogue.

`check` reports what keeps the tools from using a sidecar as it is, and with --json also
gives the prompt and the reference pictures. A catalogue's `new` fills in what it knows
and leaves the sections only an agent can write empty; it numbers the version and writes
the file with `write_new`. `make` (make.py) makes a sidecar's image, `import` moves an
image from _incoming/images/ into the sidecar's pics/, and `reject` (rejects.py) moves it
to _rejected/. None of them changes a sidecar that is already there.
"""

from __future__ import annotations

import filecmp
import os
import re
import shutil
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from pathlib import Path

from image_catalog import sidecar
from image_catalog.catalog import Catalog
from image_catalog.errors import CatalogError
from image_catalog.layout import IMAGE_SUFFIXES, INCOMING, INCOMING_IMAGES, PICS, PROMPT_SUFFIX

VERSIONED = re.compile(r"-v\d+$")  # a name that already has a version
_SET = re.compile(r"([1-9]\d*)/([1-9]\d*)")
# An image named after a sidecar, such as valka-portrait-v05.png or -v05-take2.png.
SIDECAR_NAMED = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*-v\d+(?:-take\d+)?")


# -- new sidecars -----------------------------------------------------------------

def set_note(in_set: str, today: date) -> str:
    """The Notes line of one of several images made together; `in_set` is N/M."""
    match = _SET.fullmatch(in_set)
    if not match or int(match.group(1)) > int(match.group(2)):
        raise CatalogError(f"--set must be N/M, such as 2/5 for the second of five images; "
                           f"found {in_set!r}.")
    return f"Image {match.group(1)} of {match.group(2)}, made together on {today.isoformat()}"


def write_new(root: Path, pics: Path, name: str, text: str) -> Path:
    """Write a new sidecar for the next version of `name` in pics/, never overwriting."""
    pics.mkdir(exist_ok=True)
    version = next_version(name, pics, root / INCOMING / INCOMING_IMAGES)
    path = pics / f"{name}-v{version:02d}{PROMPT_SUFFIX}"
    with path.open("x", encoding="utf-8", newline="\n") as file:  # never overwrite
        file.write(text)
    return path


def next_version(name: str, pics: Path, incoming: Path) -> int:
    """One past the highest version of `name` in pics/ or waiting in _incoming/images/."""
    pattern = re.compile(rf"{re.escape(name)}-v(\d+)(?:-take\d+)?")
    used = [0]
    for folder in (pics, incoming):
        if not folder.is_dir():
            continue
        for path in folder.iterdir():
            if path.name.endswith(PROMPT_SUFFIX):
                stem = path.name.removesuffix(PROMPT_SUFFIX)
            elif path.suffix.lower() in IMAGE_SUFFIXES:
                stem = path.stem
            else:
                continue
            if match := pattern.fullmatch(stem):
                used.append(int(match.group(1)))
    return max(used) + 1


# -- checking ---------------------------------------------------------------------

@dataclass(frozen=True)
class Checked:
    path: Path
    read: sidecar.Sidecar | None  # None if it can't be read
    problems: list[sidecar.Problem]
    root: Path


class Tool(StrEnum):
    """What makes an image from a sidecar with sidecar make."""

    CODEX = "codex"
    MANUAL = "manual"  # the user, through image-tools' manual page


def check(path: Path, catalog: Catalog, tool: Tool | None = None) -> Checked:
    """A sidecar and its problems; reference pictures are looked for from the catalogue's
    root it's in, or from the current folder. With `tool`, also what keeps that tool from
    making its image now."""
    path = Path(os.path.abspath(path))
    root = catalog.root(path) or Path.cwd()
    if not path.is_file():
        return Checked(path, None, [sidecar.Problem("isn't a file.")], root)
    if not path.name.endswith(PROMPT_SUFFIX):
        return Checked(path, None, [sidecar.Problem(f"isn't a {PROMPT_SUFFIX} file.")], root)
    try:
        read = sidecar.read(path, catalog)
    except CatalogError as error:
        return Checked(path, None, [sidecar.Problem(str(error))], root)
    problems = sidecar.check(read, root, catalog)
    if tool is not None:
        problems += _tool_problems(path, read, tool)
    return Checked(path, read, problems, root)


def _tool_problems(path: Path, read: sidecar.Sidecar, tool: Tool) -> list[sidecar.Problem]:
    """What keeps sidecar make from making the sidecar's image with `tool`."""
    found = []
    says_codex = [read.fields.get(name) == value
                  for name, value in sidecar.CODEX_FIELDS.items()]
    if tool == Tool.CODEX and not all(says_codex):
        fields = _fields(sidecar.CODEX_FIELDS)
        found.append(sidecar.Problem(f"doesn't say that Codex makes the image; if it does, "
                                     f"write {fields}, as sidecar new --codex does."))
    if tool == Tool.MANUAL and any(says_codex):
        fields = _fields(sidecar.NEW_FIELDS)
        found.append(sidecar.Problem(f"says that Codex makes the image; if the user makes it "
                                     f"instead, write {fields}, as sidecar new does."))
    if (imported := imported_image(path)) is not None:
        found.append(sidecar.Problem(f"already has an imported image, {imported.name}; to "
                                     "make another image from the same prompt, make a new "
                                     "version of the sidecar."))
    return found


def _fields(values: dict[str, str]) -> str:
    return " and ".join(f"'- {name}: {value}'" for name, value in values.items())


def as_json(checked: Checked, catalog: Catalog) -> dict[str, object]:
    """What `check --json` gives for one sidecar."""
    read = checked.read
    imported = imported_image(checked.path)
    return {
        "sidecar": str(checked.path),
        "problems": [problem.text for problem in checked.problems],
        "keywords": ([word for word in catalog.keywords if word in read.keywords]
                     if read and read.keywords is not None else None),
        "prompt": read.prompt if read else None,
        "references": [{"number": reference.number, "path": reference.path,
                        "file": str(checked.root / reference.path),
                        "purpose": reference.purpose}
                       for reference in (read.references if read else [])],
        "imported": str(imported) if imported else None,
    }


# -- importing an image -----------------------------------------------------------

def imported_image(path: Path) -> Path | None:
    """The image already imported beside a sidecar: same name, an image's extension."""
    base = path.name.removesuffix(PROMPT_SUFFIX)
    if not path.parent.is_dir():
        return None
    return next((image for image in sorted(path.parent.iterdir())
                 if image.stem == base and image.suffix.lower() in IMAGE_SUFFIXES
                 and image.is_file()), None)


def named_after(image: Path, base: str) -> bool:
    """Whether the image has the sidecar's name, or that name with a take number."""
    return re.fullmatch(rf"{re.escape(base)}(-take\d+)?", image.stem) is not None


def located(path: Path, catalog: Catalog) -> tuple[Path, Path]:
    """A sidecar in a pics/ in a catalogue's content folder, and that catalogue's root."""
    path = Path(os.path.abspath(path))
    if not path.is_file():
        raise CatalogError(f"{path} isn't a file.")
    if not path.name.endswith(PROMPT_SUFFIX):
        raise CatalogError(f"{path} isn't a {PROMPT_SUFFIX} file.")
    root = catalog.root(path)
    if root is None or path.parent.name != PICS:
        raise CatalogError(f"{path} isn't a sidecar in {catalog.an_item}'s {PICS}/ in a "
                           f"{catalog.name}'s {catalog.content}/.")
    return path, root


def _ready(path: Path, catalog: Catalog) -> tuple[Path, Path]:
    """A sidecar in a pics/ that passes the check, and its catalogue's root."""
    path, root = located(path, catalog)
    checked = check(path, catalog)
    if checked.problems or checked.read is None:
        problems = "; ".join(problem.text for problem in checked.problems)
        raise CatalogError(f"{path} can't be used yet. Correct it first: {problems}")
    return path, root


def _staged(root: Path, image: Path, catalog: Catalog) -> Path:
    """An image waiting in the catalogue's _incoming/images/."""
    image = Path(os.path.abspath(image))
    incoming = root / INCOMING / INCOMING_IMAGES
    if not image.is_file():
        raise CatalogError(f"{image} isn't a file.")
    if image.suffix.lower() not in IMAGE_SUFFIXES:
        raise CatalogError(f"{image} isn't an image.")
    if image.parent != incoming:
        raise CatalogError(f"{image} isn't in {incoming}; only images waiting there are "
                           f"imported or rejected, and imported images stay in the "
                           f"{catalog.name}.")
    return image


def _waiting(root: Path, base: str) -> list[Path]:
    """The images waiting in _incoming/images/ under a sidecar's name, takes included."""
    incoming = root / INCOMING / INCOMING_IMAGES
    if not incoming.is_dir():
        return []
    waiting = [image for image in incoming.iterdir()
               if image.is_file() and image.suffix.lower() in IMAGE_SUFFIXES
               and named_after(image, base)]
    # NAME first, then NAME-take2, ..., NAME-take10
    return sorted(waiting, key=lambda image: (len(image.stem), image.name))


def pick_image(root: Path, path: Path, image: Path | None,
               catalog: Catalog) -> tuple[Path, list[Path]]:
    """The image in _incoming/images/ meant for a sidecar, and the other takes waiting
    under the sidecar's name.

    Without `image`, it is the one image waiting under the sidecar's name. An image with
    its own name, such as one the user made, must be given; one named after another
    sidecar is refused.
    """
    base = path.name.removesuffix(PROMPT_SUFFIX)
    waiting = _waiting(root, base)
    if image is not None:
        image = _staged(root, image, catalog)
        if not named_after(image, base) and SIDECAR_NAMED.fullmatch(image.stem):
            raise CatalogError(f"{image.name} is named after another sidecar, not {path.name}.")
    elif len(waiting) == 1:
        image = waiting[0]
    elif waiting:
        raise CatalogError(f"several images from {path.name} are waiting: "
                           f"{', '.join(take.name for take in waiting)}. Give the one you mean.")
    else:
        raise CatalogError(f"no image named after {path.name} is waiting in "
                           f"{INCOMING}/{INCOMING_IMAGES}/. If it has its own name, give it.")
    return image, [take for take in waiting if take.name != image.name]


@dataclass(frozen=True)
class Imported:
    image: Path  # the image in pics/
    other_takes: list[Path]  # still waiting in _incoming/images/


def import_image(path: Path, catalog: Catalog, image: Path | None = None) -> Imported:
    """Move an image from _incoming/images/ into the sidecar's pics/, named after it.

    Without `image`, it is the one image waiting there under the sidecar's name (see
    pick_image). The copy is checked before the waiting image is removed, and no file is
    overwritten.
    """
    path, root = _ready(path, catalog)
    base = path.name.removesuffix(PROMPT_SUFFIX)
    if (imported := imported_image(path)) is not None:
        raise CatalogError(f"{path.name} already has an imported image, {imported.name}. "
                           "Import this one with a new version of the sidecar.")
    image, other_takes = pick_image(root, path, image, catalog)

    destination = path.parent / f"{base}{image.suffix}"
    copy = destination.open("xb")  # never overwrites
    try:
        with copy, image.open("rb") as source:
            shutil.copyfileobj(source, copy)
        if not filecmp.cmp(image, destination, shallow=False):
            raise CatalogError(f"{destination} isn't an exact copy of {image}.")
    except BaseException:
        destination.unlink(missing_ok=True)  # the image is still in _incoming/images/
        raise
    try:
        image.unlink()
    except OSError as error:
        raise CatalogError(f"the image is imported as {destination}, but its copy in "
                           f"_incoming/images/ couldn't be removed: {error}") from error
    return Imported(destination, other_takes)

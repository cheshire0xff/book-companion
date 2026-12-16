"""book-library sidecar: create and check the prompt sidecars of images, and import images.

`new` fills in what the library already knows (the next free version, the entity, the
reading progress and today's date) and leaves the sections only an agent can write empty.
`check` reports what keeps the tools from using a sidecar as it is; with --json --tool,
it also gives the prompt and the reference pictures, which is how book-images'
generate_book_image.py reads them. `import` moves an image from _incoming/images/ into the
sidecar's pics/; `reject` (rejects.py) moves it to _rejected/. None of them changes a
sidecar that is already there.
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

from book_companion.core import sidecar
from book_companion.core.errors import BookError
from book_companion.core.layout import (
    BOOKS,
    DESCRIPTION_FILE,
    IMAGE_SUFFIXES,
    INCOMING,
    INCOMING_IMAGES,
    PICS,
    PROGRESS_FILE,
    PROMPT_SUFFIX,
    SLUG,
)
from book_companion.core.progress import parse_progress

_VERSIONED = re.compile(r"-v\d+$")
_SET = re.compile(r"([1-9]\d*)/([1-9]\d*)")
# An image named after a sidecar, such as valka-portrait-v05.png or -v05-take2.png.
_SIDECAR_NAMED = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*-v\d+(?:-take\d+)?")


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
    if not SLUG.fullmatch(name) or _VERSIONED.search(name):
        raise BookError(f"{name!r} must be a lowercase, hyphen-separated name without a "
                        "version, such as valka-portrait; the version is added for you.")
    if not details.title.strip():
        raise BookError("the title is empty.")
    notes = [] if details.in_set is None else [_set_note(details.in_set, today)]

    progress_file = _progress_file(root, entity)
    text = sidecar.template(
        title=details.title.strip(), entity=_entity_name(entity), depicts=details.depicts.strip(),
        progress=sidecar.progress_line(parse_progress(progress_file)), prepared=today,
        prompt_model=details.prompt_model.strip() or "unknown", codex=details.codex,
        notes=notes, keywords=details.keywords)

    pics = entity / PICS
    pics.mkdir(exist_ok=True)
    version = _next_version(name, pics, root / INCOMING / INCOMING_IMAGES)
    path = pics / f"{name}-v{version:02d}{PROMPT_SUFFIX}"
    with path.open("x", encoding="utf-8", newline="\n") as file:  # never overwrite
        file.write(text)
    return path


def _set_note(in_set: str, today: date) -> str:
    match = _SET.fullmatch(in_set)
    if not match or int(match.group(1)) > int(match.group(2)):
        raise BookError(f"--set must be N/M, such as 2/5 for the second of five images; "
                        f"found {in_set!r}.")
    return f"Image {match.group(1)} of {match.group(2)}, made together on {today.isoformat()}"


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


def _next_version(name: str, pics: Path, incoming: Path) -> int:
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


@dataclass(frozen=True)
class Checked:
    path: Path
    read: sidecar.Sidecar | None  # None if it can't be read
    problems: list[sidecar.Problem]
    root: Path


class Tool(StrEnum):
    """What makes an image from a sidecar with generate_book_image.py."""

    CODEX = "codex"
    MANUAL = "manual"  # the user, with generate-image's manual_image.py page


def check(path: Path, tool: Tool | None = None) -> Checked:
    """A sidecar and its problems; reference pictures are looked for from the library root
    it's in, or from the current folder. With `tool`, also what keeps that tool from
    making its image now."""
    path = Path(os.path.abspath(path))
    root = sidecar.library_root(path) or Path.cwd()
    if not path.is_file():
        return Checked(path, None, [sidecar.Problem("isn't a file.")], root)
    if not path.name.endswith(PROMPT_SUFFIX):
        return Checked(path, None, [sidecar.Problem(f"isn't a {PROMPT_SUFFIX} file.")], root)
    try:
        read = sidecar.read(path)
    except BookError as error:
        return Checked(path, None, [sidecar.Problem(str(error))], root)
    problems = sidecar.check(read, root)
    if tool is not None:
        problems += _tool_problems(path, read, tool)
    return Checked(path, read, problems, root)


def _tool_problems(path: Path, read: sidecar.Sidecar, tool: Tool) -> list[sidecar.Problem]:
    """What keeps generate_book_image.py from making the sidecar's image with `tool`."""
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


def _fields(values: dict[sidecar.Field, str]) -> str:
    return " and ".join(f"'- {name}: {value}'" for name, value in values.items())


def as_json(checked: Checked) -> dict[str, object]:
    """What `check --json` gives for one sidecar."""
    read = checked.read
    imported = imported_image(checked.path)
    return {
        "sidecar": str(checked.path),
        "problems": [problem.text for problem in checked.problems],
        "keywords": ([word.value for word in sidecar.Keyword if word in read.keywords]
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


def located(path: Path) -> tuple[Path, Path]:
    """A sidecar in an entity's pics/ in a library's books/, and that library's root."""
    path = Path(os.path.abspath(path))
    if not path.is_file():
        raise BookError(f"{path} isn't a file.")
    if not path.name.endswith(PROMPT_SUFFIX):
        raise BookError(f"{path} isn't a {PROMPT_SUFFIX} file.")
    root = sidecar.library_root(path)
    if root is None or path.parent.name != PICS:
        raise BookError(f"{path} isn't a sidecar in an entity's {PICS}/ in a library's "
                        f"{BOOKS}/.")
    return path, root


def _ready(path: Path) -> tuple[Path, Path]:
    """A sidecar in an entity's pics/ that passes the check, and its library root."""
    path, root = located(path)
    checked = check(path)
    if checked.problems or checked.read is None:
        problems = "; ".join(problem.text for problem in checked.problems)
        raise BookError(f"{path} can't be used yet. Correct it first: {problems}")
    return path, root


def _staged(root: Path, image: Path) -> Path:
    """An image waiting in the library's _incoming/images/."""
    image = Path(os.path.abspath(image))
    incoming = root / INCOMING / INCOMING_IMAGES
    if not image.is_file():
        raise BookError(f"{image} isn't a file.")
    if image.suffix.lower() not in IMAGE_SUFFIXES:
        raise BookError(f"{image} isn't an image.")
    if image.parent != incoming:
        raise BookError(f"{image} isn't in {incoming}; only images waiting there are "
                        "imported or rejected, and imported images stay in the library.")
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


def pick_image(root: Path, path: Path, image: Path | None) -> tuple[Path, list[Path]]:
    """The image in _incoming/images/ meant for a sidecar, and the other takes waiting
    under the sidecar's name.

    Without `image`, it is the one image waiting under the sidecar's name. An image with
    its own name, such as one the user made, must be given; one named after another
    sidecar is refused.
    """
    base = path.name.removesuffix(PROMPT_SUFFIX)
    waiting = _waiting(root, base)
    if image is not None:
        image = _staged(root, image)
        if not named_after(image, base) and _SIDECAR_NAMED.fullmatch(image.stem):
            raise BookError(f"{image.name} is named after another sidecar, not {path.name}.")
    elif len(waiting) == 1:
        image = waiting[0]
    elif waiting:
        raise BookError(f"several images from {path.name} are waiting: "
                        f"{', '.join(take.name for take in waiting)}. Give the one you mean.")
    else:
        raise BookError(f"no image named after {path.name} is waiting in "
                        f"{INCOMING}/{INCOMING_IMAGES}/. If it has its own name, give it.")
    return image, [take for take in waiting if take.name != image.name]


@dataclass(frozen=True)
class Imported:
    image: Path  # the image in pics/
    other_takes: list[Path]  # still waiting in _incoming/images/


def import_image(path: Path, image: Path | None = None) -> Imported:
    """Move an image from _incoming/images/ into the sidecar's pics/, named after it.

    Without `image`, it is the one image waiting there under the sidecar's name (see
    pick_image). The copy is checked before the waiting image is removed, and no file is
    overwritten.
    """
    path, root = _ready(path)
    base = path.name.removesuffix(PROMPT_SUFFIX)
    if (imported := imported_image(path)) is not None:
        raise BookError(f"{path.name} already has an imported image, {imported.name}. "
                        "Import this one with a new version of the sidecar.")
    image, other_takes = pick_image(root, path, image)

    destination = path.parent / f"{base}{image.suffix}"
    copy = destination.open("xb")  # never overwrites
    try:
        with copy, image.open("rb") as source:
            shutil.copyfileobj(source, copy)
        if not filecmp.cmp(image, destination, shallow=False):
            raise BookError(f"{destination} isn't an exact copy of {image}.")
    except BaseException:
        destination.unlink(missing_ok=True)  # the image is still in _incoming/images/
        raise
    try:
        image.unlink()
    except OSError as error:
        raise BookError(f"the image is imported as {destination}, but its copy in "
                        f"_incoming/images/ couldn't be removed: {error}") from error
    return Imported(destination, other_takes)

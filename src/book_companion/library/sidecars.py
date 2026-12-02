"""book-library sidecar: create, check and keep up to date the prompt sidecars of images.

`new` fills in what the library already knows (the next free version, the entity, the
reading progress, today's date and the status of an image not yet made) and leaves the
sections only an agent can write empty. `check` reports what keeps the tools from using a
sidecar as it is; with --json, it also gives the prompt and the reference pictures, which
is how book-images' generate_book_image.py reads them. `generated` records an image made
from a sidecar, and `import` moves an image into pics/ and records that.
"""

from __future__ import annotations

import filecmp
import os
import re
import shutil
from dataclasses import dataclass
from datetime import date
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


@dataclass(frozen=True)
class NewSidecar:
    title: str
    depicts: str = ""
    prompt_model: str = "unknown"
    in_set: str | None = None  # "2/5": the second of five images made together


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
        prompt_model=details.prompt_model.strip() or "unknown", notes=notes)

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


def check(path: Path) -> Checked:
    """A sidecar and its problems; reference pictures are looked for from the library root
    it's in, or from the current folder."""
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
    return Checked(path, read, sidecar.check(read, root), root)


def as_json(checked: Checked) -> dict[str, object]:
    """What `check --json` gives for one sidecar."""
    read = checked.read
    imported = imported_image(checked.path)
    return {
        "sidecar": str(checked.path),
        "problems": [problem.text for problem in checked.problems],
        "prompt": read.prompt if read else None,
        "references": [{"number": reference.number, "path": reference.path,
                        "file": str(checked.root / reference.path),
                        "purpose": reference.purpose}
                       for reference in (read.references if read else [])],
        "imported": str(imported) if imported else None,
    }


# -- recording what happens to the image ------------------------------------------

def imported_image(path: Path) -> Path | None:
    """The image already imported beside a sidecar: same name, an image's extension."""
    base = path.name.removesuffix(PROMPT_SUFFIX)
    if not path.parent.is_dir():
        return None
    return next((image for image in sorted(path.parent.iterdir())
                 if image.stem == base and image.suffix.lower() in IMAGE_SUFFIXES
                 and image.is_file()), None)


def _named_after(image: Path, base: str) -> bool:
    """Whether the image has the sidecar's name, or that name with a take number."""
    return re.fullmatch(rf"{re.escape(base)}(-take\d+)?", image.stem) is not None


def _ready(path: Path) -> tuple[Path, Path, sidecar.Sidecar]:
    """A sidecar in an entity's pics/ that passes the check, its library root, and it."""
    checked = check(path)
    path = checked.path
    root = sidecar.library_root(path)
    if root is None or path.parent.name != PICS:
        raise BookError(f"{path} isn't a sidecar in an entity's {PICS}/ in a library's "
                        f"{BOOKS}/.")
    if checked.problems or checked.read is None:
        problems = "; ".join(problem.text for problem in checked.problems)
        raise BookError(f"{path} can't be used yet. Correct it first: {problems}")
    return path, root, checked.read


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
                        "recorded or imported.")
    return image


@dataclass(frozen=True)
class Generated:
    """An image made from a sidecar's prompt, by a tool the agent runs."""

    tool: str
    image_model: str = ""  # as the tool reports it; "not reported (<tool>)" if empty
    cost: str = ""
    note: str = ""  # a line for Notes, such as where the tool keeps its original


def record_generated(path: Path, image: Path, details: Generated) -> Path:
    """Record in the sidecar that this image, in _incoming/images/, was made from it."""
    tool = details.tool.strip()
    if not tool:
        raise BookError("the tool is empty.")
    path, root, read = _ready(path)
    image = _staged(root, image)
    base = path.name.removesuffix(PROMPT_SUFFIX)
    if not _named_after(image, base):
        raise BookError(f"{image.name} isn't named after {path.name}; an image you make is "
                        f"saved as {base}.<ext>, or {base}-take2.<ext> and so on.")
    if (imported := imported_image(path)) is not None:
        raise BookError(f"{path.name} already has an imported image, {imported.name}. "
                        "Make another image from a new version of the sidecar.")

    # Earlier takes stay listed; "not supplied yet" isn't a filename, so it goes.
    listed = sidecar.listed_images(read.fields[sidecar.Field.ORIGINAL])
    names = [*dict.fromkeys([*listed, image.name])]
    fields: dict[str, str] = {
        sidecar.Field.STATUS: sidecar.GENERATED_STATUS.format(tool=tool),
        sidecar.Field.ORIGINAL: ", ".join(names),
        sidecar.Field.IMAGE_MODEL: (details.image_model.strip()
                                    or sidecar.NOT_REPORTED.format(tool=tool)),
        sidecar.Field.COST: details.cost.strip() or sidecar.NOT_REPORTED.format(tool=tool),
    }
    notes = [details.note.strip()] if details.note.strip() else []
    text = path.read_bytes().decode("utf-8")
    sidecar.write(path, sidecar.update(text, fields, notes))
    return path


@dataclass(frozen=True)
class Import:
    prompt_changed: bool = False  # the user changed the prompt before making the image
    image_model: str = ""  # only what the user or tool says
    cost: str = ""


@dataclass(frozen=True)
class Imported:
    image: Path  # the image in pics/
    other_takes: list[str]  # listed in the sidecar and not imported


def import_image(path: Path, image: Path, details: Import,
                 today: date | None = None) -> Imported:
    """Copy the image into the sidecar's pics/, check the copy, record the import in the
    sidecar, and only then remove the image from _incoming/images/."""
    today = today or date.today()
    path, root, read = _ready(path)
    image = _staged(root, image)
    base = path.name.removesuffix(PROMPT_SUFFIX)
    if (imported := imported_image(path)) is not None:
        raise BookError(f"{path.name} already has an imported image, {imported.name}. "
                        "Import this one with a new version of the sidecar.")
    listed = sidecar.listed_images(read.fields[sidecar.Field.ORIGINAL])
    if listed and image.name not in listed and not _named_after(image, base):
        raise BookError(f"{path.name} lists {', '.join(listed)} as its image, not "
                        f"{image.name}; check which sidecar the image belongs to.")

    destination = path.parent / f"{base}{image.suffix}"
    with image.open("rb") as source, destination.open("xb") as copy:  # never overwrite
        shutil.copyfileobj(source, copy)
    try:
        if not filecmp.cmp(image, destination, shallow=False):
            raise BookError(f"{destination} isn't an exact copy of {image}.")
        status = (sidecar.IMPORTED_CHANGED_STATUS if details.prompt_changed
                  else sidecar.IMPORTED_STATUS)
        fields: dict[str, str] = {sidecar.Field.STATUS: status, sidecar.Field.ORIGINAL: image.name,
                  sidecar.Field.IMPORTED: today.isoformat()}
        if details.image_model.strip():
            fields[sidecar.Field.IMAGE_MODEL] = details.image_model.strip()
        if details.cost.strip():
            fields[sidecar.Field.COST] = details.cost.strip()
        others = [name for name in listed if name != image.name]
        notes = [f"Other takes from this prompt, not imported: {', '.join(others)}"] \
            if others else []
        text = path.read_bytes().decode("utf-8")
        sidecar.write(path, sidecar.update(text, fields, notes))
    except BaseException:
        destination.unlink(missing_ok=True)  # the image is still in _incoming/images/
        raise
    try:
        image.unlink()
    except OSError as error:
        raise BookError(f"the image is imported as {destination}, but its copy in "
                        f"_incoming/images/ couldn't be removed: {error}") from error
    return Imported(destination, others)

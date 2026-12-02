"""book-library sidecar: create a prompt sidecar, and check sidecars' form.

`new` fills in what the library already knows (the next free version, the entity, the
reading progress, today's date and the status of an image not yet made) and leaves the
sections only an agent can write empty. `check` reports what keeps the tools from using a
sidecar as it is; with --json, it also gives the prompt and the reference pictures, which
is how book-images' generate_book_image.py reads them.
"""

from __future__ import annotations

import os
import re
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
    return {
        "sidecar": str(checked.path),
        "problems": [problem.text for problem in checked.problems],
        "prompt": read.prompt if read else None,
        "references": [{"number": reference.number, "path": reference.path,
                        "file": str(checked.root / reference.path),
                        "purpose": reference.purpose}
                       for reference in (read.references if read else [])],
    }

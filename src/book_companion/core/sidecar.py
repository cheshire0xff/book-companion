"""Prompt sidecars: the <image>.prompt.md file beside each image in an entity's pics/.

skills/book-images/SKILL.md (section 2) describes the format for agents. A sidecar is
Markdown: a "# Image prompt: ..." title, header fields as "- Name: value" lines, then "## "
sections. The tools read only its form, never judge what it says:

- every header field and section of the template is there, and none is empty;
- the prompt is quoted with ">" on every line, so it can't be mixed up with notes;
- the reference pictures, sent with the prompt, are a numbered list of paths from the
  library root, in the order they are attached, or "None".

The tools also keep its bookkeeping up to date: they set header fields, such as Status
once an image is made or imported, and add lines to its Notes, leaving the rest as it is.
"""

from __future__ import annotations

import os
import re
import uuid
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from pathlib import Path, PurePosixPath

from book_companion.core.errors import BookError
from book_companion.core.layout import BOOKS, IMAGE_SUFFIXES
from book_companion.core.progress import Progress, Status


class Field(StrEnum):
    """The header fields, in the template's order."""

    ENTITY = "Entity"
    DEPICTS = "Depicts"
    PROGRESS = "Reading progress at preparation"
    PREPARED = "Prepared"
    PROMPT_MODEL = "Prompt model"
    STATUS = "Status"
    ORIGINAL = "Original image filename"
    IMPORTED = "Imported"
    IMAGE_MODEL = "Image model"
    COST = "Cost"


class Heading(StrEnum):
    """The "## " sections, in the template's order."""

    SOURCE = "Source-backed details"
    INFERENCES = "Inferences"
    CREATIVE = "Creative choices"
    PROMPT = "Prompt"
    REFERENCES = "Reference pictures"
    NOTES = "Notes"


# What the Status field says as an image is prepared, made and imported.
PREPARED_STATUS = "prompt prepared; image not yet generated"
GENERATED_STATUS = "image generated with {tool}; not yet imported"
IMPORTED_STATUS = "image imported; prompt used as prepared"
IMPORTED_CHANGED_STATUS = "image imported; prompt changed by user"
NOT_REPORTED = "not reported ({tool})"
# What a new sidecar says about the image it doesn't have yet.
NEW_FIELDS = {
    Field.STATUS: PREPARED_STATUS,
    Field.ORIGINAL: "not supplied yet",
    Field.IMPORTED: "not yet",
    Field.IMAGE_MODEL: "not supplied yet",
    Field.COST: "not supplied",
}

REFERENCE_FORM = "1. `books/<path to the picture>`: what it's for"

_HEADING = re.compile(r"^## (.+?)[ \t]*$")
_FIELD = re.compile(r"^- ([^:]+):[ \t]*(.*)$")
_REFERENCE = re.compile(r"^(\d+)\.[ \t]+`([^`]*)`(.*)$")
_NO_REFERENCES = re.compile(r"^(?:- )?(?:none|unknown)\b", re.IGNORECASE)
_DRIVE = re.compile(r"^[A-Za-z]:")

type Line = tuple[int, str]  # (line number, text)
_FIELDS = frozenset(Field)
_HEADINGS = frozenset(Heading)


@dataclass(frozen=True)
class Reference:
    """A picture sent with the prompt."""

    number: int
    path: str  # as written: from the library root, with forward slashes
    purpose: str


@dataclass(frozen=True)
class Problem:
    """Something that keeps the tools from using a sidecar as it is."""

    text: str  # a sentence that follows the sidecar's path in a report
    missing_picture: bool = False  # a reference picture that isn't in the library


@dataclass(frozen=True)
class Sidecar:
    fields: dict[str, str]  # every "- Name: value" line before the first section
    sections: dict[str, list[Line]]  # each section's lines; the first one if repeated
    prompt: str | None  # None if it can't be read
    references: list[Reference]
    problems: list[Problem]  # of its form; check() also looks for the pictures


def parse(text: str) -> Sidecar:
    """Read a sidecar's text and find what is wrong with its form."""
    lines = text.removeprefix("﻿").replace("\r\n", "\n").split("\n")
    header: list[Line] = []
    sections: dict[str, list[Line]] = {}
    problems: list[Problem] = []
    current = header
    for number, line in enumerate(lines, start=1):
        if match := _HEADING.match(line):
            name = match.group(1)
            if name in sections:
                if name in _HEADINGS:
                    problems.append(Problem(f"has two '## {name}' sections (line {number})."))
                current = []  # the first one counts
            else:
                current = sections[name] = []
        else:
            current.append((number, line))

    fields = _fields(header, problems)
    for heading in Heading:
        if heading not in sections:
            problems.append(Problem(f"has no '## {heading}' section."))
        elif not any(line.strip() for _, line in sections[heading]):
            fill = ("quote the prompt with '>'" if heading is Heading.PROMPT
                    else "write '- None.' if there is nothing for it")
            problems.append(Problem(f"leaves '## {heading}' empty; {fill}."))
    prompt = _prompt(sections.get(Heading.PROMPT, []), problems)
    references = _references(sections.get(Heading.REFERENCES, []), problems)
    return Sidecar(fields, sections, prompt, references, problems)


def _fields(header: list[Line], problems: list[Problem]) -> dict[str, str]:
    fields: dict[str, str] = {}
    for number, line in header:
        if match := _FIELD.match(line):
            name, value = match.group(1).strip(), match.group(2).strip()
            if name in fields and name in _FIELDS:
                problems.append(Problem(f"sets '{name}' twice (line {number})."))
            fields.setdefault(name, value)
    for name in Field:
        if name not in fields:
            problems.append(Problem(f"has no '{name}' field."))
        elif not fields[name]:
            problems.append(Problem(f"leaves '{name}' empty; write unknown if it isn't known."))
    return fields


def _prompt(section: list[Line], problems: list[Problem]) -> str | None:
    """The quoted text of the prompt, without its "> " marks."""
    if not section:
        return None
    lines = "\n".join(line for _, line in section).strip().splitlines()
    # Anything unquoted might be part of the prompt, so don't silently leave it out.
    if any(line and not line.startswith(">") for line in lines):
        problems.append(Problem("has a line in '## Prompt' that doesn't start with '>'; "
                                "quote every line of the prompt."))
        return None
    prompt = "\n".join(line.removeprefix(">").removeprefix(" ") for line in lines).strip()
    if lines and not prompt:  # only ">" lines; a blank section is reported as empty
        problems.append(Problem("leaves '## Prompt' empty; quote the prompt with '>'."))
    return prompt or None


def _references(section: list[Line], problems: list[Problem]) -> list[Reference]:
    content = [(number, line) for number, line in section if line.strip()]
    if not content:
        return []
    if _NO_REFERENCES.match(content[0][1]):
        if any(_REFERENCE.match(line) for _, line in content):
            problems.append(Problem("says '## Reference pictures' has none, then lists some."))
        return []

    references: list[Reference] = []
    for number, line in content:
        if match := _REFERENCE.match(line):
            purpose = re.sub(r"^[\s:–—-]+", "", match.group(3)).strip()
            references.append(Reference(int(match.group(1)), match.group(2).strip(), purpose))
        elif not (line[0] in " \t" and references):  # an indented line goes on an item
            problems.append(Problem(
                f"has a line in '## Reference pictures' that the tools can't read (line "
                f"{number}); write '- None.', or list each picture as {REFERENCE_FORM}."))
            return []

    if [reference.number for reference in references] != list(range(1, len(references) + 1)):
        problems.append(Problem("numbers its reference pictures out of order; number them "
                                "1, 2, 3... in the order they are attached."))
    for reference in references:
        if problem := _path_problem(reference):
            problems.append(Problem(f"reference picture {reference.number}: {problem}"))
        elif not reference.purpose:
            problems.append(Problem(f"doesn't say what reference picture {reference.number} "
                                    f"is for; write it after the path, as in {REFERENCE_FORM}."))
    return references


def _path_problem(reference: Reference) -> str | None:
    path = reference.path
    if not path:
        return "the path is empty."
    if "\\" in path:
        return "use forward slashes in its path."
    if (PurePosixPath(path).is_absolute() or _DRIVE.match(path)
            or ".." in PurePosixPath(path).parts):
        return "give its path from the library root, such as books/..."
    if PurePosixPath(path).suffix.lower() not in IMAGE_SUFFIXES:
        return "its path isn't an image."
    return None


def read(path: Path) -> Sidecar:
    try:
        return parse(path.read_text(encoding="utf-8"))
    except UnicodeDecodeError:
        raise BookError(f"{path} isn't UTF-8 text.") from None
    except OSError as error:
        raise BookError(f"{path} can't be read: {error.strerror or error}") from None


def check(sidecar: Sidecar, root: Path) -> list[Problem]:
    """Every problem with the sidecar, including reference pictures not in the library."""
    missing = [Problem(f"reference picture {reference.number} isn't in the library: "
                       f"{reference.path}", missing_picture=True)
               for reference in sidecar.references
               if _path_problem(reference) is None and not (root / reference.path).is_file()]
    return sidecar.problems + missing


def library_root(path: Path) -> Path | None:
    """The library folder a path is in: the nearest folder above it that holds books/."""
    path = Path(os.path.abspath(path))  # not resolve(), which changes mapped drives
    for folder in path.parents:
        if (folder / BOOKS).is_dir() and path.is_relative_to(folder / BOOKS):
            return folder
    return None


# -- changing a sidecar -----------------------------------------------------------

def update(text: str, fields: Mapping[str, str], notes: Sequence[str] = ()) -> str:
    """The sidecar with these header fields set and these lines added to its Notes.

    Everything else stays as it is, including the line breaks and a byte order mark. A
    note that is already there isn't added twice, and a Notes section that only says
    "- None." is replaced.
    """
    bom = "﻿" if text.startswith("﻿") else ""
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.removeprefix(bom).replace("\r\n", "\n").split("\n")
    headings = {i: match.group(1) for i, line in enumerate(lines)
                if (match := _HEADING.match(line))}
    header_end = min(headings, default=len(lines))

    for name, value in fields.items():
        index = next((i for i in range(header_end) if (match := _FIELD.match(lines[i]))
                      and match.group(1).strip() == name), None)
        if index is None:
            raise BookError(f"the sidecar has no '{name}' field.")
        lines[index] = f"- {name}: {value}".rstrip()

    new = [f"- {note}" for note in notes if f"- {note}" not in lines]
    if new:
        start = next((i for i, name in headings.items() if name == Heading.NOTES), None)
        if start is None:
            raise BookError(f"the sidecar has no '## {Heading.NOTES}' section.")
        end = next((i for i in headings if i > start), len(lines))
        content = [i for i in range(start + 1, end) if lines[i].strip()]
        if [lines[i].strip().lower() for i in content] in (["- none."], ["- none"]):
            lines[content[0]:content[0] + 1] = new
        else:
            after = content[-1] + 1 if content else start + 1
            lines[after:after] = new
    return bom + newline.join(lines)


def write(path: Path, text: str) -> None:
    """Replace a sidecar's text in one step, so it is never left half written."""
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        temporary.write_bytes(text.encode("utf-8"))
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def listed_images(value: str) -> list[str]:
    """The image filenames an "Original image filename" field lists, comma-separated."""
    return [item.strip() for item in value.split(",")
            if PurePosixPath(item.strip()).suffix.lower() in IMAGE_SUFFIXES]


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


def template(*, title: str, entity: str, depicts: str, progress: str, prepared: date,
             prompt_model: str, notes: list[str]) -> str:
    """A new sidecar: the fields the tools know filled in, the agent's sections empty."""
    values = {Field.ENTITY: entity, Field.DEPICTS: depicts, Field.PROGRESS: progress,
              Field.PREPARED: prepared.isoformat(), Field.PROMPT_MODEL: prompt_model,
              **NEW_FIELDS}
    lines = [f"# Image prompt: {title}", ""]
    lines += [f"- {name}: {values[name]}".rstrip() for name in Field]
    for heading in Heading:
        lines += ["", f"## {heading}"]
        if heading is Heading.NOTES:
            lines += [f"- {note}" for note in notes]
    return "\n".join(lines) + "\n"

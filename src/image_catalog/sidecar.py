"""Prompt sidecars: the <image>.prompt.md file beside each image in pics/.

Each catalogue's image skill describes the format for agents. A sidecar is Markdown: a
"# Image prompt: ..." title, header fields as "- Name: value" lines, then "## " sections,
both as the catalogue's template lists them (catalog.py). The tools read only its form,
never judge what it says:

- every header field and section of the template is there, and none is empty;
- Keywords is "none", or the keywords the image was made with, such as "modern,
  skimpy", so the tools can tell those images apart without reading the notes;
- the prompt is quoted with ">" on every line, so it can't be mixed up with notes;
- the reference pictures, sent with the prompt, are a numbered list of paths from the
  catalogue's root, in the order they are attached, or "None".

The tools create a sidecar and read it, but never change it; after that, only agents do.
Whether its image is made or imported shows in where the image is: waiting in
_incoming/images/ under the sidecar's name, or beside it in pics/.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path, PurePosixPath

from image_catalog.catalog import NO_KEYWORDS, Catalog, Field, Heading
from image_catalog.errors import CatalogError
from image_catalog.layout import IMAGE_SUFFIXES

# What a new sidecar says about the image it doesn't have yet. The agent fills these in
# with what the user or the tool reports, once the image is made.
NEW_FIELDS: dict[str, str] = {Field.IMAGE_MODEL: "not supplied yet", Field.COST: "not supplied"}
# What a sidecar says about an image Codex makes, which reports neither. sidecar make
# makes an image with Codex only from a sidecar that says this.
CODEX_FIELDS: dict[str, str] = {
    Field.IMAGE_MODEL: "not reported (Codex's built-in image tool)",
    Field.COST: "Codex limits or credits of the user's ChatGPT plan; amount not reported",
}

_HEADING = re.compile(r"^## (.+?)[ \t]*$")
_FIELD = re.compile(r"^- ([^:]+):[ \t]*(.*)$")
_REFERENCE = re.compile(r"^(\d+)\.[ \t]+`([^`]*)`(.*)$")
_NO_REFERENCES = re.compile(r"^(?:- )?(?:none|unknown)\b", re.IGNORECASE)
_DRIVE = re.compile(r"^[A-Za-z]:")

type Line = tuple[int, str]  # (line number, text)


@dataclass(frozen=True)
class Reference:
    """A picture sent with the prompt."""

    number: int
    path: str  # as written: from the catalogue's root, with forward slashes
    purpose: str


@dataclass(frozen=True)
class Problem:
    """Something that keeps the tools from using a sidecar as it is."""

    text: str  # a sentence that follows the sidecar's path in a report
    missing_picture: bool = False  # a reference picture that isn't in the catalogue


@dataclass(frozen=True)
class Sidecar:
    fields: dict[str, str]  # every "- Name: value" line before the first section
    sections: dict[str, list[Line]]  # each section's lines; the first one if repeated
    prompt: str | None  # None if it can't be read
    references: list[Reference]
    problems: list[Problem]  # of its form; check() also looks for the pictures
    keywords: frozenset[str] | None = None  # None if Keywords can't be read


def reference_form(catalog: Catalog) -> str:
    """How a reference picture is listed, for messages."""
    return f"1. `{catalog.content}/<path to the picture>`: what it's for"


def parse(text: str, catalog: Catalog) -> Sidecar:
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
                if name in catalog.headings:
                    problems.append(Problem(f"has two '## {name}' sections (line {number})."))
                current = []  # the first one counts
            else:
                current = sections[name] = []
        else:
            current.append((number, line))

    fields = _fields(header, catalog, problems)
    keywords = _keywords(fields.get(Field.KEYWORDS), catalog, problems)
    for heading in catalog.headings:
        if heading not in sections:
            problems.append(Problem(f"has no '## {heading}' section."))
        elif not any(line.strip() for _, line in sections[heading]):
            fill = ("quote the prompt with '>'" if heading == Heading.PROMPT
                    else "write '- None.' if there is nothing for it")
            problems.append(Problem(f"leaves '## {heading}' empty; {fill}."))
    prompt = _prompt(sections.get(Heading.PROMPT, []), problems)
    references = _references(sections.get(Heading.REFERENCES, []), catalog, problems)
    return Sidecar(fields, sections, prompt, references, problems, keywords)


def _fields(header: list[Line], catalog: Catalog, problems: list[Problem]) -> dict[str, str]:
    fields: dict[str, str] = {}
    for number, line in header:
        if match := _FIELD.match(line):
            name, value = match.group(1).strip(), match.group(2).strip()
            if name in fields and name in catalog.fields:
                problems.append(Problem(f"sets '{name}' twice (line {number})."))
            fields.setdefault(name, value)
    for name in catalog.fields:
        if name not in fields:
            problems.append(Problem(f"has no '{name}' field."))
        elif not fields[name]:
            fill = (f"write {NO_KEYWORDS} if the image has none" if name == Field.KEYWORDS
                    else "write unknown if it isn't known")
            problems.append(Problem(f"leaves '{name}' empty; {fill}."))
    return fields


def _keywords(value: str | None, catalog: Catalog,
              problems: list[Problem]) -> frozenset[str] | None:
    """The keywords in Keywords: "none", or keywords separated by commas."""
    if not value:  # missing or empty, which _fields reports
        return None
    words = [word.strip() for word in value.split(",")]
    if words == [NO_KEYWORDS]:
        return frozenset()
    if all(word in catalog.keywords for word in words) and len(set(words)) == len(words):
        return frozenset(words)
    problems.append(Problem(
        f"has '- {Field.KEYWORDS}: {value}', which the tools can't read; write "
        f"{NO_KEYWORDS}, or the keywords the image was made with, separated by commas "
        f"({', '.join(catalog.keywords)})."))
    return None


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


def _references(section: list[Line], catalog: Catalog,
                problems: list[Problem]) -> list[Reference]:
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
                f"{number}); write '- None.', or list each picture as "
                f"{reference_form(catalog)}."))
            return []

    if [reference.number for reference in references] != list(range(1, len(references) + 1)):
        problems.append(Problem("numbers its reference pictures out of order; number them "
                                "1, 2, 3... in the order they are attached."))
    for reference in references:
        if problem := _path_problem(reference, catalog):
            problems.append(Problem(f"reference picture {reference.number}: {problem}"))
        elif not reference.purpose:
            problems.append(Problem(f"doesn't say what reference picture {reference.number} "
                                    f"is for; write it after the path, as in "
                                    f"{reference_form(catalog)}."))
    return references


def _path_problem(reference: Reference, catalog: Catalog) -> str | None:
    path = reference.path
    if not path:
        return "the path is empty."
    if "\\" in path:
        return "use forward slashes in its path."
    if (PurePosixPath(path).is_absolute() or _DRIVE.match(path)
            or ".." in PurePosixPath(path).parts):
        return f"give its path from the {catalog.name} root, such as {catalog.content}/..."
    if PurePosixPath(path).suffix.lower() not in IMAGE_SUFFIXES:
        return "its path isn't an image."
    return None


def read(path: Path, catalog: Catalog) -> Sidecar:
    try:
        return parse(path.read_text(encoding="utf-8"), catalog)
    except UnicodeDecodeError:
        raise CatalogError(f"{path} isn't UTF-8 text.") from None
    except OSError as error:
        raise CatalogError(f"{path} can't be read: {error.strerror or error}") from None


def check(sidecar: Sidecar, root: Path, catalog: Catalog) -> list[Problem]:
    """Every problem with the sidecar, including reference pictures not in the catalogue."""
    missing = [Problem(f"reference picture {reference.number} isn't in the {catalog.name}: "
                       f"{reference.path}", missing_picture=True)
               for reference in sidecar.references
               if _path_problem(reference, catalog) is None
               and not (root / reference.path).is_file()]
    return sidecar.problems + missing


# -- new sidecars -----------------------------------------------------------------

def keywords_line(keywords: Iterable[str], catalog: Catalog) -> str:
    """What Keywords says for these keywords, such as "modern, skimpy", or "none"."""
    chosen = set(keywords)
    return ", ".join(word for word in catalog.keywords if word in chosen) or NO_KEYWORDS


def template(catalog: Catalog, *, title: str, values: Mapping[str, str], prepared: date,
             prompt_model: str, codex: bool, notes: list[str],
             keywords: Iterable[str] = ()) -> str:
    """A new sidecar: the fields the tools know filled in, the agent's sections empty.
    `values` gives the catalogue's own fields. With `codex`, its image is to be made with
    Codex."""
    every: dict[str, str] = {**values, Field.KEYWORDS: keywords_line(keywords, catalog),
             Field.PREPARED: prepared.isoformat(), Field.PROMPT_MODEL: prompt_model,
             **(CODEX_FIELDS if codex else NEW_FIELDS)}
    lines = [f"# Image prompt: {title}", ""]
    lines += [f"- {name}: {every[name]}".rstrip() for name in catalog.fields]
    for heading in catalog.headings:
        lines += ["", f"## {heading}"]
        if heading == Heading.NOTES:
            lines += [f"- {note}" for note in notes]
    return "\n".join(lines) + "\n"

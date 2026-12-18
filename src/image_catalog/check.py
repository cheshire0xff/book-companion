"""What every catalogue's check shares: findings and their report, and the rules about
images, which work the same in every catalogue.

A catalogue's check walks its own content folder and reports with its own codes, each with
a severity (a `Kind`). The shared rules (folder names, what a pics/ holds, and what waits
in _incoming/) report with the catalogue's codes and fixes, which it passes in
`ImageRules`. A check only reads: it never moves, fixes or deletes anything.
"""

from __future__ import annotations

import textwrap
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Protocol

from image_catalog import sidecar
from image_catalog.catalog import Catalog
from image_catalog.errors import CatalogError
from image_catalog.layout import IMAGE_SUFFIXES, INCOMING, PICS, PROMPT_SUFFIX, SLUG, slugify

# What to do about a reference picture that isn't there, in any catalogue.
REFERENCE_FIX = ("If the picture was moved or renamed, correct its path in "
                 "'## Reference pictures'; if it's gone, ask the user.")


class Severity(StrEnum):
    ERROR = "error"  # a tool or skill can't use this as it is
    WARNING = "warning"  # against the catalogue's conventions; it works, but take a look
    WAITING = "waiting"  # not a problem: something to import or generate next


class Kind(Protocol):
    """What kind of finding this is: a member of a catalogue's own Code enum."""

    @property
    def severity(self) -> Severity: ...


@dataclass(frozen=True)
class Rule:
    severity: Severity
    description: str  # what the check reports, in one line; the check's --help lists it


@dataclass(frozen=True)
class Finding[C: Kind]:
    code: C
    path: Path  # the file or folder concerned
    problem: str  # what is wrong, as a sentence; the report shows the path before it
    fix: str  # what to do about it, as a sentence

    @property
    def severity(self) -> Severity:
        return self.code.severity


@dataclass(frozen=True)
class Group[C: Kind]:
    """The findings of one part of the catalogue, such as a series or a collection."""

    name: str  # the folder, relative to the catalogue's root
    findings: list[Finding[C]]


@dataclass(frozen=True)
class Report[C: Kind]:
    root: Path
    groups: list[Group[C]]

    @property
    def findings(self) -> list[Finding[C]]:
        return [finding for group in self.groups for finding in group.findings]

    def count(self, severity: Severity) -> int:
        return sum(1 for finding in self.findings if finding.severity is severity)


def relative(root: Path, path: Path) -> str:
    """A path as the report shows it: relative to the catalogue's root, with forward
    slashes, so that a command in a fix runs as printed from the root."""
    return path.relative_to(root).as_posix()


# -- the rules every catalogue shares ------------------------------------------------

@dataclass(frozen=True)
class ImageRules[C: Kind]:
    """How a catalogue reports the shared rules: its own code for each, and the fixes that
    name its own skill and command."""

    catalog: Catalog
    slug: C  # a folder named other than a slug
    image_without_prompt: C
    bad_sidecar: C
    missing_reference: C
    pending_prompt: C  # a sidecar whose image isn't imported yet
    stray_file: C  # in pics/ or _incoming/
    incoming: C  # waiting in _incoming/
    unprompted_fix: str  # for an image without its sidecar
    sidecar_fix: str  # for a sidecar the sidecar check reports
    pending_fix: str  # for a sidecar whose image isn't imported yet
    reference_fix: str = REFERENCE_FIX


def check_slug[C: Kind](folder: Path, rules: ImageRules[C],
                        name: str | None = None) -> list[Finding[C]]:
    """A folder named other than a slug. `name` is the part of its name that must be one,
    if not all of it, such as a volume's name after its number."""
    name = folder.name if name is None else name
    if SLUG.fullmatch(name):
        return []
    prefix = folder.name.removesuffix(name)
    return [Finding(rules.slug, folder, "not a lowercase, hyphen-separated slug.",
                    f"Rename it {prefix}{slugify(name)}, if the user agrees.")]


def check_pics[C: Kind](root: Path, pics: Path, rules: ImageRules[C]) -> list[Finding[C]]:
    """What a pics/ holds: images with their sidecars, and nothing else."""
    files = sorted(path for path in pics.iterdir()
                   if path.is_file() and not path.name.startswith("."))
    image_stems = {path.stem for path in files if path.suffix.lower() in IMAGE_SUFFIXES}
    prompt_stems = {path.name.removesuffix(PROMPT_SUFFIX) for path in files
                    if path.name.endswith(PROMPT_SUFFIX)}
    found: list[Finding[C]] = []
    for path in files:
        if path.suffix.lower() in IMAGE_SUFFIXES:
            if path.stem not in prompt_stems:
                found.append(Finding(
                    rules.image_without_prompt, path,
                    f"has no {path.stem}{PROMPT_SUFFIX} sidecar.", rules.unprompted_fix))
        elif path.name.endswith(PROMPT_SUFFIX):
            found += _sidecar(root, path, rules)
            if path.name.removesuffix(PROMPT_SUFFIX) not in image_stems:
                found.append(Finding(
                    rules.pending_prompt, path,
                    "a prompt prepared; its image is not imported yet.", rules.pending_fix))
        else:
            found.append(Finding(rules.stray_file, path,
                                 f"neither an image nor a {PROMPT_SUFFIX} sidecar.",
                                 f"Move it out of {PICS}/."))
    return found


def _sidecar[C: Kind](root: Path, path: Path, rules: ImageRules[C]) -> list[Finding[C]]:
    """Each problem with a sidecar's form, never with what it says."""
    catalog = rules.catalog
    try:
        problems = sidecar.check(sidecar.read(path, catalog), root, catalog)
    except CatalogError as exc:
        return [Finding(rules.bad_sidecar, path, str(exc).removeprefix(f"{path} "),
                        rules.sidecar_fix)]
    return [Finding(rules.missing_reference, path, problem.text, rules.reference_fix)
            if problem.missing_picture
            else Finding(rules.bad_sidecar, path, problem.text, rules.sidecar_fix)
            for problem in problems]


@dataclass(frozen=True)
class Waiting:
    """A kind of file that waits in its own folder in _incoming/ to be imported."""

    folder: str  # in _incoming/, such as images
    suffixes: frozenset[str]
    one: str  # what one of them is called, with its article, such as "an image"
    many: str  # what several are called, such as "images"
    fix: str  # how to import one


def check_incoming[C: Kind](incoming: Path, kinds: Sequence[Waiting],
                            rules: ImageRules[C]) -> list[Finding[C]]:
    """What waits in _incoming/ to be imported, and anything else there."""
    by_folder = {kind.folder: kind for kind in kinds}
    folders = " and ".join(f"{kind.folder}/" for kind in kinds)
    moves = " and ".join(f"{kind.many} into {INCOMING}/{kind.folder}/" for kind in kinds)
    found: list[Finding[C]] = []
    for entry in _visible(incoming):
        kind = by_folder.get(entry.name) if entry.is_dir() else None
        if kind is None:
            found.append(Finding(rules.stray_file, entry, f"{INCOMING}/ holds only {folders}.",
                                 f"Move {moves}."))
            continue
        for path in _visible(entry):
            if path.is_file() and path.suffix.lower() in kind.suffixes:
                found.append(Finding(rules.incoming, path,
                                     f"{kind.one} waiting to be imported.", kind.fix))
            else:
                found.append(Finding(rules.stray_file, path, f"not {kind.one}.",
                                     f"Move it out of {INCOMING}/{entry.name}/."))
    return found


def _visible(directory: Path) -> list[Path]:
    """A folder's entries, sorted, without hidden ones such as .gitkeep."""
    if not directory.is_dir():
        return []
    return sorted(path for path in directory.iterdir() if not path.name.startswith("."))


# -- the report -------------------------------------------------------------------

def severity_headings(catalog: Catalog) -> dict[Severity, str]:
    return {
        Severity.ERROR: "errors: a tool or skill can't use this as it is; the exit status is "
                        "then 1",
        Severity.WARNING: f"warnings: against the {catalog.name}'s conventions; it works, but "
                          "take a look",
        Severity.WAITING: "waiting: not a problem, but something to import or generate next",
    }


def check_epilog[K](catalog: Catalog, rules: Mapping[K, Rule], notes: str) -> str:
    """Every rule of a check, by severity in the order of `rules`, then the notes. A
    severity no rule has is left out."""
    headings = severity_headings(catalog)
    lines: list[str] = []
    for severity in Severity:
        shown = [rule for rule in rules.values() if rule.severity is severity]
        if not shown:
            continue
        lines.append(headings[severity])
        for rule in shown:
            lines += textwrap.wrap(rule.description, width=79, initial_indent="  - ",
                                   subsequent_indent="    ", break_on_hyphens=False)
        lines.append("")
    return "\n".join(lines) + "\n" + notes


def _plural(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 or word == 'waiting' else 's'}"


def render[C: Kind](report: Report[C], catalog: Catalog) -> str:
    """The report, errors first within each group, then warnings, then what is waiting."""
    rank = {severity: index for index, severity in enumerate(Severity)}
    lines = [f"{catalog.name.capitalize()} check of {report.root} (nothing is changed)"]
    for group in report.groups:
        lines += ["", f"## {group.name}"]
        if not group.findings:
            lines.append("  ok")
        lines += [f"  {finding.severity:<8} {relative(report.root, finding.path)}: "
                  f"{finding.problem} {finding.fix}"
                  for finding in sorted(group.findings, key=lambda f: rank[f.severity])]
    counts = ", ".join(_plural(report.count(severity), severity) for severity in Severity)
    lines += ["", f"Result: {counts}"]
    return "\n".join(lines)

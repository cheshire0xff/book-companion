"""gallery check: walk the whole gallery and report what the tools and skills can't use as
it is, grouped by collection.

It only reads: it never moves, fixes or deletes anything. Most of its rules work as in
every catalogue (image_catalog.check): folder names, what a subject's pics/ holds, and
what waits in _incoming/. Its own rules are that images sit two levels down, in
gallery/<collection>/<subject>/pics/: it reports a pics/ folder at any other depth, where
the viewer wouldn't show its images; and that a subject holds something: it reports a
subject folder without a single file, such as one left behind when its only image was
rejected, which the viewer would show as a subject without images.
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path

from gallery.catalog import CONTENT, GALLERY
from image_catalog import check
from image_catalog.check import Rule, Severity, Waiting, check_incoming, check_pics, check_slug
from image_catalog.errors import CatalogError
from image_catalog.layout import IMAGE_SUFFIXES, INCOMING, INCOMING_IMAGES, PICS, subdirs


class Code(StrEnum):
    """What kind of finding this is: a stable id, for tests and for agents. RULES says
    what each one means."""

    SLUG = "slug"
    MISPLACED_PICS = "misplaced-pics"
    EMPTY_SUBJECT = "empty-subject"
    IMAGE_WITHOUT_PROMPT = "image-without-prompt"
    BAD_SIDECAR = "bad-sidecar"
    MISSING_REFERENCE = "missing-reference"
    PENDING_PROMPT = "pending-prompt"
    STRAY_FILE = "stray-file"
    INCOMING = "incoming"

    @property
    def severity(self) -> Severity:
        return RULES[self].severity


# Every rule of the check, in the order --help lists them (by severity, then this order).
RULES: dict[Code, Rule] = {
    Code.SLUG: Rule(
        Severity.WARNING,
        "a collection or subject folder whose name isn't a lowercase, hyphen-separated slug"),
    Code.MISPLACED_PICS: Rule(
        Severity.WARNING,
        "a pics/ folder anywhere but directly in a subject, as in "
        "gallery/<collection>/<subject>/pics/; the viewer doesn't look in it"),
    Code.EMPTY_SUBJECT: Rule(
        Severity.WARNING,
        "a subject folder without a single file in it (no image, prompt or description), "
        "such as one left behind when its only image was rejected"),
    Code.IMAGE_WITHOUT_PROMPT: Rule(
        Severity.WARNING, "an image in pics/ without its <name>.prompt.md sidecar"),
    Code.BAD_SIDECAR: Rule(
        Severity.WARNING,
        "a .prompt.md sidecar in pics/ that gallery sidecar check reports: a header field or "
        "section of the template missing or empty, a prompt line not quoted with '>', or "
        "reference pictures it can't read"),
    Code.MISSING_REFERENCE: Rule(
        Severity.WARNING,
        "a reference picture listed in a sidecar in pics/ that isn't in the gallery, such as "
        "one moved or renamed"),
    Code.PENDING_PROMPT: Rule(
        Severity.WAITING, "a .prompt.md sidecar in pics/ whose image isn't imported yet"),
    Code.STRAY_FILE: Rule(
        Severity.WARNING,
        "a file in pics/ that is neither an image nor a sidecar, or anything in _incoming/ "
        "but images in images/"),
    Code.INCOMING: Rule(
        Severity.WAITING, "an image in _incoming/images/, waiting to be imported"),
}

# A finding, a collection's findings and the report, with the gallery's codes
Finding = check.Finding[Code]
Group = check.Group[Code]
Report = check.Report[Code]

# The rules every catalogue shares, with the gallery's codes and fixes
IMAGE_RULES = check.ImageRules(
    GALLERY, slug=Code.SLUG, image_without_prompt=Code.IMAGE_WITHOUT_PROMPT,
    bad_sidecar=Code.BAD_SIDECAR, missing_reference=Code.MISSING_REFERENCE,
    pending_prompt=Code.PENDING_PROMPT, stray_file=Code.STRAY_FILE, incoming=Code.INCOMING,
    unprompted_fix="Write one from the information available, marking unknowns as unknown "
                   "(the gallery skill, section 4).",
    sidecar_fix="Correct it following the template in the gallery skill's section 2; "
                "gallery sidecar check lists every problem.",
    pending_fix="Make the image from it, save it in _incoming/images/ and import it with "
                "the gallery skill.")

WAITING = (Waiting(INCOMING_IMAGES, IMAGE_SUFFIXES, "an image", "images",
                   "Import it with the gallery skill."),)


def check_gallery(root: Path) -> Report:
    """Check the gallery in `root`, the folder that holds gallery/."""
    if not (root / CONTENT).is_dir():
        raise CatalogError(f"{root} has no {CONTENT}/ folder. Run the check in your gallery "
                           "folder, or pass the gallery's path.")
    groups = [Group(check.relative(root, collection), _collection(root, collection))
              for collection in subdirs(root / CONTENT)]
    incoming = check_incoming(root / INCOMING, WAITING, IMAGE_RULES)
    return Report(root, groups + ([Group(INCOMING, incoming)] if incoming else []))


def _collection(root: Path, collection: Path) -> list[Finding]:
    if collection.name == PICS:
        return [_misplaced(collection)]
    found = check_slug(collection, IMAGE_RULES)
    for subject in subdirs(collection):
        if subject.name == PICS:
            found.append(_misplaced(subject))
            continue
        found += check_slug(subject, IMAGE_RULES)
        if _holds_nothing(subject):
            found.append(Finding(Code.EMPTY_SUBJECT, subject,
                                 "an empty subject: no image, prompt or description.",
                                 "Delete the folder, if the user agrees."))
        if (subject / PICS).is_dir():
            found += check_pics(root, subject / PICS, IMAGE_RULES)
        for inner in subdirs(subject):
            if inner.name != PICS:
                found += _pics_below(inner)
    return found


def _holds_nothing(folder: Path) -> bool:
    """Whether a folder has no files, in it or in its folders, but hidden ones; so
    deleting it loses nothing."""
    return not any(path.is_file() and not path.name.startswith(".")
                   for path in folder.rglob("*"))


def _pics_below(folder: Path) -> list[Finding]:
    """The pics/ folders anywhere in a folder below a subject, such as its pics/ put one
    level too deep."""
    found: list[Finding] = []
    for inner in subdirs(folder):
        found += [_misplaced(inner)] if inner.name == PICS else _pics_below(inner)
    return found


def _misplaced(folder: Path) -> Finding:
    return Finding(Code.MISPLACED_PICS, folder,
                   f"a {PICS}/ folder outside a subject; images go in "
                   f"{CONTENT}/<collection>/<subject>/{PICS}/.",
                   "Move what it holds into a subject's pics/, if the user agrees.")

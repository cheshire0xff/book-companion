"""What the library check reports: findings, each with a path and what to do about it.

Findings, reports and the rules about images work the same in every catalogue
(image_catalog.check); the codes and the rules' descriptions are the library's.
"""

from __future__ import annotations

from enum import StrEnum

from book_companion.core.sidecar import LIBRARY
from image_catalog import check
from image_catalog.check import Rule as Rule
from image_catalog.check import Severity as Severity
from image_catalog.check import relative as relative


class Code(StrEnum):
    """What kind of finding this is: a stable id, for tests and for agents. RULES says
    what each one means."""

    # layout
    LEFTOVER_BOOK = "leftover-book"
    OLD_BOOKS_FOLDER = "old-books-folder"
    UNKNOWN_FOLDER = "unknown-folder"
    SLUG = "slug"
    # books
    NO_VOLUMES = "no-volumes"
    VOLUME_NUMBER = "volume-number"
    MISSING_FILE = "missing-file"
    EMPTY_FILE = "empty-file"
    UNREADABLE_BOOK = "unreadable-book"
    STRUCTURE = "structure"
    STRAY_PROGRESS = "stray-progress"
    # reading progress and memory
    NO_PROGRESS = "no-progress"
    BAD_PROGRESS = "bad-progress"
    EARLY_MEMORY = "early-memory"
    # entities
    NO_DESCRIPTION = "no-description"
    IMAGE_WITHOUT_PROMPT = "image-without-prompt"
    BAD_SIDECAR = "bad-sidecar"
    MISSING_REFERENCE = "missing-reference"
    PENDING_PROMPT = "pending-prompt"
    # files where they don't belong, and files to import
    STRAY_FILE = "stray-file"
    INCOMING = "incoming"

    @property
    def severity(self) -> Severity:
        return RULES[self].severity


# Every rule of the check, in the order --help lists them (by severity, then this order).
RULES: dict[Code, Rule] = {
    Code.LEFTOVER_BOOK: Rule(
        Severity.ERROR,
        "a book folder (with book-html/ or source.epub) directly in an author's or a series' "
        "folder, instead of in volumes/ or standalone/"),
    Code.OLD_BOOKS_FOLDER: Rule(
        Severity.ERROR, "a series' books/ folder, the old name of volumes/"),
    Code.UNKNOWN_FOLDER: Rule(
        Severity.WARNING,
        "a folder in an author's folder that is neither standalone/, a book, nor a series "
        "(with volumes/ or reading-progress.md)"),
    Code.SLUG: Rule(
        Severity.WARNING,
        "an author, series, volume, standalone book or entity folder whose name isn't a "
        "lowercase, hyphen-separated slug (for a volume, the name after its number)"),
    Code.NO_VOLUMES: Rule(
        Severity.ERROR, "a series without volumes/, or with no folders in it"),
    Code.VOLUME_NUMBER: Rule(
        Severity.ERROR,
        "a folder in volumes/ without a number prefix (01-...), or with another volume's "
        "number; hidden folders count too, as book-search loads them"),
    Code.MISSING_FILE: Rule(
        Severity.ERROR,
        "a book (a series volume or a standalone book) without source.epub, book.txt, "
        "book-html/ or metadata.md"),
    Code.EMPTY_FILE: Rule(Severity.ERROR, "an empty book.txt"),
    Code.UNREADABLE_BOOK: Rule(
        Severity.ERROR,
        "a book-html/ that book-search can't read (no .opf, spine or toc.ncx, or XHTML that "
        "doesn't parse), or in whose text it finds none of the contents' items"),
    Code.STRUCTURE: Rule(
        Severity.WARNING,
        "a caveat that book-search check reports for a book: no numbered chapters, a chapter "
        "number used twice, gaps in the numbering, contents items or spine files it can't "
        "find, or no contents page"),
    Code.STRAY_PROGRESS: Rule(
        Severity.WARNING, "a reading-progress.md inside a series volume, which the tools ignore"),
    Code.NO_PROGRESS: Rule(
        Severity.ERROR, "a series or standalone book without reading-progress.md"),
    Code.BAD_PROGRESS: Rule(
        Severity.ERROR,
        "a reading-progress.md with invalid front matter, or one naming a story point the "
        "books don't have: a volume more than one past the last imported one, a chapter or "
        "section that volume lacks, a chapter without the part its book needs, or a volume "
        "in a standalone book (checked once every volume can be read)"),
    Code.EARLY_MEMORY: Rule(
        Severity.WARNING,
        "a book memory (chapters.md, chapters-condensed.md or reference.md) of a book that "
        "reading-progress.md doesn't record as finished: a spoiler risk"),
    Code.NO_DESCRIPTION: Rule(Severity.WARNING, "an entity folder without description.md"),
    Code.IMAGE_WITHOUT_PROMPT: Rule(
        Severity.WARNING, "an image in pics/ without its <name>.prompt.md sidecar"),
    Code.BAD_SIDECAR: Rule(
        Severity.WARNING,
        "a .prompt.md sidecar in pics/ that book-library sidecar check reports: a header "
        "field or section of the template missing or empty, a prompt line not quoted with "
        "'>', or reference pictures it can't read"),
    Code.MISSING_REFERENCE: Rule(
        Severity.WARNING,
        "a reference picture listed in a sidecar in pics/ that isn't in the library, such as "
        "one moved or renamed"),
    Code.PENDING_PROMPT: Rule(
        Severity.WAITING, "a .prompt.md sidecar in pics/ whose image isn't imported yet"),
    Code.STRAY_FILE: Rule(
        Severity.WARNING,
        "a file in pics/ that is neither an image nor a sidecar, or anything in _incoming/ "
        "but EPUBs in epubs/ and images in images/"),
    Code.INCOMING: Rule(
        Severity.WAITING,
        "an EPUB in _incoming/epubs/ or an image in _incoming/images/, waiting to be imported"),
}


# A finding, a series' findings and the report, with the library's codes
Finding = check.Finding[Code]
Group = check.Group[Code]
Report = check.Report[Code]

# The rules every catalogue shares, with the library's codes and fixes
IMAGE_RULES = check.ImageRules(
    LIBRARY, slug=Code.SLUG, image_without_prompt=Code.IMAGE_WITHOUT_PROMPT,
    bad_sidecar=Code.BAD_SIDECAR, missing_reference=Code.MISSING_REFERENCE,
    pending_prompt=Code.PENDING_PROMPT, stray_file=Code.STRAY_FILE, incoming=Code.INCOMING,
    unprompted_fix="Write one from the information available, marking unknowns as unknown "
                   "(book-images, importing step 3).",
    sidecar_fix="Correct it following the template in book-images section 2; "
                "book-library sidecar check lists every problem.",
    pending_fix="Generate the image from it, save it in _incoming/images/ and import it "
                "with book-images.")
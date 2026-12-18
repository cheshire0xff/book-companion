"""book-library: commands over the whole library.

check walks the library and reports, one line each, what the tools and skills can't
use as it is, with its path and what to do about it, grouped by series. sidecar new
creates a prompt sidecar for book-images, sidecar check checks sidecars' form, sidecar
make makes a sidecar's image, sidecar import moves an image into its sidecar's pics/, and
sidecar reject keeps a rejected image and its sidecar in _rejected/. All but check and
sidecar new work as in every catalogue (image_catalog.cli).
"""

from __future__ import annotations

import argparse
import os
import sys
from enum import StrEnum
from pathlib import Path

from book_companion.core.errors import BookError
from book_companion.core.sidecar import LIBRARY, Keyword
from book_companion.library.check import check_library
from book_companion.library.findings import RULES, Report, Severity
from book_companion.library.sidecars import NewSidecar, create
from image_catalog import check
from image_catalog.cli import (
    FORMATTER,
    Program,
    SidecarCommand,
    add_sidecar_commands,
    add_sidecar_parser,
    run_sidecar,
    utf8_streams,
)

PROGRAM = Program("book-library", LIBRARY, "book-images")

CHECK_NOTES = """\
not checked:
  what metadata.md, description.md, book memories and review.md say (only
  whether they are there); whether what a prompt sidecar says is right (only
  its form, as book-library sidecar check reports it); whether source.epub is
  a valid EPUB; folders whose names start with . or _ (except in volumes/);
  anything outside books/ and _incoming/.

The check only reads: it never moves, fixes or deletes anything. It shows no
book titles or text, only paths, counts and chapter numbers. Paths are
relative to the library folder, so the commands it suggests run from there.

exit status: 0 without errors, 1 with errors, 2 if the folder has no books/.
"""

NEW_EPILOG = """\
It fills in the entity (from the title of its description.md), the reading
progress (from the front matter of the series' or book's reading-progress.md)
and today's date. It names the file after the next version of NAME in pics/ or
_incoming/images/, such as valka-portrait-v05.prompt.md, never overwrites a
file, and prints its path.

Image model and Cost say "not supplied yet" until the image is made; then the
agent writes what the user or the tool reports. With --codex, they say what
Codex reports, which is nothing: book-library sidecar make makes an image
with Codex only from a sidecar that says so, and with the manual page only
from one that doesn't.

Keywords lists each --keyword given, such as "modern, skimpy", or says "none".

It leaves the sections only an agent can write empty, and book-library sidecar
check reports them until they are filled in.

exit status: 0 if the sidecar was created, 2 if not.
"""


def check_epilog() -> str:
    """Every rule of the check, by severity, from RULES, then the notes."""
    return check.check_epilog(LIBRARY, RULES, CHECK_NOTES)


class Command(StrEnum):
    CHECK = "check"
    SIDECAR = "sidecar"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="book-library",
                                     description="Commands over the whole library.")
    sub = parser.add_subparsers(dest="command", required=True)
    check_parser = sub.add_parser(
        Command.CHECK, help="report what the tools and skills can't use as it is",
        description="Walk the whole library and report, one line each, what the tools and "
                    "skills can't use as it is, with what to do about it.",
        epilog=check_epilog(), formatter_class=FORMATTER)
    check_parser.add_argument("library", type=Path, nargs="?", default=Path("."),
                              help="the library folder, the one that holds books/ "
                                   "(default: the current folder)")

    actions = add_sidecar_parser(sub, PROGRAM)
    new = actions.add_parser(
        SidecarCommand.NEW, help="create a sidecar for an entity's next image",
        description="Create a sidecar for an entity's next image, with what the library "
                    "already knows filled in.",
        epilog=NEW_EPILOG, formatter_class=FORMATTER)
    new.add_argument("entity", type=Path,
                     help="the entity's folder, such as books/<author>/<series>/characters/"
                          "<name>")
    new.add_argument("name", help="the image's name without a version, such as "
                                  "valka-portrait")
    new.add_argument("--title", required=True,
                     help="a short description, for the '# Image prompt:' title")
    new.add_argument("--depicts", default="",
                     help="the story point the image shows, such as 'volume 1, chapter 46', "
                          "or 'current reading progress'")
    new.add_argument("--prompt-model", default="unknown",
                     help="the model writing the prompt, only if known for certain "
                          "(default: unknown)")
    new.add_argument("--set", dest="in_set", metavar="N/M",
                     help="one of several images made together, such as 2/5; adds a line "
                          "about it to Notes")
    new.add_argument("--codex", action="store_true",
                     help="the image is to be made with Codex; fills in Image model and Cost")
    new.add_argument("--keyword", dest="keywords", action="append", default=[],
                     type=Keyword, choices=list(Keyword),
                     help="a keyword the request used; give it once for each keyword "
                          "(default: Keywords says none)")
    add_sidecar_commands(actions, PROGRAM)
    return parser


def render(report: Report) -> str:
    """The report, errors first within each group, then warnings, then what is waiting."""
    return check.render(report, LIBRARY)


def _new(args: argparse.Namespace) -> Path:
    details = NewSidecar(args.title, args.depicts, args.prompt_model, args.in_set,
                         args.codex, tuple(args.keywords))
    return create(args.entity, args.name, details)


def main(argv: list[str] | None = None) -> int:
    utf8_streams()
    args = build_parser().parse_args(argv)
    if args.command == Command.SIDECAR:
        return run_sidecar(args, LIBRARY, _new)
    # abspath, not resolve(), as for book-search targets: it keeps mapped drives as given
    root = Path(os.path.abspath(args.library))
    try:
        report = check_library(root)
    except BookError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(render(report))
    return 1 if report.count(Severity.ERROR) else 0

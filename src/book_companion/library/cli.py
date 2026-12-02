"""book-library: commands over the whole library.

check walks the library and reports, one line each, what the tools and skills can't
use as it is, with its path and what to do about it, grouped by series. sidecar new
creates a prompt sidecar for book-images, sidecar check checks sidecars' form, and
sidecar generated and sidecar import record what happens to the image.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import textwrap
from enum import StrEnum
from pathlib import Path

from book_companion.core.cli import FORMATTER, utf8_streams
from book_companion.core.errors import BookError
from book_companion.library.check import check_library
from book_companion.library.findings import RULES, Report, Severity, relative
from book_companion.library.sidecars import (
    Generated,
    Import,
    NewSidecar,
    as_json,
    check,
    create,
    import_image,
    record_generated,
)

SEVERITY_HEADINGS = {
    Severity.ERROR: "errors: a tool or skill can't use this as it is; the exit status is then 1",
    Severity.WARNING: "warnings: against the library's conventions; it works, but take a look",
    Severity.WAITING: "waiting: not a problem, but something to import or generate next",
}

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

SIDECAR_EPILOG = """\
A sidecar is the <image>.prompt.md file beside each image in an entity's pics/;
skills/book-images/SKILL.md (section 2) describes it. Run these in the library
folder, so the paths they print work from there.
"""

NEW_EPILOG = """\
It fills in the entity (from the title of its description.md), the reading
progress (from the front matter of the series' or book's reading-progress.md),
today's date and the status of an image not made yet. It names the file after
the next version of NAME in pics/ or _incoming/images/, such as
valka-portrait-v05.prompt.md, never overwrites a file, and prints its path.

It leaves the sections only an agent can write empty, and book-library sidecar
check reports them until they are filled in.

exit status: 0 if the sidecar was created, 2 if not.
"""

CHECK_SIDECAR_EPILOG = """\
It checks the form, not whether what the sidecar says is right: every header
field and section of the template is there, none of them empty (write
unknown, or '- None.'), every line of the prompt is quoted with '>', and the
reference pictures are '- None.' or a list numbered in the order they are
attached, each in the library:

  ## Reference pictures
  1. `books/<path from the library root>.png`: what it's for

Reference pictures are looked for from the library folder the sidecar is in,
or else from the current folder.

--json prints, for each sidecar, its problems, its prompt word for word, and
its reference pictures with their full paths. book-images' generate_book_image.py
reads it.

exit status: 0 if every sidecar can be used, 1 if one has a problem.
"""

GENERATED_EPILOG = """\
Use it when you made the image yourself, with a tool you run; book-images'
generate_book_image.py does it for Codex. The image must be in
_incoming/images/, named after the sidecar (NAME.png, or NAME-take2.png and so
on), and the sidecar must pass book-library sidecar check and have no
imported image yet.

It sets Status to "image generated with TOOL; not yet imported", adds the
image to Original image filename (earlier takes stay listed), sets Image model
and Cost to what you give or "not reported (TOOL)", and adds --note to Notes.

exit status: 0 if it was recorded, 2 if not.
"""

IMPORT_EPILOG = """\
It copies the image from _incoming/images/ into the sidecar's pics/, named
after the sidecar with the image's own extension, and checks that the copy is
exact. Then it records the import in the sidecar: Status, Original image
filename (only this image; other takes it listed go to Notes) and Imported
(today), and Image model and Cost if given. Only then does it remove the image
from _incoming/images/. It never overwrites a file.

The sidecar must pass book-library sidecar check and have no imported image
yet. An image not named after the sidecar is imported only if the sidecar
lists no other image as its own; which sidecar an image belongs to is yours to
decide.

exit status: 0 if it was imported, 2 if not.
"""


def check_epilog() -> str:
    """Every rule of the check, by severity, from RULES, then the notes."""
    lines: list[str] = []
    for severity in Severity:
        lines.append(SEVERITY_HEADINGS[severity])
        for rule in RULES.values():
            if rule.severity is severity:
                lines += textwrap.wrap(rule.description, width=79, initial_indent="  - ",
                                       subsequent_indent="    ", break_on_hyphens=False)
        lines.append("")
    return "\n".join(lines) + "\n" + CHECK_NOTES


class Command(StrEnum):
    CHECK = "check"
    SIDECAR = "sidecar"


class SidecarCommand(StrEnum):
    NEW = "new"
    CHECK = "check"
    GENERATED = "generated"
    IMPORT = "import"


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

    sidecar = sub.add_parser(
        Command.SIDECAR, help="create, check and update the prompt sidecars of images",
        description="Create a prompt sidecar for book-images, check sidecars' form, and "
                    "record when an image is made from one or imported.",
        epilog=SIDECAR_EPILOG, formatter_class=FORMATTER)
    actions = sidecar.add_subparsers(dest="action", required=True)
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
    checks = actions.add_parser(
        SidecarCommand.CHECK, help="report what keeps the tools from using sidecars",
        description="Report, for each sidecar, what keeps the tools from using it as it is.",
        epilog=CHECK_SIDECAR_EPILOG, formatter_class=FORMATTER)
    checks.add_argument("sidecars", type=Path, nargs="+", metavar="SIDECAR",
                        help="a .prompt.md file")
    checks.add_argument("--json", action="store_true",
                        help="print JSON with each sidecar's problems, prompt and reference "
                             "pictures")

    generated = actions.add_parser(
        SidecarCommand.GENERATED, help="record an image made from a sidecar's prompt",
        description="Record in a sidecar that an image was made from its prompt.",
        epilog=GENERATED_EPILOG, formatter_class=FORMATTER)
    generated.add_argument("sidecar", type=Path, help="the image's .prompt.md file")
    generated.add_argument("image", type=Path, help="the new image, in _incoming/images/")
    generated.add_argument("--tool", required=True,
                           help="the tool that made it, such as Codex")
    generated.add_argument("--image-model", default="",
                           help="the model, only as the tool reports it")
    generated.add_argument("--cost", default="", help="the cost, only as the tool reports it")
    generated.add_argument("--note", default="",
                           help="a line for Notes, such as where the tool keeps its original")

    imports = actions.add_parser(
        SidecarCommand.IMPORT, help="move an image into pics/ and record it in its sidecar",
        description="Move an image from _incoming/images/ into its sidecar's pics/, and "
                    "record the import in the sidecar.",
        epilog=IMPORT_EPILOG, formatter_class=FORMATTER)
    imports.add_argument("sidecar", type=Path, help="the image's .prompt.md file")
    imports.add_argument("image", type=Path, help="the image, in _incoming/images/")
    imports.add_argument("--prompt-changed", action="store_true",
                         help="the user changed the prompt before making the image")
    imports.add_argument("--image-model", default="",
                         help="the model, only as the user or tool says")
    imports.add_argument("--cost", default="", help="the cost, only as the user or tool says")
    return parser


def _plural(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 or word == 'waiting' else 's'}"


def render(report: Report) -> str:
    """The report, errors first within each group, then warnings, then what is waiting."""
    rank = {severity: index for index, severity in enumerate(Severity)}
    lines = [f"Library check of {report.root} (nothing is changed)"]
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


def _shown(path: Path) -> str:
    """A path from the current folder, with forward slashes, if it's inside it."""
    absolute = Path(os.path.abspath(path))
    here = Path.cwd()
    return (absolute.relative_to(here) if absolute.is_relative_to(here) else absolute).as_posix()


def run_sidecar(args: argparse.Namespace) -> int:
    if args.action == SidecarCommand.CHECK:
        return _check_sidecars(args)
    try:
        if args.action == SidecarCommand.NEW:
            details = NewSidecar(args.title, args.depicts, args.prompt_model, args.in_set)
            print(_shown(create(args.entity, args.name, details)))
        elif args.action == SidecarCommand.GENERATED:
            made = Generated(args.tool, args.image_model, args.cost, args.note)
            print(f"Recorded in {_shown(record_generated(args.sidecar, args.image, made))}")
        else:
            request = Import(args.prompt_changed, args.image_model, args.cost)
            imported = import_image(args.sidecar, args.image, request)
            print(f"Imported: {_shown(imported.image)}")
            if imported.other_takes:
                print(f"Other takes it listed, not imported: {', '.join(imported.other_takes)}")
    except (BookError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


def _check_sidecars(args: argparse.Namespace) -> int:
    results = [check(path) for path in args.sidecars]
    if args.json:
        print(json.dumps([as_json(result) for result in results], indent=2))
    else:
        for result in results:
            if result.problems:
                print(f"{_shown(result.path)}:")
                print("\n".join(f"  - {problem.text}" for problem in result.problems))
            else:
                print(f"{_shown(result.path)}: can be used")
    return 1 if any(result.problems for result in results) else 0


def main(argv: list[str] | None = None) -> int:
    utf8_streams()
    args = build_parser().parse_args(argv)
    if args.command == Command.SIDECAR:
        return run_sidecar(args)
    # abspath, not resolve(), as for book-search targets: it keeps mapped drives as given
    root = Path(os.path.abspath(args.library))
    try:
        report = check_library(root)
    except BookError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(render(report))
    return 1 if report.count(Severity.ERROR) else 0

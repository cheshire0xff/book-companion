"""book-library: commands over the whole library.

check walks the library and reports, one line each, what the tools and skills can't
use as it is, with its path and what to do about it, grouped by series. sidecar new
creates a prompt sidecar for book-images, sidecar check checks sidecars' form, sidecar
make makes a sidecar's image, sidecar import moves an image into its sidecar's pics/, and
sidecar reject keeps a rejected image and its sidecar in _rejected/.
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
from book_companion.core.sidecar import LIBRARY, Keyword
from book_companion.library.check import check_library
from book_companion.library.findings import RULES, Report, Severity, relative
from book_companion.library.sidecars import NewSidecar, create
from image_catalog.make import make
from image_catalog.rejects import Rejection, reject
from image_catalog.sidecars import Tool, as_json, check, import_image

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
section 2 of the book-images skill describes it. Run these in the library
folder, so the paths they print work from there.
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

CHECK_SIDECAR_EPILOG = """\
It checks the form, not whether what the sidecar says is right: every header
field and section of the template is there, none of them empty (write
unknown, or '- None.'), Keywords is 'none' or keywords separated by commas
(modern, skimpy), every line of the prompt is quoted with '>', and the
reference pictures are '- None.' or a list numbered in the order they are
attached, each in the library:

  ## Reference pictures
  1. `books/<path from the library root>.png`: what it's for

Reference pictures are looked for from the library folder the sidecar is in,
or else from the current folder.

--tool also reports what keeps that tool from making the image now. No image
may be imported beside the sidecar yet. For codex, Image model and Cost must
say that Codex makes it, as sidecar new --codex writes them; for manual (the
user, through image-tools' manual page), they must not. sidecar make runs
this check first.

--json prints, for each sidecar, its problems, its keywords, its prompt word
for word, its reference pictures with their full paths, and its imported
image.

exit status: 0 if every sidecar can be used, 1 if one has a problem.
"""

MAKE_EPILOG = """\
The sidecar must be in an entity's pics/ and pass book-library sidecar check
--tool with the same tool. Its prompt is passed on word for word, with its
reference pictures in order (up to 5 for Codex). The image is saved unchanged
in _incoming/images/, named after the sidecar: NAME.png, or NAME-take2.png and
so on if that name is taken, with any extension. It never overwrites a file,
and doesn't change the sidecar; import the image with book-library sidecar
import.

With codex, Codex's built-in image tool makes it, once, with the user's
ChatGPT login, as image-tools codex does; allow up to 10 minutes. It prints
Saved: with the image's path and Original: with Codex's own copy.

With manual, it opens a page in the user's browser, where they make the image
with any tool and bring it back, as image-tools manual does; it prints the
page's address and waits until they finish there, up to two hours, so run it
in the background. The page doesn't offer images named after another sidecar.
It prints Saved:, From:, and Image model:, Cost: and Changed prompt: for what
the user filled in.

When nothing is saved, it prints a line that starts with "No image saved:".

exit status: 0 if the image was saved, 1 if not.
"""

IMPORT_EPILOG = """\
Without IMAGE, it imports the one image waiting in _incoming/images/ under the
sidecar's name: NAME.png, or NAME-take2.png and so on. If several takes are
waiting, give the one the user chose; the others stay there, to be rejected.
Give IMAGE too for an image with its own name, such as one the user made;
which sidecar it belongs to is yours to decide.

It copies the image into the sidecar's pics/, named after the sidecar with the
image's own extension, checks that the copy is exact, and only then removes
the image from _incoming/images/. It never overwrites a file, and doesn't
change the sidecar. The sidecar must pass book-library sidecar check and have
no imported image yet.

If the library's library.toml says format = "avif" under [images], a PNG is
stored as AVIF instead, after checking that the AVIF looks like it, and the PNG
is kept in _originals/ under the same path; it prints Original: with where.
_originals/ has its own .gitignore, so the originals stay out of Git.

exit status: 0 if it was imported, 2 if not.
"""

REJECT_EPILOG = """\
IMAGE is found as for book-library sidecar import. Imported images are never
rejected.

It saves the image and a copy of the sidecar in their own folder,
_rejected/<the entity's path in books/>/<name>-<code>/, as image.<ext> and
prompt.md. The code comes from the image, so a reused version number can't
clash. The copy of the sidecar gets a '## Rejection' section with the date,
--reason, --note and the version of the skills. Both copies are checked before
the image is removed from _incoming/images/, and no file is overwritten.

The sidecar is moved too, unless it has an imported image, other takes are
still waiting under its name, or --keep-sidecar is given. _rejected/ has its
own .gitignore, so its images stay out of Git. The image is stored as for
book-library sidecar import, so with format = "avif" its PNG is kept in
_originals/_rejected/.

exit status: 0 if it was saved and removed, 2 if not.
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
    MAKE = "make"
    IMPORT = "import"
    REJECT = "reject"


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
        Command.SIDECAR, help="create and check the prompt sidecars of images, and make, "
                              "import or reject images",
        description="Create a prompt sidecar for book-images, check sidecars' form, make "
                    "a sidecar's image, move an image into its sidecar's pics/, or keep a "
                    "rejected one in _rejected/.",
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
    new.add_argument("--codex", action="store_true",
                     help="the image is to be made with Codex; fills in Image model and Cost")
    new.add_argument("--keyword", dest="keywords", action="append", default=[],
                     type=Keyword, choices=list(Keyword),
                     help="a keyword the request used; give it once for each keyword "
                          "(default: Keywords says none)")
    checks = actions.add_parser(
        SidecarCommand.CHECK, help="report what keeps the tools from using sidecars",
        description="Report, for each sidecar, what keeps the tools from using it as it is.",
        epilog=CHECK_SIDECAR_EPILOG, formatter_class=FORMATTER)
    checks.add_argument("sidecars", type=Path, nargs="+", metavar="SIDECAR",
                        help="a .prompt.md file")
    checks.add_argument("--json", action="store_true",
                        help="print JSON with each sidecar's problems, prompt and reference "
                             "pictures")
    checks.add_argument("--tool", type=Tool, choices=list(Tool),
                        help="also report what keeps this tool from making the image now")
    checks.add_argument("--codex", dest="tool", action="store_const", const=Tool.CODEX,
                        help=argparse.SUPPRESS)  # the name before --tool, for older skills

    makes = actions.add_parser(
        SidecarCommand.MAKE, help="make a sidecar's image with Codex or the manual page",
        description="Make a sidecar's image with Codex, or through a page where the user "
                    "brings back an image they made, and save it in _incoming/images/.",
        epilog=MAKE_EPILOG, formatter_class=FORMATTER)
    makes.add_argument("sidecar", type=Path, help="the image's .prompt.md file")
    makes.add_argument("--tool", type=Tool, choices=list(Tool), default=Tool.CODEX,
                       help="codex, or manual for the user to make it through a page in "
                            "their browser (default: codex)")

    imports = actions.add_parser(
        SidecarCommand.IMPORT, help="move an image into its sidecar's pics/",
        description="Move an image from _incoming/images/ into its sidecar's pics/.",
        epilog=IMPORT_EPILOG, formatter_class=FORMATTER)
    imports.add_argument("sidecar", type=Path, help="the image's .prompt.md file")
    imports.add_argument("image", type=Path, nargs="?",
                         help="the image, in _incoming/images/ (default: the one waiting "
                              "under the sidecar's name)")

    rejects = actions.add_parser(
        SidecarCommand.REJECT, help="keep a rejected image and its sidecar in _rejected/",
        description="Save a rejected image from _incoming/images/ and its sidecar in "
                    "_rejected/, to learn from later.",
        epilog=REJECT_EPILOG, formatter_class=FORMATTER)
    rejects.add_argument("sidecar", type=Path, help="the image's .prompt.md file")
    rejects.add_argument("image", type=Path, nargs="?",
                         help="the rejected image, in _incoming/images/ (default: the one "
                              "waiting under the sidecar's name)")
    rejects.add_argument("--reason", help="why the user rejected it, only if they said so")
    rejects.add_argument("--note", help="what the agent noticed, kept apart from the reason")
    rejects.add_argument("--keep-sidecar", action="store_true",
                         help="also keep the sidecar in pics/, to use its prompt again")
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
    if args.action == SidecarCommand.MAKE:
        return make(args.sidecar, LIBRARY, args.tool)
    try:
        if args.action == SidecarCommand.NEW:
            details = NewSidecar(args.title, args.depicts, args.prompt_model, args.in_set,
                                 args.codex, tuple(args.keywords))
            print(_shown(create(args.entity, args.name, details)))
        elif args.action == SidecarCommand.REJECT:
            rejection = Rejection(args.reason, args.note, args.keep_sidecar)
            rejected = reject(args.sidecar, args.image, rejection, LIBRARY)
            print(f"Saved: {_shown(rejected.folder)}")
            print(f"Sidecar: {'also kept in pics/' if rejected.sidecar_kept else 'moved'}")
            if rejected.original is not None:
                print(f"Original: {_shown(rejected.original)}")
        else:
            imported = import_image(args.sidecar, LIBRARY, args.image)
            print(f"Imported: {_shown(imported.image)}")
            if imported.original is not None:
                print(f"Original: {_shown(imported.original)}")
            if imported.other_takes:
                takes = ", ".join(_shown(take) for take in imported.other_takes)
                print(f"Other takes still waiting: {takes}")
    except (BookError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


def _check_sidecars(args: argparse.Namespace) -> int:
    results = [check(path, LIBRARY, args.tool) for path in args.sidecars]
    if args.json:
        print(json.dumps([as_json(result, LIBRARY) for result in results], indent=2))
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

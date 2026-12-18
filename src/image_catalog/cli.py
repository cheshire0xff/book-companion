"""The command-line pieces every catalogue's command shares: the sidecar subcommands check,
make, import and reject, and the check's report.

A catalogue's command (such as book-library) adds its own `sidecar new`, which fills in
what that catalogue knows, and its own check. The help texts here name the catalogue's
command, skill and words from its `Program`.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import textwrap
from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from image_catalog.catalog import Catalog
from image_catalog.console import FORMATTER as FORMATTER
from image_catalog.console import utf8_streams as utf8_streams
from image_catalog.errors import CatalogError
from image_catalog.make import make
from image_catalog.rejects import Rejection, reject
from image_catalog.settings import settings_file
from image_catalog.sidecars import Tool, as_json, check, import_image

type Actions = argparse._SubParsersAction[argparse.ArgumentParser]


def shown(path: Path) -> str:
    """A path from the current folder, with forward slashes, if it's inside it."""
    absolute = Path(os.path.abspath(path))
    here = Path.cwd()
    return (absolute.relative_to(here) if absolute.is_relative_to(here) else absolute).as_posix()


def paragraphs(*texts: str) -> str:
    """Help text: each paragraph wrapped at 79 characters, except one whose lines start
    with spaces, such as an example, which is kept as it is."""
    return "\n\n".join(
        text if text.startswith(" ")
        else textwrap.fill(text, width=79, break_on_hyphens=False, break_long_words=False)
        for text in texts) + "\n"


@dataclass(frozen=True)
class Program:
    """How a catalogue's command names itself in help and messages."""

    command: str  # such as book-library
    catalog: Catalog
    skill: str  # the skill whose section 2 describes the sidecar, such as book-images


class SidecarCommand(StrEnum):
    NEW = "new"
    CHECK = "check"
    MAKE = "make"
    IMPORT = "import"
    REJECT = "reject"


def add_sidecar_parser(commands: Actions, program: Program) -> Actions:
    """The `sidecar` command; the catalogue adds `new` to what this returns, then the rest
    with add_sidecar_commands."""
    catalog = program.catalog
    parser = commands.add_parser(
        "sidecar", help="create and check the prompt sidecars of images, and make, import or "
                        "reject images",
        description=f"Create a prompt sidecar for the {program.skill} skill, check sidecars' "
                    "form, make "
                    "a sidecar's image, move an image into its sidecar's pics/, or keep a "
                    "rejected one in _rejected/.",
        epilog=paragraphs(
            f"A sidecar is the <image>.prompt.md file beside each image in {catalog.an_item}'s "
            f"pics/; section 2 of the {program.skill} skill describes it. Run these in the "
            f"{catalog.name} folder, so the paths they print work from there."),
        formatter_class=FORMATTER)
    return parser.add_subparsers(dest="action", required=True)


def add_sidecar_commands(actions: Actions, program: Program) -> None:
    """sidecar check, make, import and reject."""
    catalog, command = program.catalog, program.command
    checks = actions.add_parser(
        SidecarCommand.CHECK, help="report what keeps the tools from using sidecars",
        description="Report, for each sidecar, what keeps the tools from using it as it is.",
        epilog=paragraphs(
            "It checks the form, not whether what the sidecar says is right: every header "
            "field and section of the template is there, none of them empty (write unknown, "
            "or '- None.'), Keywords is 'none' or keywords separated by commas "
            f"({', '.join(catalog.keywords)}), every line of the prompt is quoted with '>', "
            "and the reference pictures are '- None.' or a list numbered in the order they "
            f"are attached, each in the {catalog.name}:",
            f"  ## Reference pictures\n"
            f"  1. `{catalog.content}/<path from the {catalog.name} root>.png`: what it's for",
            f"Reference pictures are looked for from the {catalog.name} folder the sidecar is "
            "in, or else from the current folder.",
            "--tool also reports what keeps that tool from making the image now. No image may "
            "be imported beside the sidecar yet. For codex, Image model and Cost must say that "
            "Codex makes it, as sidecar new --codex writes them; for manual (the user, "
            "through image-tools' manual page), they must not. sidecar make runs this check "
            "first.",
            "--json prints, for each sidecar, its problems, its keywords, its prompt word for "
            "word, its reference pictures with their full paths, and its imported image.",
            "exit status: 0 if every sidecar can be used, 1 if one has a problem."),
        formatter_class=FORMATTER)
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
        epilog=paragraphs(
            f"The sidecar must be in {catalog.an_item}'s pics/ and pass {command} sidecar "
            "check --tool with the same tool. Its prompt is passed on word for word, with its "
            "reference pictures in order (up to 5 for Codex). The image is saved unchanged in "
            "_incoming/images/, named after the sidecar: NAME.png, or NAME-take2.png and so "
            "on if that name is taken, with any extension. It never overwrites a file, and "
            f"doesn't change the sidecar; import the image with {command} sidecar import.",
            "With codex, Codex's built-in image tool makes it, once, with the user's ChatGPT "
            "login, as image-tools codex does; allow up to 10 minutes. It prints Saved: with "
            "the image's path and Original: with Codex's own copy.",
            "With manual, it opens a page in the user's browser, where they make the image "
            "with any tool and bring it back, as image-tools manual does; it prints the page's "
            "address and waits until they finish there, up to two hours, so run it in the "
            "background. The page doesn't offer images named after another sidecar. It prints "
            "Saved:, From:, and Image model:, Cost: and Changed prompt: for what the user "
            "filled in.",
            'When nothing is saved, it prints a line that starts with "No image saved:".',
            "exit status: 0 if the image was saved, 1 if not."),
        formatter_class=FORMATTER)
    makes.add_argument("sidecar", type=Path, help="the image's .prompt.md file")
    makes.add_argument("--tool", type=Tool, choices=list(Tool), default=Tool.CODEX,
                       help="codex, or manual for the user to make it through a page in "
                            "their browser (default: codex)")

    settings = settings_file(Path(), catalog).name
    imports = actions.add_parser(
        SidecarCommand.IMPORT, help="move an image into its sidecar's pics/",
        description="Move an image from _incoming/images/ into its sidecar's pics/.",
        epilog=paragraphs(
            "Without IMAGE, it imports the one image waiting in _incoming/images/ under the "
            "sidecar's name: NAME.png, or NAME-take2.png and so on. If several takes are "
            "waiting, give the one the user chose; the others stay there, to be rejected. "
            "Give IMAGE too for an image with its own name, such as one the user made; which "
            "sidecar it belongs to is yours to decide.",
            "It copies the image into the sidecar's pics/, named after the sidecar with the "
            "image's own extension, checks that the copy is exact, and only then removes the "
            "image from _incoming/images/. It never overwrites a file, and doesn't change the "
            f"sidecar. The sidecar must pass {command} sidecar check and have no imported "
            "image yet.",
            f"If the {catalog.name}'s {settings} says format = \"avif\" under [images], a PNG "
            "is stored as AVIF instead, after checking that the AVIF looks like it, and the "
            "PNG is kept in _originals/ under the same path; it prints Original: with where. "
            "_originals/ has its own .gitignore, so the originals stay out of Git.",
            "exit status: 0 if it was imported, 2 if not."),
        formatter_class=FORMATTER)
    imports.add_argument("sidecar", type=Path, help="the image's .prompt.md file")
    imports.add_argument("image", type=Path, nargs="?",
                         help="the image, in _incoming/images/ (default: the one waiting "
                              "under the sidecar's name)")

    rejects = actions.add_parser(
        SidecarCommand.REJECT, help="keep a rejected image and its sidecar in _rejected/",
        description="Save a rejected image from _incoming/images/ and its sidecar in "
                    "_rejected/, to learn from later.",
        epilog=paragraphs(
            f"IMAGE is found as for {command} sidecar import. Imported images are never "
            "rejected.",
            "It saves the image and a copy of the sidecar in their own folder, "
            f"_rejected/<the {catalog.item}'s path in {catalog.content}/>/<name>-<code>/, as "
            "image.<ext> and prompt.md. The code comes from the image, so a reused version "
            "number can't clash. The copy of the sidecar gets a '## Rejection' section with "
            "the date, --reason, --note and the version of the skills. Both copies are checked "
            "before the image is removed from _incoming/images/, and no file is overwritten.",
            "The sidecar is moved too, unless it has an imported image, other takes are still "
            "waiting under its name, or --keep-sidecar is given. Unless _rejected/ already "
            "has a .gitignore, it gets one that keeps its images out of Git. The image is "
            f"stored as for {command} sidecar import, so with format = \"avif\" its PNG is "
            "kept in _originals/_rejected/.",
            "exit status: 0 if it was saved and removed, 2 if not."),
        formatter_class=FORMATTER)
    rejects.add_argument("sidecar", type=Path, help="the image's .prompt.md file")
    rejects.add_argument("image", type=Path, nargs="?",
                         help="the rejected image, in _incoming/images/ (default: the one "
                              "waiting under the sidecar's name)")
    rejects.add_argument("--reason", help="why the user rejected it, only if they said so")
    rejects.add_argument("--note", help="what the agent noticed, kept apart from the reason")
    rejects.add_argument("--keep-sidecar", action="store_true",
                         help="also keep the sidecar in pics/, to use its prompt again")


def run_sidecar(args: argparse.Namespace, catalog: Catalog,
                new: Callable[[argparse.Namespace], Path]) -> int:
    """Run a sidecar command; `new` creates a sidecar from the catalogue's own arguments
    and returns its path."""
    if args.action == SidecarCommand.CHECK:
        return _check_sidecars(args, catalog)
    if args.action == SidecarCommand.MAKE:
        return make(args.sidecar, catalog, args.tool)
    try:
        if args.action == SidecarCommand.NEW:
            print(shown(new(args)))
        elif args.action == SidecarCommand.REJECT:
            rejection = Rejection(args.reason, args.note, args.keep_sidecar)
            rejected = reject(args.sidecar, args.image, rejection, catalog)
            print(f"Saved: {shown(rejected.folder)}")
            print(f"Sidecar: {'also kept in pics/' if rejected.sidecar_kept else 'moved'}")
            if rejected.original is not None:
                print(f"Original: {shown(rejected.original)}")
        else:
            imported = import_image(args.sidecar, catalog, args.image)
            print(f"Imported: {shown(imported.image)}")
            if imported.original is not None:
                print(f"Original: {shown(imported.original)}")
            if imported.other_takes:
                takes = ", ".join(shown(take) for take in imported.other_takes)
                print(f"Other takes still waiting: {takes}")
    except (CatalogError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


def _check_sidecars(args: argparse.Namespace, catalog: Catalog) -> int:
    results = [check(path, catalog, args.tool) for path in args.sidecars]
    if args.json:
        print(json.dumps([as_json(result, catalog) for result in results], indent=2))
    else:
        for result in results:
            if result.problems:
                print(f"{shown(result.path)}:")
                print("\n".join(f"  - {problem.text}" for problem in result.problems))
            else:
                print(f"{shown(result.path)}: can be used")
    return 1 if any(result.problems for result in results) else 0

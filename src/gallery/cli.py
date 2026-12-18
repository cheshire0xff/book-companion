"""gallery: commands for an image gallery.

check walks the gallery and reports, one line each, what the tools and skills can't use
as it is, with its path and what to do about it, grouped by collection. sidecar new
creates a prompt sidecar for the gallery skill; sidecar check, make, import and reject
work as in every catalogue (image_catalog.cli). view serves the gallery's pages in the
user's browser, on this computer only. export writes the same pages as a static website,
without the rejected images or anything waiting.
"""

from __future__ import annotations

import argparse
import os
import sys
from enum import StrEnum
from pathlib import Path

from gallery.app import App
from gallery.catalog import CONTENT, GALLERY, Keyword
from gallery.check import RULES, check_gallery
from gallery.export import export
from gallery.sidecars import NewSidecar, create
from image_catalog import check
from image_catalog.check import Severity
from image_catalog.cli import (
    FORMATTER,
    Program,
    SidecarCommand,
    add_sidecar_commands,
    add_sidecar_parser,
    paragraphs,
    run_sidecar,
    shown,
    utf8_streams,
)
from image_catalog.errors import CatalogError
from image_catalog.view.export import CACHE, MANIFEST, Summary
from image_catalog.view.layouts import BUILT, DEFAULT, Layout
from image_catalog.view.parts import count
from image_catalog.view.server import open_server, port_number, serve
from image_catalog.view.themes import DEFAULT_PALETTE, PALETTES, find_palette

PROGRAM = Program("gallery", GALLERY, "gallery")
DEFAULT_PORT = 8766  # one past book-view's, so both can run at once

CHECK_NOTES = paragraphs(
    "not checked: what description.md and favorite.txt say; whether what a prompt sidecar "
    "says is right (only its form, as gallery sidecar check reports it); folders whose "
    "names start with . or _; anything outside gallery/ and _incoming/.",
    "The check only reads: it never moves, fixes or deletes anything. Paths are relative "
    "to the gallery folder, so the commands it suggests run from there.",
    "exit status: 0 when the check ran, since its rules only warn; 2 if the folder has no "
    "gallery/.")

NEW_EPILOG = paragraphs(
    "SUBJECT is gallery/<collection>/<subject>, with lowercase, hyphen-separated names. It "
    "creates the subject's folder, and its collection's, if they are missing. It names the "
    "file after the next version of NAME in the subject's pics/ or in _incoming/images/, "
    "such as ember-wyrm-portrait-v02.prompt.md, never overwrites a file, and prints its "
    "path. It fills in today's date.",
    'Image model and Cost say "not supplied yet" until the image is made; then the agent '
    "writes what the user or the tool reports. With --codex, they say what Codex reports, "
    "which is nothing: gallery sidecar make makes an image with Codex only from a sidecar "
    "that says so, and with the manual page only from one that doesn't.",
    'Keywords lists each --keyword given, such as "skimpy", or says "none".',
    "It leaves the sections only an agent can write empty, and gallery sidecar check "
    "reports them until they are filled in.",
    "exit status: 0 if the sidecar was created, 2 if not.")

EXPORT_EPILOG = paragraphs(
    "published: the pages of gallery view (the home page, every image, each collection, "
    "each subject that has images and each image's own page), the kept images with their "
    "prompts, and the descriptions. "
    "A PNG is shown through a WebP web copy; other images are copied as they are. Every "
    f"image gets a WebP thumbnail. Web copies and thumbnails are cached in {CACHE}/, so an "
    "export encodes only new images.",
    "never published: rejected images, anything in _incoming/ or _originals/, prompts "
    "waiting for an image, and the favorite buttons and palette menu. The site has one "
    "palette, light or dark as the visitor's system says (Cinema is always dark).",
    "Each layout's pages are in a folder of their own, such as wall/, and each page's "
    "layout switch links to the same page in the others; the root page is the home page of "
    "the layout --layout names. Only the pages are written once per layout; the images "
    "and other files are shared.",
    "Links are relative, so the site works from any folder a web server serves, such as a "
    "GitHub Pages site under /<repository>/. The folder gets a .nojekyll file, for GitHub "
    "Pages.",
    f"Exporting again into the same folder replaces the earlier export: its {MANIFEST} "
    "lists what it wrote, files that haven't changed are left alone, "
    "and only files it wrote before and no longer produces are removed. Other files and "
    ".git are never touched, and a file it didn't write is never overwritten. FOLDER can't "
    "be the gallery itself, or inside gallery/ or another of its own folders.",
    "exit status: 0 if the site was written, 2 if not.")


class Command(StrEnum):
    CHECK = "check"
    SIDECAR = "sidecar"
    VIEW = "view"
    EXPORT = "export"


def _folder_argument(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("gallery", type=Path, nargs="?", default=Path("."),
                        help=f"the gallery folder, the one that holds {CONTENT}/ (default: the "
                             "current folder)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="gallery",
                                     description="Commands for an image gallery.")
    sub = parser.add_subparsers(dest="command", required=True)
    check_parser = sub.add_parser(
        Command.CHECK, help="report what the tools and skills can't use as it is",
        description="Walk the whole gallery and report, one line each, what the tools and "
                    "skills can't use as it is, with what to do about it.",
        epilog=check.check_epilog(GALLERY, RULES, CHECK_NOTES), formatter_class=FORMATTER)
    _folder_argument(check_parser)

    actions = add_sidecar_parser(sub, PROGRAM)
    new = actions.add_parser(
        SidecarCommand.NEW, help="create a sidecar for a subject's next image",
        description="Create a sidecar for a subject's next image, with what the gallery "
                    "already knows filled in.",
        epilog=NEW_EPILOG, formatter_class=FORMATTER)
    new.add_argument("subject", type=Path,
                     help="the subject's folder, gallery/<collection>/<subject>, such as "
                          "gallery/dragons/ember-wyrm; created if it's missing")
    new.add_argument("name", help="the image's name without a version, such as "
                                  "ember-wyrm-portrait")
    new.add_argument("--title", required=True,
                     help="a short description, for the '# Image prompt:' title")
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

    view = sub.add_parser(
        Command.VIEW, help="browse the gallery in your web browser",
        description="Browse the gallery's collections, subjects and images in your web "
                    "browser. Pages are served on this computer only (127.0.0.1) and reflect "
                    "the files on each reload. Press Ctrl+C to stop.")
    _folder_argument(view)
    view.add_argument("--port", type=port_number, default=DEFAULT_PORT,
                      help=f"port to serve on (default: {DEFAULT_PORT}; 0 picks a free one)")
    view.add_argument("--rejected", action="store_true",
                      help="also show the rejected images in _rejected/, with their prompts "
                           "and why they were rejected")
    view.add_argument("--no-browser", action="store_true",
                      help="only print the address; don't open a browser")

    export_parser = sub.add_parser(
        Command.EXPORT, help="write the gallery as a static website",
        description="Write the gallery's pages, images and thumbnails into FOLDER, as a "
                    "static website for any web host. It changes nothing in the gallery "
                    f"but its {CACHE}/.",
        epilog=EXPORT_EPILOG, formatter_class=FORMATTER)
    export_parser.add_argument("folder", type=Path, metavar="FOLDER",
                               help="where to write the site; created if missing")
    export_parser.add_argument("--gallery", type=Path, default=Path("."),
                               help=f"the gallery folder, the one that holds {CONTENT}/ "
                                    "(default: the current folder)")
    export_parser.add_argument("--palette", choices=[palette.key for palette in PALETTES],
                               default=DEFAULT_PALETTE,
                               help=f"the site's colors (default: {DEFAULT_PALETTE})")
    export_parser.add_argument("--layout", choices=[layout.value for layout in BUILT],
                               default=DEFAULT.value,
                               help="the layout of the root page, the site's address "
                                    f"(default: {DEFAULT.value})")
    return parser


def _new(args: argparse.Namespace) -> Path:
    details = NewSidecar(args.title, args.prompt_model, args.in_set, args.codex,
                         tuple(args.keywords))
    return create(args.subject, args.name, details)


def _check(args: argparse.Namespace) -> int:
    # abspath, not resolve(), as for book-library check: it keeps mapped drives as given
    root = Path(os.path.abspath(args.gallery))
    try:
        report = check_gallery(root)
    except CatalogError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(check.render(report, GALLERY))
    return 1 if report.count(Severity.ERROR) else 0


def _view(args: argparse.Namespace) -> int:
    root = args.gallery.resolve()
    try:
        if not (root / CONTENT).is_dir():
            raise CatalogError(f"{root} has no {CONTENT}/ folder. Run gallery view in your "
                               "gallery folder, or pass the gallery's path.")
        server = open_server(App(root, args.rejected), args.port)
    except CatalogError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    serve(server, root, browser=not args.no_browser)
    return 0


def _export(args: argparse.Namespace) -> int:
    palette = find_palette(args.palette)
    if palette is None:  # argparse's choices already refuse it
        raise ValueError(args.palette)
    try:
        summary = export(args.gallery, args.folder, palette, Layout(args.layout))
    except CatalogError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(_summary(args.folder, summary))
    return 0


def _summary(folder: Path, summary: Summary) -> str:
    layouts = count(summary.layouts, "layout")
    return (f"Exported {summary.pages} pages in {layouts} and {summary.images} images to "
            f"{shown(folder)}.\n"
            f"Files: {summary.written} written, {summary.unchanged} unchanged, "
            f"{summary.removed} removed; {summary.encoded} web copies and thumbnails "
            "encoded.")


def main(argv: list[str] | None = None) -> int:
    utf8_streams()
    args = build_parser().parse_args(argv)
    if args.command == Command.SIDECAR:
        return run_sidecar(args, GALLERY, _new)
    if args.command == Command.VIEW:
        return _view(args)
    if args.command == Command.EXPORT:
        return _export(args)
    return _check(args)

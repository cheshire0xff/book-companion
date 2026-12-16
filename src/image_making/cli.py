"""image-tools: make one image from a prompt with Codex or through a page where the user
brings back an image they made, or show several images in one numbered picture."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from types import ModuleType

from image_making import codex, manual, sheet

Runner = Callable[[argparse.Namespace, argparse.ArgumentParser], int]

TOOLS: dict[str, tuple[ModuleType, str]] = {
    "codex": (codex, "make one image with Codex's built-in image tool"),
    "manual": (manual, "open a page where the user brings back an image they made"),
    "sheet": (sheet, "show several images in one numbered picture"),
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="image-tools", description=__doc__)
    tools = parser.add_subparsers(dest="tool", required=True)
    for name, (module, help_text) in TOOLS.items():
        tool = tools.add_parser(name, help=help_text, description=module.__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
        module.add_arguments(tool)
        tool.set_defaults(run=module.run_command, parser=tool)
    return parser


def main(argv: list[str] | None = None) -> int:
    # Paths and prompts may hold any character, whatever the console's code page.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    run: Runner = args.run
    return run(args, args.parser)

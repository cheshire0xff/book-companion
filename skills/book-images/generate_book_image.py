# /// script
# requires-python = ">=3.12"
# ///
"""Make one image from a prompt sidecar with the generate-image skill's script.

Run it in the library root. `book-library sidecar check --codex` reads the sidecar first,
and it must pass. The sidecar's prompt is passed on word for word, with the reference
pictures listed in it, in order. The image is saved unchanged in _incoming/images/, named
after the sidecar, ready for `book-library sidecar import`. The sidecar isn't changed.

This script only connects the two: what the library allows is book-library's to decide.
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from itertools import count
from pathlib import Path

GENERATOR = Path(__file__).resolve().parents[1] / "generate-image" / "generate_image.py"
LIBRARY = "book-library"
INSTALL = "uv tool install git+https://github.com/cheshire0xff/book-companion"

INCOMING = Path("_incoming", "images")
PROMPT_SUFFIX = ".prompt.md"


class SidecarError(Exception):
    """The image can't be made from this sidecar."""


@dataclass(frozen=True)
class Request:
    """What the image tool gets."""

    prompt: str
    references: list[Path]


def library() -> str:
    command = shutil.which(LIBRARY)
    if command is None:
        raise SidecarError(f"{LIBRARY} isn't installed; install it with: {INSTALL}")
    return command


def read_sidecar(sidecar: Path) -> Request:
    """The sidecar's prompt and reference pictures, if book-library finds no problem."""
    result = subprocess.run(
        [library(), "sidecar", "check", "--json", "--codex", str(sidecar)],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    try:
        [report] = json.loads(result.stdout)
        problems: list[str] = report["problems"]
        prompt: str | None = report["prompt"]
        references = [Path(reference["file"]) for reference in report["references"]]
    except (ValueError, TypeError, KeyError):
        detail = result.stderr.strip() or result.stdout.strip() or "no report"
        raise SidecarError(
            f"{LIBRARY} couldn't check {sidecar} ({detail}). If it doesn't know "
            f"'sidecar check --json --codex', update it: {INSTALL}"
        ) from None
    if problems or not prompt:
        listed = "\n".join(f"  - {problem}" for problem in problems or ["no prompt"])
        raise SidecarError(f"{sidecar} can't be used yet:\n{listed}")
    return Request(prompt, references)


def choose_output(sidecar: Path) -> Path:
    """Return an unused path in _incoming/images/, named after the sidecar."""
    if not sidecar.name.endswith(PROMPT_SUFFIX):
        raise SidecarError(f"{sidecar} isn't a {PROMPT_SUFFIX} file")
    if not INCOMING.is_dir():
        raise SidecarError(f"there is no {INCOMING} folder here; run this in the library root")
    base = sidecar.name.removesuffix(PROMPT_SUFFIX)
    names = (base if take == 1 else f"{base}-take{take}" for take in count(1))
    return next(path for name in names if not (path := INCOMING / f"{name}.png").exists())


def generate(sidecar: Path) -> int:
    """Run the generate-image script, which reports the result, and return its exit code."""
    output = choose_output(sidecar)
    request = read_sidecar(sidecar)
    if not GENERATOR.is_file():
        raise SidecarError(f"the generate-image skill's script is missing: {GENERATOR}")
    with tempfile.TemporaryDirectory() as folder:
        prompt_file = Path(folder, "prompt.txt")
        prompt_file.write_text(request.prompt, encoding="utf-8", newline="\n")
        command = ["uv", "run", "--script", str(GENERATOR), str(prompt_file)]
        command += ["--output", str(output)]
        for reference in request.references:
            command += ["--reference", str(reference)]
        return subprocess.run(command, check=False).returncode


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "sidecar",
        type=Path,
        help=f"the {PROMPT_SUFFIX} file to use; its reference pictures are sent too",
    )
    args = parser.parse_args()
    sidecar: Path = args.sidecar

    try:
        return generate(sidecar)
    except (SidecarError, OSError, ValueError) as error:
        print(f"No image saved: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

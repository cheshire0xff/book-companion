# /// script
# requires-python = ">=3.12"
# ///
"""Make one image from a prompt sidecar with one of the generate-image skill's scripts.

With --tool codex (the default), Codex makes the image. With --tool manual, the user
makes it with any tool, through a page this opens in their browser; it waits until they
finish there, up to two hours, so run it in the background.

Run it in the library root. `book-library sidecar check --tool` reads the sidecar first,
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

GENERATE_IMAGE = Path(__file__).resolve().parents[1] / "generate-image"
TOOLS = {
    "codex": GENERATE_IMAGE / "generate_image.py",
    "manual": GENERATE_IMAGE / "manual_image.py",
}
LIBRARY = "book-library"
INSTALL = "uv tool install git+https://github.com/cheshire0xff/book-companion"

INCOMING = Path("_incoming", "images")
PROMPT_SUFFIX = ".prompt.md"
IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp", ".gif")
# Images named after a sidecar, such as those Codex or another manual page saves while the
# page is open, aren't offered on the manual page; they belong to their own sidecars.
SIDECAR_NAMED = r"[a-z0-9]+(?:-[a-z0-9]+)*-v\d+(?:-take\d+)?"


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


def read_sidecar(sidecar: Path, tool: str) -> Request:
    """The sidecar's prompt and reference pictures, if book-library finds no problem."""
    result = subprocess.run(
        [library(), "sidecar", "check", "--json", "--tool", tool, str(sidecar)],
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
            f"'sidecar check --json --tool', update it: {INSTALL}"
        ) from None
    if problems or not prompt:
        listed = "\n".join(f"  - {problem}" for problem in problems or ["no prompt"])
        raise SidecarError(f"{sidecar} can't be used yet:\n{listed}")
    return Request(prompt, references)


def choose_output(sidecar: Path) -> Path:
    """Return an unused path in _incoming/images/, named after the sidecar.

    A name is used if an image with any extension has it: the manual tool keeps the
    extension of the image the user brings."""
    if not sidecar.name.endswith(PROMPT_SUFFIX):
        raise SidecarError(f"{sidecar} isn't a {PROMPT_SUFFIX} file")
    if not INCOMING.is_dir():
        raise SidecarError(f"there is no {INCOMING} folder here; run this in the library root")
    base = sidecar.name.removesuffix(PROMPT_SUFFIX)
    names = (base if take == 1 else f"{base}-take{take}" for take in count(1))
    return next(
        INCOMING / f"{name}.png"
        for name in names
        if not any((INCOMING / f"{name}{suffix}").exists() for suffix in IMAGE_SUFFIXES)
    )


def generate(sidecar: Path, tool: str = "codex") -> int:
    """Run the generate-image script, which reports the result, and return its exit code."""
    output = choose_output(sidecar)
    request = read_sidecar(sidecar, tool)
    script = TOOLS[tool]
    if not script.is_file():
        raise SidecarError(f"the generate-image skill's script is missing: {script}")
    with tempfile.TemporaryDirectory() as folder:
        prompt_file = Path(folder, "prompt.txt")
        prompt_file.write_text(request.prompt, encoding="utf-8", newline="\n")
        command = ["uv", "run", "--script", str(script), str(prompt_file)]
        command += ["--output", str(output)]
        for reference in request.references:
            command += ["--reference", str(reference)]
        if tool == "manual":
            command += ["--skip", SIDECAR_NAMED]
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
    parser.add_argument(
        "--tool",
        choices=list(TOOLS),
        default="codex",
        help="codex, or manual for the user to make it through a page in their browser "
        "(default: codex)",
    )
    args = parser.parse_args()
    sidecar: Path = args.sidecar

    try:
        return generate(sidecar, args.tool)
    except (SidecarError, OSError, ValueError) as error:
        print(f"No image saved: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

# /// script
# requires-python = ">=3.12"
# ///
"""Make one image from a prompt sidecar with the generate-image skill's script.

Run it in the library root. `book-library sidecar check` reads the sidecar first, and it
must pass. The sidecar's prompt is passed on word for word, with the reference pictures
listed in it, in order. The image is saved unchanged in _incoming/images/, ready to import,
and `book-library sidecar generated` records it in the sidecar.
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from itertools import count
from pathlib import Path, PurePath

GENERATOR = Path(__file__).resolve().parents[1] / "generate-image" / "generate_image.py"
LIBRARY = "book-library"
INSTALL = "uv tool install git+https://github.com/cheshire0xff/book-companion"

INCOMING = Path("_incoming", "images")
PROMPT_SUFFIX = ".prompt.md"

# What the sidecar records for an image made with Codex.
TOOL = "Codex"
IMAGE_MODEL = "not reported (Codex's built-in image tool)"
COST = "Codex limits or credits of the user's ChatGPT plan; amount not reported"
ORIGINAL = re.compile(r"^Original: (.+)$", re.MULTILINE)  # as generate_image.py prints it


class SidecarError(Exception):
    """The image can't be made from this sidecar."""


class RecordError(Exception):
    """The image was made, but the sidecar doesn't say so yet."""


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
        [library(), "sidecar", "check", "--json", str(sidecar)],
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
        imported: str | None = report["imported"]
    except (ValueError, TypeError, KeyError):
        detail = result.stderr.strip() or result.stdout.strip() or "no report"
        raise SidecarError(
            f"{LIBRARY} couldn't check {sidecar} ({detail}). If it doesn't know "
            f"'sidecar check --json', or doesn't report 'imported', update it: {INSTALL}"
        ) from None
    if problems or not prompt:
        listed = "\n".join(f"  - {problem}" for problem in problems or ["no prompt"])
        raise SidecarError(f"{sidecar} can't be used yet:\n{listed}")
    if imported:
        raise SidecarError(
            f"{sidecar} already has an imported image, {Path(imported).name}. To make "
            "another image from the same prompt, make a new version of the sidecar."
        )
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


def codex_note(report: str, sidecar: Path, output: Path) -> str:
    """Where Codex keeps its original, from generated_images/ on, as the sidecar says it.

    A take after the first says which image it is about.
    """
    first = output.stem == sidecar.name.removesuffix(PROMPT_SUFFIX)
    label = "Codex original" if first else f"Codex original of {output.name}"
    found = ORIGINAL.search(report)
    if found is None:
        return f"{label}: not reported"
    original = PurePath(found.group(1).strip())
    parts = original.parts
    if "generated_images" in parts:
        parts = parts[parts.index("generated_images") :]
        return f"{label}: {'/'.join(parts)}"
    return f"{label}: {original.as_posix()}"


def quoted(argument: str) -> str:
    """An argument as it can be pasted into PowerShell or a POSIX shell (as book-search's
    shell_quote does it)."""
    if re.fullmatch(r"[\w./:\\-]+", argument):
        return argument
    if "'" not in argument:
        return f"'{argument}'"
    return '"' + re.sub(r'(["$`\\])', r"\\\1", argument) + '"'


def record(sidecar: Path, output: Path, report: str) -> None:
    """Record the new image in the sidecar with book-library sidecar generated."""
    arguments = ["sidecar", "generated", str(sidecar), str(output), "--tool", TOOL]
    arguments += ["--image-model", IMAGE_MODEL, "--cost", COST]
    arguments += ["--note", codex_note(report, sidecar, output)]
    by_hand = " ".join(quoted(argument) for argument in [LIBRARY, *arguments])
    try:
        result = subprocess.run(
            [library(), *arguments],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
    except (SidecarError, OSError) as error:
        raise RecordError(f"{error}. Record it with: {by_hand}") from error
    if result.returncode != 0:
        reason = result.stderr.strip() or result.stdout.strip() or "no reason given"
        raise RecordError(f"{reason}. Once that's fixed, record it with: {by_hand}")
    print(result.stdout.strip())


def generate(sidecar: Path) -> int:
    """Run the generate-image script, which reports the result, record the image in the
    sidecar, and return the script's exit code."""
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
        result = subprocess.run(
            command, stdout=subprocess.PIPE, encoding="utf-8", errors="replace", check=False
        )
    report = result.stdout or ""
    print(report, end="")
    if result.returncode == 0 and output.is_file():
        record(sidecar, output, report)
    return result.returncode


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
    except RecordError as error:
        print(
            f"The image was saved, but {sidecar} doesn't record it yet: {error}",
            file=sys.stderr,
        )
        return 1
    except (SidecarError, OSError, ValueError) as error:
        print(f"No image saved: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

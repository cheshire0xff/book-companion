# /// script
# requires-python = ">=3.12"
# ///
"""Make one image from a prompt sidecar with the generate-image skill's script.

Run it in the library root. It passes on the sidecar's prompt word for word, and the
image is saved unchanged in _incoming/images/, ready to import.
"""

import argparse
import re
import subprocess
import sys
import tempfile
from itertools import count
from pathlib import Path

GENERATOR = Path(__file__).resolve().parents[1] / "generate-image" / "generate_image.py"

INCOMING = Path("_incoming", "images")
PROMPT_SUFFIX = ".prompt.md"
PROMPT_SECTION = re.compile(r"^## Prompt[ \t]*$(.*?)(?=^## |\Z)", re.MULTILINE | re.DOTALL)


class SidecarError(Exception):
    """The image can't be made from this sidecar."""


def read_prompt(sidecar: Path) -> str:
    """Return the quoted text of the sidecar's Prompt section."""
    sections = PROMPT_SECTION.findall(sidecar.read_text(encoding="utf-8"))
    if len(sections) != 1:
        raise SidecarError(f"{sidecar} must have one '## Prompt' section")
    lines = sections[0].strip().splitlines()
    # Anything unquoted might be part of the prompt, so don't silently leave it out.
    if any(line and not line.startswith(">") for line in lines):
        raise SidecarError(f"every line of the prompt in {sidecar} must start with '>'")
    prompt = "\n".join(line.removeprefix(">").removeprefix(" ") for line in lines).strip()
    if not prompt:
        raise SidecarError(f"the prompt in {sidecar} is empty")
    return prompt


def choose_output(sidecar: Path) -> Path:
    """Return an unused path in _incoming/images/, named after the sidecar."""
    if not sidecar.name.endswith(PROMPT_SUFFIX):
        raise SidecarError(f"{sidecar} isn't a {PROMPT_SUFFIX} file")
    if not INCOMING.is_dir():
        raise SidecarError(f"there is no {INCOMING} folder here; run this in the library root")
    base = sidecar.name.removesuffix(PROMPT_SUFFIX)
    names = (base if take == 1 else f"{base}-take{take}" for take in count(1))
    return next(path for name in names if not (path := INCOMING / f"{name}.png").exists())


def generate(sidecar: Path, references: list[Path]) -> int:
    """Run the generate-image script, which reports the result, and return its exit code."""
    output = choose_output(sidecar)
    prompt = read_prompt(sidecar)
    if not GENERATOR.is_file():
        raise SidecarError(f"the generate-image skill's script is missing: {GENERATOR}")
    with tempfile.TemporaryDirectory() as folder:
        prompt_file = Path(folder, "prompt.txt")
        prompt_file.write_text(prompt, encoding="utf-8", newline="\n")
        command = ["uv", "run", "--script", str(GENERATOR), str(prompt_file)]
        command += ["--output", str(output)]
        for reference in references:
            command += ["--reference", str(reference)]
        return subprocess.run(command, check=False).returncode


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("sidecar", type=Path, help=f"the {PROMPT_SUFFIX} file to use")
    parser.add_argument(
        "--reference",
        type=Path,
        action="append",
        default=[],
        help="an image to send with the prompt, which must say how to use it; "
        "repeat for more, in the order the prompt mentions them",
    )
    args = parser.parse_args()
    sidecar: Path = args.sidecar
    references: list[Path] = args.reference

    try:
        return generate(sidecar, references)
    except (SidecarError, OSError, ValueError) as error:
        print(f"No image saved: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())

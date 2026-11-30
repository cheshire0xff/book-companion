# /// script
# requires-python = ">=3.12"
# dependencies = ["pydantic>=2.0"]
# ///
"""Make one image from a prompt sidecar with Codex's built-in image tool.

Run it in the library root. It tells Codex to use the sidecar's prompt word for word,
and saves the image unchanged in _incoming/images/, ready to import.

Uses the Codex limits of the signed-in ChatGPT plan, and may use its credits once
those run out. It never uses an API key and never retries.
"""

import argparse
import filecmp
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from itertools import count
from pathlib import Path
from uuid import UUID

from pydantic import BaseModel, ValidationError

INCOMING = Path("_incoming", "images")
PROMPT_SUFFIX = ".prompt.md"
PROMPT_SECTION = re.compile(r"^## Prompt[ \t]*$(.*?)(?=^## |\Z)", re.MULTILINE | re.DOTALL)

CHATGPT_LOGIN = "Logged in using ChatGPT"
API_KEY_VARIABLES = {"OPENAI_API_KEY", "CODEX_API_KEY"}
LOGIN_TIMEOUT_SECONDS = 30
IMAGE_TIMEOUT_SECONDS = 540

INSTRUCTIONS = """\
Generate exactly one image with the built-in image_gen tool.

Rules:
- Pass the text between <prompt> and </prompt> to image_gen verbatim. Do not add to, \
shorten, restructure or reword it.
- Call image_gen once only. If it fails or hits a limit, stop and report the exact \
error. Do not retry.
- Never use the CLI/API fallback, image_gen.py, an API key, or any other image service.
- Do not run shell commands, search the web, or create, copy, move or edit any files. \
Leave the image where the built-in tool saves it.
- When it is done, reply only "done"."""
NO_REFERENCES = "- There are no input images."
REFERENCES = """\
- The attached images are these files, in the same order. Pass all of them to image_gen \
in referenced_image_paths, in this order:"""


class GenerationError(Exception):
    """The image couldn't be made or saved."""


class Event(BaseModel):
    type: str
    thread_id: UUID | None = None


@dataclass(frozen=True)
class Run:
    thread_id: UUID  # names the folder Codex saves the image in
    last_message: str


def read_prompt(sidecar: Path) -> str:
    """Return the quoted text of the sidecar's Prompt section."""
    sections = PROMPT_SECTION.findall(sidecar.read_text(encoding="utf-8"))
    if len(sections) != 1:
        raise GenerationError(f"{sidecar} must have one '## Prompt' section")
    lines = sections[0].strip().splitlines()
    # Anything unquoted might be part of the prompt, so don't silently leave it out.
    if any(line and not line.startswith(">") for line in lines):
        raise GenerationError(f"every line of the prompt in {sidecar} must start with '>'")
    prompt = "\n".join(line.removeprefix(">").removeprefix(" ") for line in lines).strip()
    if not prompt:
        raise GenerationError(f"the prompt in {sidecar} is empty")
    return prompt


def build_request(prompt: str, references: list[Path]) -> str:
    """Put the prompt and any reference images into the instructions for Codex."""
    if references:
        inputs = "\n".join([REFERENCES, *(f"  - {path}" for path in references)])
    else:
        inputs = NO_REFERENCES
    return f"{INSTRUCTIONS}\n{inputs}\n\n<prompt>\n{prompt}\n</prompt>\n"


def choose_output(sidecar: Path) -> Path:
    """Return an unused path in _incoming/images/, named after the sidecar."""
    if not sidecar.name.endswith(PROMPT_SUFFIX):
        raise GenerationError(f"{sidecar} isn't a {PROMPT_SUFFIX} file")
    if not INCOMING.is_dir():
        raise GenerationError(f"there is no {INCOMING} folder here; run this in the library root")
    base = sidecar.name.removesuffix(PROMPT_SUFFIX)
    names = (base if take == 1 else f"{base}-take{take}" for take in count(1))
    return next(path for name in names if not (path := INCOMING / f"{name}.png").exists())


def find_codex() -> Path:
    """Return Codex from PATH, or from the newest ChatGPT extension for VS Code."""
    on_path = shutil.which("codex")
    if on_path is not None:
        return Path(on_path)
    name = "codex.exe" if os.name == "nt" else "codex"
    bundled = (Path.home() / ".vscode" / "extensions").glob(f"openai.chatgpt-*/bin/*/{name}")
    newest = max(bundled, key=lambda path: path.stat().st_mtime, default=None)
    if newest is None:
        raise GenerationError("Codex isn't installed")
    return newest


def environment() -> dict[str, str]:
    """Return the environment without the API keys that Codex could charge to."""
    return {
        name: value for name, value in os.environ.items() if name.upper() not in API_KEY_VARIABLES
    }


def check_login(codex: Path) -> None:
    result = subprocess.run(
        [str(codex), "login", "status"],
        capture_output=True,
        encoding="utf-8",
        env=environment(),
        timeout=LOGIN_TIMEOUT_SECONDS,
        check=False,
    )
    if CHATGPT_LOGIN not in result.stdout + result.stderr:
        raise GenerationError("Codex isn't signed in with ChatGPT")


def codex_command(
    codex: Path, folder: Path, last_message: Path, references: list[Path]
) -> list[str]:
    return [
        str(codex),
        "exec",
        "--json",
        "--sandbox",
        "read-only",
        "--skip-git-repo-check",
        "--ignore-user-config",
        # It only passes the prompt on, and more reasoning would use more of the limits.
        "-c",
        'model_reasoning_effort="low"',
        "-C",
        str(folder),
        "-o",
        str(last_message),
        # With a space, `--image` would also take the `-` below as a file.
        *(f"--image={path}" for path in references),
        "-",
    ]


def read_thread_id(events: str) -> UUID:
    """Return the ID of the Codex session, which names its image folder."""
    for line in events.splitlines():
        if not line.strip():
            continue
        event = Event.model_validate_json(line)
        if event.type == "thread.started" and event.thread_id is not None:
            return event.thread_id
    raise GenerationError("Codex didn't report its session ID")


def run_codex(codex: Path, prompt: str, references: list[Path]) -> Run:
    """Run Codex once, in an empty folder except for copies of the reference images.

    The copies keep the library's file names and folders out of the request.
    """
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        copies = [
            folder / f"reference-{number}{path.suffix}"
            for number, path in enumerate(references, start=1)
        ]
        for source, copy in zip(references, copies, strict=True):
            shutil.copyfile(source, copy)
        last_message = folder / "last-message.txt"
        result = subprocess.run(
            codex_command(codex, folder, last_message, copies),
            # As bytes, because in text mode Windows changes the prompt's line breaks.
            input=build_request(prompt, copies).encode(),
            capture_output=True,
            env=environment(),
            timeout=IMAGE_TIMEOUT_SECONDS,
            check=False,
        )
        events = result.stdout.decode(errors="replace")
        if result.returncode != 0:
            # The events come last because they say why a run failed.
            details = (result.stderr.decode(errors="replace") + events).strip()[-1000:]
            raise GenerationError(f"Codex failed ({result.returncode}): {details}")
        message = last_message.read_text(encoding="utf-8") if last_message.exists() else ""
        return Run(read_thread_id(events), message.strip())


def find_image(codex_home: Path, run: Run) -> Path:
    folder = codex_home / "generated_images" / str(run.thread_id)
    images = list(folder.glob("*.png"))
    if len(images) != 1:
        raise GenerationError(
            f"expected one image in {folder}, found {len(images)}. "
            f"Codex said: {run.last_message or 'nothing'}"
        )
    return images[0]


def save_copy(source: Path, output: Path) -> None:
    """Copy the image unchanged, without overwriting anything."""
    with source.open("rb") as image, output.open("xb") as file:
        shutil.copyfileobj(image, file)
    if not filecmp.cmp(source, output, shallow=False):
        raise GenerationError(f"{output} isn't an exact copy of {source}")


def generate(sidecar: Path, references: list[Path]) -> tuple[Path, Path]:
    """Make the image, and return the paths of the saved copy and Codex's original."""
    # Find every problem we can before using any of the plan's limits.
    output = choose_output(sidecar)
    prompt = read_prompt(sidecar)
    for reference in references:
        if not reference.is_file():
            raise GenerationError(f"{reference} isn't a file")
    codex = find_codex()
    check_login(codex)

    run = run_codex(codex, prompt, references)
    codex_home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    original = find_image(codex_home, run)
    save_copy(original, output)
    return output, original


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
        output, original = generate(sidecar, references)
    except subprocess.TimeoutExpired:
        print(
            "Codex took too long. It may still have made an image, so check its "
            "generated_images folder before trying again.",
            file=sys.stderr,
        )
        return 1
    except (GenerationError, OSError, ValidationError) as error:
        print(f"No image saved: {error}", file=sys.stderr)
        return 1
    print(f"Saved: {output}\nOriginal: {original}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

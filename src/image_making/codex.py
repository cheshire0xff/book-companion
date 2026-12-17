"""image-tools codex: make one image from a prompt with Codex's built-in image tool.

It tells Codex to use the prompt word for word, and saves an exact copy of the image.

Uses the Codex limits of the signed-in ChatGPT plan, and may use its credits once
those run out. It never uses an API key and never retries.
"""

import argparse
import filecmp
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from pydantic import BaseModel

from image_making.references import needs_png, png_copy

CHATGPT_LOGIN = "Logged in using ChatGPT"
API_KEY_VARIABLES = {"OPENAI_API_KEY", "CODEX_API_KEY"}
LOGIN_TIMEOUT_SECONDS = 30
IMAGE_TIMEOUT_SECONDS = 540
MAX_REFERENCES = 5  # the most that image_gen can include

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
- image_gen must get every attached image too. Set num_last_images_to_include to \
{count}, and leave out referenced_image_paths."""


class GenerationError(Exception):
    """The image couldn't be made or saved."""


class Event(BaseModel):
    type: str
    thread_id: UUID | None = None


@dataclass(frozen=True)
class Run:
    thread_id: UUID  # names the folder Codex saves the image in
    last_message: str


def read_prompt(prompt_file: Path) -> str:
    # PowerShell can start a file with a byte order mark, which isn't part of the prompt.
    prompt = prompt_file.read_text(encoding="utf-8-sig").strip()
    if not prompt:
        raise GenerationError(f"{prompt_file} is empty")
    return prompt


def build_request(prompt: str, reference_count: int) -> str:
    """Put the prompt into the instructions for Codex."""
    inputs = REFERENCES.format(count=reference_count) if reference_count else NO_REFERENCES
    return f"{INSTRUCTIONS}\n{inputs}\n\n<prompt>\n{prompt}\n</prompt>\n"


def check_output(output: Path) -> None:
    if output.suffix != ".png":
        raise GenerationError("the output file must end in .png")
    if output.exists():
        raise GenerationError(f"{output} already exists")
    if not output.parent.is_dir():
        raise GenerationError(f"{output.parent} isn't a folder")


def check_references(references: list[Path]) -> None:
    if len(references) > MAX_REFERENCES:
        raise GenerationError(f"there can be at most {MAX_REFERENCES} reference images")
    for reference in references:
        if not reference.is_file():
            raise GenerationError(f"{reference} isn't a file")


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
    try:
        result = subprocess.run(
            [str(codex), "login", "status"],
            capture_output=True,
            encoding="utf-8",
            env=environment(),
            timeout=LOGIN_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as error:
        raise GenerationError("Codex took too long to say if it's signed in") from error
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

    The copies keep the original file names and folders out of the request. An AVIF
    reference is copied as a PNG, since whether Codex takes AVIF is untested.
    """
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as name:
        folder = Path(name)
        copies = [
            folder / f"reference-{number}{'.png' if needs_png(path) else path.suffix}"
            for number, path in enumerate(references, start=1)
        ]
        for source, copy in zip(references, copies, strict=True):
            if needs_png(source):
                png_copy(source, copy)
            else:
                shutil.copyfile(source, copy)
        last_message = folder / "last-message.txt"
        result = subprocess.run(
            codex_command(codex, folder, last_message, copies),
            # As bytes, because in text mode Windows changes the prompt's line breaks.
            input=build_request(prompt, len(copies)).encode(),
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


def generate(prompt: str, output: Path, references: list[Path]) -> Path:
    """Make the image, save a copy, and return the path of Codex's original."""
    # Find every problem we can before using any of the plan's limits.
    check_output(output)
    check_references(references)
    codex = find_codex()
    check_login(codex)

    run = run_codex(codex, prompt, references)
    codex_home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    original = find_image(codex_home, run)
    save_copy(original, output)
    return original


def make(prompt: str, output: Path, references: list[Path]) -> int:
    """Make the image, print what happened, and return the exit status."""
    try:
        original = generate(prompt, output, references)
    except subprocess.TimeoutExpired:
        print(
            "Codex took too long. It may still have made an image, so check its "
            "generated_images folder before trying again.",
            file=sys.stderr,
        )
        return 1
    except (GenerationError, OSError, ValueError) as error:
        print(f"No image saved: {error}", file=sys.stderr)
        return 1
    print(f"Saved: {output}\nOriginal: {original}")
    return 0


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "prompt_file", nargs="?", type=Path, help="a UTF-8 text file that holds only the prompt"
    )
    parser.add_argument("--output", type=Path, help="a new .png file to save the image to")
    parser.add_argument(
        "--reference",
        type=Path,
        action="append",
        default=[],
        help="an image to send with the prompt, which must say how to use it; "
        f"repeat for more (up to {MAX_REFERENCES}), in the order the prompt mentions them",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="only check that Codex is installed and signed in with ChatGPT; makes no image",
    )


def run_command(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    prompt_file: Path | None = args.prompt_file
    output: Path | None = args.output
    try:
        if args.check:
            check_login(find_codex())
            print("Codex is installed and signed in with ChatGPT")
            return 0
        if prompt_file is None or output is None:
            parser.error("a prompt file and --output are needed to make an image")
        prompt = read_prompt(prompt_file)
    except (GenerationError, OSError, ValueError) as error:
        print(f"No image saved: {error}", file=sys.stderr)
        return 1
    return make(prompt, output, args.reference)

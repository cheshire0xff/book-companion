"""image-tools manual: let the user make one image from a prompt with any tool, through a
page in their browser.

The page shows the prompt and the reference pictures, ready to copy into an image
generator. The user brings the image back by dropping the downloaded file on the page,
pasting it, choosing it, or saving it into the output's folder, and can add the image
model, the cost and any change they made to the prompt. The image is saved unchanged,
without overwriting anything, and this prints what the user said. It waits until the user
finishes or cancels, or until the time runs out.

The page is served only on 127.0.0.1, at an address with a random token.
"""

import argparse
import base64
import binascii
import filecmp
import json
import re
import secrets
import shutil
import sys
import tempfile
import threading
import webbrowser
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, BinaryIO
from urllib.parse import unquote

from image_making import IMAGE_SUFFIXES, IMAGE_TYPES
from image_making.references import given_as

PAGE = Path(__file__).with_name("manual.html")
TIMEOUT_MINUTES = 120
MAX_IMAGE_BYTES = 50 * 1024 * 1024
MAX_REQUEST_BYTES = MAX_IMAGE_BYTES * 4 // 3 + 1024 * 1024  # base64, plus the details

# The image's type decides its extension, whatever the file was called.
SIGNATURES = {
    b"\x89PNG\r\n\x1a\n": ".png",
    b"\xff\xd8\xff": ".jpg",
    b"GIF87a": ".gif",
    b"GIF89a": ".gif",
}


class ManualError(Exception):
    """The image can't be saved."""


@dataclass(frozen=True)
class Details:
    """What the user says about the image; empty when they don't say."""

    model: str = ""
    cost: str = ""
    prompt: str = ""  # the prompt they used, if they changed it


@dataclass(frozen=True)
class Saved:
    path: Path
    source: str  # where the image came from, in words
    details: Details


def read_prompt(prompt_file: Path) -> str:
    # PowerShell can start a file with a byte order mark, which isn't part of the prompt.
    prompt = prompt_file.read_text(encoding="utf-8-sig").strip()
    if not prompt:
        raise ManualError(f"{prompt_file} is empty")
    return prompt


def image_suffix(data: bytes) -> str:
    """The extension for an image's bytes; anything else isn't accepted."""
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    if data[4:8] == b"ftyp" and data[8:12] in (b"avif", b"avis"):
        return ".avif"
    for signature, suffix in SIGNATURES.items():
        if data.startswith(signature):
            return suffix
    raise ManualError("that isn't a PNG, JPEG, WebP, AVIF or GIF image")


def taken(output: Path) -> Path | None:
    """A file already using the output's name, with any image extension."""
    return next((path for suffix in sorted(IMAGE_SUFFIXES)
                 if (path := output.with_suffix(suffix)).exists()), None)


def check_output(output: Path) -> None:
    if output.suffix.lower() not in IMAGE_SUFFIXES:
        raise ManualError(f"the output file must end in one of {', '.join(sorted(IMAGE_SUFFIXES))}")
    if (existing := taken(output)) is not None:
        raise ManualError(f"{existing} already exists")
    if not output.parent.is_dir():
        raise ManualError(f"{output.parent} isn't a folder")


def check_references(references: list[Path]) -> None:
    for reference in references:
        if not reference.is_file():
            raise ManualError(f"{reference} isn't a file")


@dataclass
class Session:
    """One image to bring back; the page's requests are answered from here."""

    prompt: str
    output: Path
    references: list[Path]
    skip: re.Pattern[str] | None = None  # names of images that belong to something else
    token: str = field(default_factory=lambda: secrets.token_urlsafe(18))
    saved: Saved | None = None
    cancelled: bool = False
    done: threading.Event = field(default_factory=threading.Event)  # nothing more is taken
    lock: threading.Lock = field(default_factory=threading.Lock)
    before: frozenset[str] = field(init=False)  # images in the folder before the page opened

    def __post_init__(self) -> None:
        self.before = frozenset(path.name for path in self._images())

    def _images(self) -> list[Path]:
        return sorted(path for path in self.output.parent.iterdir()
                      if path.suffix.lower() in IMAGE_SUFFIXES and path.is_file()
                      and not path.name.startswith("."))

    def info(self) -> dict[str, object]:
        return {
            "prompt": self.prompt,
            "references": [reference.name for reference in self.references],
            "reference_folders": sorted({str(reference.resolve().parent)
                                         for reference in self.references}),
            "folder": str(self.output.parent.resolve()),
        }

    def waiting(self) -> list[Path]:
        """Images saved into the output's folder since the page opened, once they have
        content: some browsers create the file empty and fill it in at the end."""
        return [path for path in self._images()
                if path.name not in self.before and not self._skipped(path)
                and path.stat().st_size > 0]

    def find_waiting(self, name: str) -> Path | None:
        return next((path for path in self.waiting() if path.name == name), None)

    def _skipped(self, image: Path) -> bool:
        own = image.stem.lower() == self.output.stem.lower()
        return not own and self.skip is not None and self.skip.fullmatch(image.stem) is not None

    def save_data(self, data: bytes, source: str, details: Details) -> Saved:
        if len(data) > MAX_IMAGE_BYTES:
            raise ManualError(f"the image is bigger than {MAX_IMAGE_BYTES // 1024 // 1024} MB")
        path = self.output.with_suffix(image_suffix(data))
        with self.lock:
            self._check_open()
            with _new_file(path) as file:
                file.write(data)
            if path.read_bytes() != data:
                path.unlink()
                raise ManualError(f"{path} isn't an exact copy of the image")
            self.saved = Saved(path, source, details)
            return self.saved

    def take_waiting(self, name: str, details: Details) -> Saved:
        """Give an image the user saved into the folder the output's name."""
        image = self.find_waiting(name)
        if image is None:
            raise ManualError(f"{name} isn't waiting in {self.output.parent} any more")
        with image.open("rb") as file:
            head = file.read(16)
        path = self.output.with_suffix(image_suffix(head))
        source = f"{name}, saved in {self.output.parent}"
        with self.lock:
            self._check_open()
            if path.name.lower() == image.name.lower():
                # Already the output's name, perhaps with other capitals.
                if path.exists() and not path.samefile(image):
                    raise ManualError(f"{path} already exists")
                image.rename(path)
            else:
                _move(image, path)
            self.saved = Saved(path, source, details)
            return self.saved

    def cancel(self) -> None:
        with self.lock:
            self._check_open()
            self.cancelled = True

    def close(self) -> None:
        """Refuse what the page sends from now on, once a save in progress is done."""
        with self.lock:
            self.done.set()

    def _check_open(self) -> None:
        if self.saved is not None:
            raise ManualError(f"the image is already saved as {self.saved.path.name}")
        if self.cancelled:
            raise ManualError("this page was cancelled")
        if self.done.is_set():
            raise ManualError("the script has stopped waiting, so nothing was saved")


@contextmanager
def _new_file(path: Path) -> Iterator[BinaryIO]:
    """A new file to write; it's removed again if writing it fails."""
    try:
        file = path.open("xb")
    except FileExistsError:
        raise ManualError(f"{path} already exists") from None
    try:
        with file:
            yield file
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def _move(image: Path, path: Path) -> None:
    """Copy the image to a new file, check the copy, and only then remove the image."""
    with image.open("rb") as original, _new_file(path) as copy:
        shutil.copyfileobj(original, copy)
    try:
        if not filecmp.cmp(image, path, shallow=False):
            raise ManualError(f"{path} isn't an exact copy of {image}")
        image.unlink()
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def details_from(body: dict[str, Any], prompt: str) -> Details:
    def text(name: str) -> str:
        value = body.get(name)
        return value.strip() if isinstance(value, str) else ""

    changed = text("prompt")
    return Details(text("model"), text("cost"), changed if changed != prompt else "")


class Handler(BaseHTTPRequestHandler):
    """Answers only 127.0.0.1:<port>/<token>/..., so other sites can't reach the page."""

    server: "Server"
    timeout = 30  # seconds a connection may stall before it is dropped

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        pass  # the agent reads stdout; the page's requests would bury the result

    def _route(self) -> str | None:
        """The path after the token, or None (after answering) for anything else."""
        expected = f"127.0.0.1:{self.server.server_address[1]}"
        prefix = f"/{self.server.session.token}/"
        if self.headers.get("Host") != expected or not self.path.startswith(prefix):
            self._not_found()
            return None
        return unquote(self.path[len(prefix):].split("?", 1)[0])

    def _send(self, status: HTTPStatus, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _not_found(self) -> None:
        self._send(HTTPStatus.NOT_FOUND, b"Not found", "text/plain")

    def _json(self, value: object, status: HTTPStatus = HTTPStatus.OK) -> None:
        self._send(status, json.dumps(value).encode(), "application/json")

    def _file(self, path: Path) -> None:
        content_type = IMAGE_TYPES.get(path.suffix.lower(), "application/octet-stream")
        self._send(HTTPStatus.OK, path.read_bytes(), content_type)

    def do_GET(self) -> None:  # noqa: N802
        route = self._route()
        session = self.server.session
        if route is None:
            return
        if route == "":
            self._send(HTTPStatus.OK, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif route == "info":
            self._json(session.info())
        elif route == "waiting":
            self._json([path.name for path in session.waiting()])
        elif (number := route.removeprefix("reference/")).isdigit() and (
            1 <= int(number) <= len(session.references)
        ):
            self._file(session.references[int(number) - 1])
        elif route.startswith("waiting/") and (
            image := session.find_waiting(route.removeprefix("waiting/"))
        ):
            self._file(image)
        else:
            self._not_found()

    def do_POST(self) -> None:  # noqa: N802
        route = self._route()
        session = self.server.session
        if route is None:
            return
        if route not in ("save", "cancel"):
            self._not_found()
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if not 0 <= length <= MAX_REQUEST_BYTES:
                raise ManualError("the image is too big")
            body = json.loads(self.rfile.read(length) or b"{}")
            if not isinstance(body, dict):
                raise ManualError("the page sent something unexpected")
            if route == "cancel":
                session.cancel()
                answer: dict[str, object] = {"cancelled": True}
            else:
                answer = {"saved": self._save(body).path.name}
        except (ManualError, OSError, ValueError) as error:
            self._json({"error": str(error)}, HTTPStatus.BAD_REQUEST)
            return
        # Before replying: if the tab is already closed, the reply fails, and the script
        # must still end.
        session.done.set()
        self._json(answer)

    def _save(self, body: dict[str, Any]) -> Saved:
        session = self.server.session
        details = details_from(body, session.prompt)
        waiting = body.get("waiting")
        if isinstance(waiting, str):
            return session.take_waiting(waiting, details)
        image = body.get("image")
        if not isinstance(image, str):
            raise ManualError("the page sent no image")
        try:
            data = base64.b64decode(image, validate=True)
        except binascii.Error:
            raise ManualError("the page sent an image it couldn't read") from None
        name = body.get("name")
        source = f"a file named {name}" if isinstance(name, str) and name else "pasted"
        return session.save_data(data, source, details)


class Server(ThreadingHTTPServer):
    # Closing waits for requests still being answered, such as the reply to a save, so
    # the page learns that its image was saved; Handler.timeout keeps that wait short.
    daemon_threads = False
    block_on_close = True

    def __init__(self, session: Session) -> None:
        super().__init__(("127.0.0.1", 0), Handler)
        self.session = session

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.server_address[1]}/{self.session.token}/"


def run(session: Session, timeout_minutes: float, open_browser: bool = True) -> Saved:
    """Serve the page until the user saves an image or cancels, or the time runs out."""
    with Server(session) as server:
        # A short poll interval lets shutdown() return quickly once the wait is over.
        thread = threading.Thread(
            target=server.serve_forever, kwargs={"poll_interval": 0.1}, daemon=True
        )
        thread.start()
        print(f"Page: {server.url}", flush=True)
        if open_browser and not webbrowser.open(server.url):
            print("Couldn't open a browser; open the page's address yourself.", flush=True)
        session.done.wait(timeout_minutes * 60)
        session.close()
        server.shutdown()
    if session.saved is not None:
        return session.saved
    if session.cancelled:
        raise ManualError("the user cancelled on the page")
    raise ManualError(f"nobody finished the page in {timeout_minutes:g} minutes")


def report(saved: Saved) -> str:
    lines = [f"Saved: {saved.path}", f"From: {saved.source}"]
    if saved.details.model:
        lines.append(f"Image model: {saved.details.model}")
    if saved.details.cost:
        lines.append(f"Cost: {saved.details.cost}")
    if saved.details.prompt:
        lines += ["Changed prompt:", saved.details.prompt]
    return "\n".join(lines)


def make(
    prompt: str,
    output: Path,
    references: list[Path],
    skip: re.Pattern[str] | None = None,
    timeout_minutes: float = TIMEOUT_MINUTES,
    open_browser: bool = True,
) -> int:
    """Open the page and wait for the image, print what happened, and return the exit
    status."""
    try:
        check_output(output)
        check_references(references)
        if not PAGE.is_file():
            raise ManualError(f"the page is missing: {PAGE}")
        # The page shows the folder of the references, for generators that need a file:
        # an AVIF one is shown as a PNG copy, in a folder of its own outside the library.
        with tempfile.TemporaryDirectory(prefix="references-",
                                         ignore_cleanup_errors=True) as folder:
            given = given_as(references, Path(folder))
            saved = run(Session(prompt, output, given, skip), timeout_minutes, open_browser)
    except KeyboardInterrupt:
        print("No image saved: stopped", file=sys.stderr)
        return 1
    except (ManualError, OSError, ValueError) as error:
        print(f"No image saved: {error}", file=sys.stderr)
        return 1
    print(report(saved))
    return 0


def add_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "prompt_file", type=Path, help="a UTF-8 text file that holds only the prompt"
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="the new file to save the image to; its extension changes to match the image "
        "(.png, .jpg, .webp, .avif or .gif)",
    )
    parser.add_argument(
        "--reference",
        type=Path,
        action="append",
        default=[],
        help="a picture to show with the prompt, which must say how to use it; repeat for "
        "more, in the order the prompt mentions them; an AVIF one is shown as a PNG copy",
    )
    parser.add_argument(
        "--skip",
        type=re.compile,
        metavar="PATTERN",
        help="don't offer images saved into the folder whose names, without the extension, "
        "match this regular expression, such as those another tool makes there; an image "
        "with the output's name is always offered",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=TIMEOUT_MINUTES,
        metavar="MINUTES",
        help=f"stop waiting after this many minutes (default: {TIMEOUT_MINUTES})",
    )
    parser.add_argument(
        "--no-browser", action="store_true", help="only print the page's address"
    )


def run_command(args: argparse.Namespace, parser: argparse.ArgumentParser) -> int:
    try:
        prompt = read_prompt(args.prompt_file)
    except (ManualError, OSError, ValueError) as error:
        print(f"No image saved: {error}", file=sys.stderr)
        return 1
    return make(prompt, args.output, args.reference, args.skip, args.timeout,
                not args.no_browser)

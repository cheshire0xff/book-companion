# /// script
# requires-python = ">=3.12"
# ///
"""Save a rejected image and its prompt sidecar in _rejected/, to learn from later.

Run it in the library root, once for each image. It takes an image from _incoming/images/,
never an imported one. It saves and checks copies of both files before it removes anything,
and never overwrites a file. The sidecar stays in pics/ too while another image needs it.
"""

import argparse
import hashlib
import re
import shutil
import subprocess
import sys
import uuid
from dataclasses import dataclass
from datetime import date
from pathlib import Path

PLUGIN = Path(__file__).resolve().parents[2]

BOOKS = Path("books")
INCOMING = Path("_incoming", "images")
REJECTED = Path("_rejected")
PICS = "pics"
PROMPT_SUFFIX = ".prompt.md"
IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".webp", ".gif"})
FILENAME_FIELD = re.compile(r"^- Original image filename:(.*)$", re.MULTILINE)


class RejectError(Exception):
    """The image can't be rejected."""


@dataclass(frozen=True)
class Rejection:
    """Why an image was rejected, and whether its sidecar must stay in pics/."""

    reason: str | None = None  # the user's own
    note: str | None = None  # what the agent noticed
    keep_sidecar: bool = False


def named_after(image: Path, base: str) -> bool:
    """Whether the image has the sidecar's name, or that name with a take number."""
    return re.fullmatch(rf"{re.escape(base)}(-take\d+)?", image.stem) is not None


def belongs_to(image: Path, base: str, sidecar_text: str) -> bool:
    """Whether the image is named after the sidecar, or listed as its original image."""
    listed = " ".join(FILENAME_FIELD.findall(sidecar_text))
    name = rf"(?<![\w.-]){re.escape(image.name)}(?![\w-])"
    return named_after(image, base) or re.search(name, listed) is not None


def images_in(folder: Path) -> list[Path]:
    return [path for path in folder.iterdir() if path.suffix.lower() in IMAGE_SUFFIXES]


def check_paths(sidecar: Path, image: Path) -> None:
    """Make sure that these are a sidecar in pics/ and an image that isn't imported."""
    if not BOOKS.is_dir() or not INCOMING.is_dir():
        raise RejectError(f"there is no {BOOKS} or {INCOMING} here; run this in the library root")
    for path in (sidecar, image):
        if not path.is_file():
            raise RejectError(f"{path} isn't a file")
    if not sidecar.name.endswith(PROMPT_SUFFIX):
        raise RejectError(f"{sidecar} isn't a {PROMPT_SUFFIX} file")
    in_books = sidecar.resolve().is_relative_to(BOOKS.resolve())
    if not in_books or sidecar.resolve().parent.name != PICS:
        raise RejectError(f"{sidecar} isn't in a {PICS} folder in {BOOKS}")
    if image.suffix.lower() not in IMAGE_SUFFIXES:
        raise RejectError(f"{image} isn't an image")
    if image.resolve().parent != INCOMING.resolve():
        raise RejectError(f"{image} isn't in {INCOMING}; imported images are never rejected")


def choose_destination(sidecar: Path, image: Path, content: bytes) -> Path:
    """Return the image's folder: the entity's own path, then the image's name and a code.

    The code comes from the image itself, so a reused version number can't clash, and the
    same image can't be saved twice.
    """
    entity = sidecar.resolve().parent.parent.relative_to(BOOKS.resolve())
    base = sidecar.name.removesuffix(PROMPT_SUFFIX)
    name = image.stem if named_after(image, base) else base
    code = hashlib.sha256(content).hexdigest()[:8]
    return REJECTED / entity / f"{name}-{code}"


def skill_version() -> str:
    """Return the Git commit of these skills, and whether they have uncommitted changes."""

    def git(*arguments: str) -> str:
        command = ["git", "-C", str(PLUGIN), *arguments]
        result = subprocess.run(
            command, capture_output=True, encoding="utf-8", errors="replace", check=True
        )
        return result.stdout.strip()

    try:
        # An installed copy might be inside some other repository, whose commit says nothing.
        if Path(git("rev-parse", "--show-toplevel")).resolve() != PLUGIN:
            return "unknown"
        commit = git("rev-parse", "--short", "HEAD")
        changed = git("status", "--porcelain", "--", "skills")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return f"{commit}, with uncommitted changes" if changed else commit


def rejection_section(image: Path, sidecar: Path, rejection: Rejection, kept: bool) -> str:
    """Return the section to add to the saved copy of the sidecar."""

    def one_line(text: str | None, default: str) -> str:
        return " ".join((text or "").split()) or default

    return "\n".join(
        [
            "## Rejection",
            f"- Rejected: {date.today().isoformat()}",
            f"- Reason given by the user: {one_line(rejection.reason, 'not given')}",
            f"- Noticed by the agent: {one_line(rejection.note, 'nothing recorded')}",
            f"- Image: {image.name}",
            f"- Sidecar: {sidecar.name} ({'also kept in pics/' if kept else 'moved here'})",
            f"- Skill version when rejected (the prompt may be older): {skill_version()}",
            "",
        ]
    )


def add_section(sidecar: bytes, section: str) -> bytes:
    """Add a section to the end of a sidecar, with the same line breaks."""
    newline = b"\r\n" if b"\r\n" in sidecar else b"\n"
    gap = newline if sidecar.endswith(b"\n") else newline * 2
    return sidecar + gap + section.encode().replace(b"\n", newline)


def save(destination: Path, files: dict[str, bytes]) -> None:
    """Write and check the files in a temporary folder, then give it its final name."""
    REJECTED.mkdir(exist_ok=True)
    ignore = REJECTED / ".gitignore"
    if not ignore.exists():
        ignore.write_text("# Rejected images stay out of Git.\n*\n", encoding="utf-8")
    temporary = REJECTED / f"tmp-{uuid.uuid4().hex[:8]}"
    temporary.mkdir()
    try:
        for name, content in files.items():
            path = temporary / name
            path.write_bytes(content)
            if path.read_bytes() != content:
                raise RejectError(f"the copy in {path} isn't the same")
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary.rename(destination)
    except BaseException:
        shutil.rmtree(temporary, ignore_errors=True)
        raise


def reject(sidecar: Path, image: Path, rejection: Rejection) -> tuple[Path, bool]:
    """Save both files, then remove them, unless the sidecar must stay.

    Return the new folder, and whether the sidecar stayed in pics/.
    """
    check_paths(sidecar, image)
    sidecar_content, image_content = sidecar.read_bytes(), image.read_bytes()
    text = sidecar_content.decode("utf-8-sig").replace("\r\n", "\n")
    base = sidecar.name.removesuffix(PROMPT_SUFFIX)
    if not belongs_to(image, base, text):
        raise RejectError(
            f"{image.name} may not belong to {sidecar.name}: it isn't named after it, or "
            "listed in its 'Original image filename'"
        )
    destination = choose_destination(sidecar, image, image_content)
    if destination.exists():
        raise RejectError(f"this image was already saved in {destination}; check it first")

    staged = [path for path in images_in(INCOMING) if not path.samefile(image)]
    needed = any(belongs_to(path, base, text) for path in staged)
    imported = any(path.stem == base for path in images_in(sidecar.parent))
    kept = rejection.keep_sidecar or needed or imported

    section = rejection_section(image, sidecar, rejection, kept)
    files = {
        f"image{image.suffix.lower()}": image_content,
        "prompt.md": add_section(sidecar_content, section),
    }
    save(destination, files)
    try:
        image.unlink()
        if not kept:
            sidecar.unlink()
    except OSError as error:
        raise RejectError(
            f"both files are saved in {destination}, but not all the old ones could be "
            f"removed: {error}"
        ) from error
    return destination, kept


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("sidecar", type=Path, help=f"the image's {PROMPT_SUFFIX} file")
    parser.add_argument("image", type=Path, help=f"the rejected image, in {INCOMING}")
    parser.add_argument("--reason", help="why the user rejected it, only if they said so")
    parser.add_argument("--note", help="what the agent noticed, kept apart from the reason")
    parser.add_argument(
        "--keep-sidecar",
        action="store_true",
        help="also keep the sidecar in pics/, to use its prompt again",
    )
    args = parser.parse_args()
    sidecar: Path = args.sidecar
    image: Path = args.image
    rejection = Rejection(args.reason, args.note, args.keep_sidecar)

    try:
        destination, kept = reject(sidecar, image, rejection)
    except (RejectError, OSError, ValueError) as error:
        print(f"Not finished: {error}", file=sys.stderr)
        return 1
    print(f"Saved: {destination}")
    print(f"Sidecar: {'also kept in pics/' if kept else 'moved'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

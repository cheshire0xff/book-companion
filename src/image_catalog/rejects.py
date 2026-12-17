"""sidecar reject: keep a rejected image and its sidecar in _rejected/.

Rejected images help improve the prompts and skills, so they are kept, not deleted. Each
gets its own folder, _rejected/<the folder's path in the content folder>/<name>-<code>/,
holding the image as image.<ext>, stored as the catalogue's settings say (store.py), and
a copy of the sidecar as prompt.md, with a
"## Rejection" section added at its end. The code comes from the image, so a reused
version number can't clash and the same image can't be saved twice. Both copies are
written and checked before anything is removed, and no file is overwritten. The sidecar
also stays in pics/ while another image needs it. Unless _rejected/ already has a
.gitignore, it gets one that keeps its images out of Git; the viewer shows them.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import uuid
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from image_catalog import settings
from image_catalog.catalog import Catalog
from image_catalog.errors import CatalogError
from image_catalog.layout import PROMPT_SUFFIX, REJECTED, REJECTED_PROMPT
from image_catalog.settings import Images
from image_catalog.sidecars import imported_image, located, named_after, pick_image
from image_catalog.store import store


def _checkout(start: Path) -> Path | None:
    """The nearest folder above `start` with a cheshire-skills checkout's plugins/ and
    pyproject.toml."""
    return next((folder for folder in start.parents
                 if (folder / "plugins").is_dir() and (folder / "pyproject.toml").is_file()),
                None)


# The cheshire-skills checkout this package runs from, if it runs from one (an editable
# install). Its plugins/ holds the skills whose version a rejection records.
CHECKOUT = _checkout(Path(__file__).resolve())


@dataclass(frozen=True)
class Rejection:
    """Why an image was rejected, and whether its sidecar must stay in pics/."""

    reason: str | None = None  # the user's own
    note: str | None = None  # what the agent noticed
    keep_sidecar: bool = False


@dataclass(frozen=True)
class Rejected:
    folder: Path  # the image's folder in _rejected/
    sidecar_kept: bool  # the sidecar is also still in pics/
    original: Path | None = None  # in _originals/, if the settings converted the image


def reject(path: Path, image: Path | None, rejection: Rejection, catalog: Catalog) -> Rejected:
    """Save the image and its sidecar in _rejected/, then remove them, unless the sidecar
    must stay. Without `image`, it is the one image waiting under the sidecar's name. The
    image is stored as the catalogue's settings say (store.py)."""
    path, root = located(path, catalog)
    images = settings.load(root, catalog).images
    image, other_takes = pick_image(root, path, image, catalog)
    sidecar_content, image_content = path.read_bytes(), image.read_bytes()
    folder = _folder(root, catalog, path, image, image_content)
    if folder.exists():
        raise CatalogError(f"this image was already saved in {folder}; check it first.")

    kept = rejection.keep_sidecar or bool(other_takes) or imported_image(path) is not None
    section = _section(image, path, rejection, kept)
    original = _save(root, folder, image, images, {
        REJECTED_PROMPT: _add_section(sidecar_content, section),
    })
    try:
        image.unlink()
        if not kept:
            path.unlink()
    except OSError as error:
        raise CatalogError(f"both files are saved in {folder}, but not all the old ones could "
                        f"be removed: {error}") from error
    return Rejected(folder, kept, original)


def _folder(root: Path, catalog: Catalog, path: Path, image: Path, content: bytes) -> Path:
    """The image's folder: the path of the sidecar's folder in the content folder, then
    the image's name and a code."""
    entity = path.parent.parent.relative_to(root / catalog.content)
    base = path.name.removesuffix(PROMPT_SUFFIX)
    name = image.stem if named_after(image, base) else base
    code = hashlib.sha256(content).hexdigest()[:8]
    return root / REJECTED / entity / f"{name}-{code}"


def skill_version() -> str:
    """The Git commit of the skills, and whether they have uncommitted changes; unknown
    unless this package runs from a cheshire-skills checkout."""

    if CHECKOUT is None:
        return "unknown"
    checkout = CHECKOUT

    def git(*arguments: str) -> str:
        result = subprocess.run(["git", "-C", str(checkout), *arguments], capture_output=True,
                                encoding="utf-8", errors="replace", check=True)
        return result.stdout.strip()

    try:
        # An installed copy might be inside some other repository, whose commit says nothing.
        if Path(git("rev-parse", "--show-toplevel")).resolve() != checkout:
            return "unknown"
        commit = git("rev-parse", "--short", "HEAD")
        changed = git("status", "--porcelain", "--", "plugins")
    except (OSError, subprocess.CalledProcessError):
        return "unknown"
    return f"{commit}, with uncommitted changes" if changed else commit


def _section(image: Path, path: Path, rejection: Rejection, kept: bool) -> str:
    """The section added to the saved copy of the sidecar. The viewer shows its fields."""

    def one_line(text: str | None, default: str) -> str:
        return " ".join((text or "").split()) or default

    return "\n".join([
        "## Rejection",
        f"- Rejected: {date.today().isoformat()}",
        f"- Reason given by the user: {one_line(rejection.reason, 'not given')}",
        f"- Noticed by the agent: {one_line(rejection.note, 'nothing recorded')}",
        f"- Image: {image.name}",
        f"- Sidecar: {path.name} ({'also kept in pics/' if kept else 'moved here'})",
        f"- Skill version when rejected (the prompt may be older): {skill_version()}",
        "",
    ])


def _add_section(sidecar: bytes, section: str) -> bytes:
    """Add a section to the end of a sidecar, with the same line breaks."""
    newline = b"\r\n" if b"\r\n" in sidecar else b"\n"
    gap = newline if sidecar.endswith(b"\n") else newline * 2
    return sidecar + gap + section.encode().replace(b"\n", newline)


def _save(root: Path, destination: Path, image: Path, images: Images,
          files: dict[str, bytes]) -> Path | None:
    """Store the image as image.<ext>, and write and check the files, in a temporary
    folder, then give it its final name. Returns where the image's original was kept, if
    the settings converted it."""
    rejected = root / REJECTED
    rejected.mkdir(exist_ok=True)
    ignore = rejected / ".gitignore"
    if not ignore.exists():
        ignore.write_text("# Rejected images stay out of Git.\n*\n", encoding="utf-8")
    temporary = rejected / f"tmp-{uuid.uuid4().hex[:8]}"
    temporary.mkdir()
    stored = None
    try:
        stored = store(image, temporary / f"image{image.suffix.lower()}", root, images,
                       moved_to=destination)
        for name, content in files.items():
            file = temporary / name
            file.write_bytes(content)
            if file.read_bytes() != content:
                raise CatalogError(f"the copy in {file} isn't the same.")
        destination.parent.mkdir(parents=True, exist_ok=True)
        temporary.rename(destination)
    except BaseException:
        shutil.rmtree(temporary, ignore_errors=True)
        if stored is not None and stored.original is not None:
            stored.original.unlink(missing_ok=True)
        raise
    return stored.original

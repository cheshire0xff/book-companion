"""A static copy of a catalogue's viewer, for any web host: each page as an index.html
with relative links, in a folder per layout, the images, and the viewer's own files,
without forms.

Each layout's pages go in a folder of their own (wall/, ...), so every layout has its own
address; the page the viewer serves at /<path> is <layout>/<path>/index.html, and its
layout switch is links to the same page in the other folders. The root index.html is the
default layout's home, with its links into that layout's folder. Only the HTML is
written once per layout: the images and the viewer's own files are shared.

The links are relative, so the copy works at a domain's root, under a path such as
/image-gallery/, or from any folder a static server serves. A catalogue renders its pages
through `Export.view`, which tells them that nothing live is there (no favorite buttons,
no prompts waiting for an image) and which file shows each image:

- at full size, the stored image as it is, except a PNG, which gets a WebP web copy, so
  nothing is compressed twice and the site stays small;
- as a thumbnail, a WebP copy THUMB_WIDTH pixels wide.

Both copies are turned upright as the image's orientation says, as browsers show the image
itself, since a WebP copy carries no orientation of its own.

Web copies and thumbnails are cached in the catalogue's _cache/ by the image's content, so
an export encodes only new images. A PNG that converting would damage (an animated one,
or 16-bit greyscale) is published as it is, without a thumbnail.

Exporting again into the same folder replaces the export's own earlier output: the folder's
MANIFEST lists what it wrote, files that are already the same are left alone, and only
files it wrote before and no longer produces are removed. It never touches any other file,
or .git, and refuses to overwrite a file it didn't write. An export that stops partway,
such as on a full disk, has already listed what it was going to write, so exporting again
finishes it.
"""

from __future__ import annotations

import filecmp
import hashlib
import os
import posixpath
import re
import shutil
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from urllib.parse import quote

from PIL import Image as Pillow

from image_catalog.catalog import Catalog
from image_catalog.errors import CatalogError
from image_catalog.layout import INCOMING, ORIGINALS, REJECTED
from image_catalog.store import EIGHT_BIT
from image_catalog.view import assets
from image_catalog.view.frame import document
from image_catalog.view.layouts import BUILT, DEFAULT, Layout
from image_catalog.view.model import Page
from image_catalog.view.parts import View
from image_catalog.view.scan import TURNS, image_orientation, orientation
from image_catalog.view.themes import Palette

MANIFEST = ".export-manifest"
NOJEKYLL = ".nojekyll"  # tells GitHub Pages to serve the files as they are, without Jekyll
INDEX = "index.html"
CACHE = "_cache"
CACHE_IGNORE = "# Web copies and thumbnails made by exports; they can be made again.\n*\n"
WEB_COPIED = frozenset({".png"})  # shown full size as a WebP web copy; the rest as they are
WEB_QUALITY = 85  # a 1.5 MB PNG becomes about 160 KiB
THUMB_WIDTH = 480  # pixels; cards are at most about 240 CSS pixels wide
THUMB_QUALITY = 80  # about 27 KiB a thumbnail
WEB_SUFFIX = ".web.webp"
THUMB_SUFFIX = ".thumb.webp"

type Source = bytes | Path  # a file's content, or the file to copy it from


@dataclass(frozen=True)
class Summary:
    pages: int  # pages of the catalogue, each written once per layout
    layouts: int
    images: int
    written: int  # files written, new or changed
    unchanged: int
    removed: int  # files of an earlier export that it no longer produces
    encoded: int  # web copies and thumbnails made, not taken from the cache


@dataclass(frozen=True)
class _Published:
    full: Path  # where the image is shown at full size, as a path in the catalogue
    thumb: Path


class Export:
    """One export of a catalogue into `out`: add its pages with `page`, then `write`."""

    def __init__(self, root: Path, out: Path, catalog: Catalog, palette: Palette,
                 layout: Layout = DEFAULT) -> None:
        self.root = root.resolve()
        self.out = out.resolve()
        self.catalog = catalog
        self.palette = palette
        self.layout = layout  # whose home is the root page
        _check_out(self.root, self.out, catalog)
        self.view = View(live=False, full=self._full, thumb=self._thumb,
                         thumb_width=THUMB_WIDTH)
        self._files: dict[PurePosixPath, Source] = {}
        self._published: dict[Path, _Published] = {}
        self._pages = 0
        self._encoded = 0

    def page(self, url: str, page: Page) -> None:
        """Add the page that the viewer serves at `url`, a folder's path such as
        /gallery/dragons/, as that folder's index.html in each layout's folder, and the
        home page also as the root's."""
        if not url.startswith("/") or not url.endswith("/"):
            raise ValueError(f"not a page's path: {url}")
        for layout in BUILT:
            html = in_layout(document(page, self.palette, url, layout, live=False), layout)
            folder = f"/{layout.value}{url}"
            self._add(PurePosixPath(folder.strip("/"), INDEX),
                      relative_links(html, quote(folder)).encode("utf-8"))
            if url == "/" and layout is self.layout:
                self._add(PurePosixPath(INDEX), relative_links(html, "/").encode("utf-8"))
        self._pages += 1

    def write(self) -> Summary:
        """Write every file that isn't already the same, remove what an earlier export
        wrote and this one doesn't, and record what it wrote."""
        self._add(PurePosixPath(NOJEKYLL), b"")
        for name, content in assets.every():
            self._add(PurePosixPath(assets.url(name).strip("/")), content)
        earlier = self._manifest()
        for path in self._files:
            target = self.out / path
            if path not in earlier and (target.exists() or target.is_symlink()):
                raise CatalogError(f"{target} exists, and no export wrote it; nothing was "
                                   "written. Export into an empty folder, or one an export "
                                   "wrote.")
        written = unchanged = 0
        try:
            if self._files.keys() - earlier:  # if it stops partway, they are still its own
                self._write_manifest(earlier | self._files.keys())
            for path, source in sorted(self._files.items()):
                if _same(self.out / path, source):
                    unchanged += 1
                else:
                    _put(self.out / path, source)
                    written += 1
            stale = sorted(earlier - self._files.keys())
            for path in stale:
                (self.out / path).unlink(missing_ok=True)
                _remove_empty_folders((self.out / path).parent, self.out)
            self._write_manifest(self._files.keys())
        except OSError as error:
            raise CatalogError(f"The export into {self.out} stopped partway: {error}. Export "
                               "again to finish it.") from error
        return Summary(self._pages, len(BUILT), len(self._published), written, unchanged,
                       len(stale), self._encoded)

    # Images

    def _full(self, image: Path) -> Path:
        return self._publish(image).full

    def _thumb(self, image: Path) -> Path:
        return self._publish(image).thumb

    def _publish(self, image: Path) -> _Published:
        image = image.resolve()
        if (found := self._published.get(image)) is not None:
            return found
        relative = PurePosixPath(image.relative_to(self.root).as_posix())
        digest = _digest(image)
        full: tuple[PurePosixPath, Source] = (relative, image)
        thumb = full
        if self._convertible(image):
            # A turned image's copies have names of their own: earlier exports cached them
            # as stored.
            upright = "-upright" if image_orientation(image) != 1 else ""
            if image.suffix.lower() in WEB_COPIED:
                full = (relative.with_name(image.stem + WEB_SUFFIX),
                        self._cached(image, f"{digest}{upright}-web-q{WEB_QUALITY}.webp", None,
                                     WEB_QUALITY))
            thumb = (relative.with_name(image.stem + THUMB_SUFFIX),
                     self._cached(image, f"{digest}{upright}-thumb{THUMB_WIDTH}"
                                  f"-q{THUMB_QUALITY}.webp", THUMB_WIDTH, THUMB_QUALITY))
        for path, source in (full, thumb):
            self._add(path, source)
        published = _Published(self.root / full[0], self.root / thumb[0])
        self._published[image] = published
        return published

    def _convertible(self, image: Path) -> bool:
        """Whether a web copy and a thumbnail can be made without damage."""
        try:
            with Pillow.open(image) as opened:
                return opened.mode in EIGHT_BIT and not (
                    image.suffix.lower() in WEB_COPIED and getattr(opened, "is_animated", False))
        except OSError as error:
            raise CatalogError(f"{image} can't be read as an image: {error}") from error

    def _cached(self, image: Path, name: str, width: int | None, quality: int) -> Path:
        """The WebP copy of `image` in the cache, made now if it isn't there: upright, and
        at most `width` pixels wide, or full size."""
        cache = self.root / CACHE
        cached = cache / name
        if cached.is_file():
            return cached
        try:
            with Pillow.open(image) as opened:
                opened.seek(0)  # an animated GIF's thumbnail is its first frame
                turn = TURNS.get(orientation(opened))
                picture = opened.convert("RGBA" if opened.has_transparency_data else "RGB")
        except OSError as error:
            raise CatalogError(f"{image} can't be read as an image: {error}") from error
        if turn is not None:
            picture = picture.transpose(turn)
        if width is not None:
            picture.thumbnail((width, picture.height), Pillow.Resampling.LANCZOS)
        temporary = cached.with_name(cached.name + ".tmp")
        try:
            if not cache.is_dir():
                cache.mkdir()
                (cache / ".gitignore").write_text(CACHE_IGNORE, encoding="utf-8")
            picture.save(temporary, "WEBP", quality=quality)
            os.replace(temporary, cached)
        except OSError as error:
            raise CatalogError(f"{cached} can't be written: {error}") from error
        self._encoded += 1
        return cached

    # Files

    def _add(self, path: PurePosixPath, source: Source) -> None:
        existing = self._files.get(path)
        if existing is not None and existing != source:
            raise CatalogError(f"two files of the export would both be {path}.")
        self._files[path] = source

    def _manifest(self) -> set[PurePosixPath]:
        """What an earlier export wrote here, leaving out anything that isn't a plain path
        inside the folder."""
        try:
            lines = (self.out / MANIFEST).read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            return set()
        except (OSError, UnicodeDecodeError) as error:
            raise CatalogError(f"{self.out / MANIFEST} can't be read: {error}") from error
        paths = set()
        for line in lines:
            path = PurePosixPath(line)
            if not line.strip() or "\0" in line or path.is_absolute() or ".." in path.parts:
                continue
            # As this system reads it: on Windows, C:/x and ..\x are outside the folder.
            target = Path(os.path.normpath(self.out / line))
            if target == self.out or not target.is_relative_to(self.out):
                continue
            inside = PurePosixPath(target.relative_to(self.out).as_posix())
            if inside.parts[0].casefold() not in (".git", MANIFEST):
                paths.add(inside)
        return paths

    def _write_manifest(self, paths: Iterable[PurePosixPath]) -> None:
        _put(self.out / MANIFEST, "".join(f"{path}\n" for path in sorted(paths)).encode("utf-8"))


def _check_out(root: Path, out: Path, catalog: Catalog) -> None:
    if root.is_relative_to(out):
        raise CatalogError(f"{out} holds the {catalog.name} itself; export into a folder of "
                           "its own.")
    if out.is_relative_to(root):
        first = out.relative_to(root).parts[0]
        if first in (catalog.content, INCOMING, ORIGINALS, REJECTED, CACHE):
            raise CatalogError(f"{out} is inside the {catalog.name}'s {first}/; export into "
                               "a folder of its own.")
    if out.exists() and not out.is_dir():
        raise CatalogError(f"{out} isn't a folder.")


_LINK = re.compile(r'\b(href|src)="(/[^"]*)"')
_SRCSET = re.compile(r'\bsrcset="([^"]*)"')
_FOLDERS = tuple(f"/{layout.value}/" for layout in Layout)


def in_layout(html: str, layout: Layout) -> str:
    """The page's links to pages (paths that end with /, before any #) moved into the
    layout's folder; links to files, and those already in a layout's folder, stay."""
    def move(match: re.Match[str]) -> str:
        target = match[2]
        if not target.partition("#")[0].endswith("/") or target.startswith(_FOLDERS):
            return match[0]
        return f'{match[1]}="/{layout.value}{target}"'
    return _LINK.sub(move, html)


def relative_links(html: str, page: str) -> str:
    """The page's links that start at the site's root, srcset's included, made relative
    to the page, a folder's percent-encoded URL path such as /gallery/dragons/."""
    def srcset(match: re.Match[str]) -> str:
        candidates = []
        for candidate in match[1].split(","):
            target, _, size = candidate.strip().partition(" ")
            if target.startswith("/"):
                target = relative_url(target, page)
            candidates.append(f"{target} {size}".strip())
        return f'srcset="{", ".join(candidates)}"'
    html = _SRCSET.sub(srcset, html)
    return _LINK.sub(lambda match: f'{match[1]}="{relative_url(match[2], page)}"', html)


def relative_url(target: str, page: str) -> str:
    path, mark, fragment = target.partition("#")
    relative = posixpath.relpath(path, page)
    if path.endswith("/"):
        relative = "./" if relative == "." else relative + "/"
    return relative + mark + fragment


def _digest(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def _same(target: Path, source: Source) -> bool:
    if not target.is_file():
        return False
    if isinstance(source, bytes):
        return target.stat().st_size == len(source) and target.read_bytes() == source
    return filecmp.cmp(target, source, shallow=False)


def _put(target: Path, source: Source) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    if isinstance(source, bytes):
        target.write_bytes(source)
    else:
        shutil.copyfile(source, target)


def _remove_empty_folders(folder: Path, out: Path) -> None:
    while folder != out and folder.is_relative_to(out):
        try:
            folder.rmdir()
        except OSError:  # not empty
            return
        folder = folder.parent

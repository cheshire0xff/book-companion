"""The viewer's own files (stylesheet, icon, fonts), shipped in the package's static/
folder.

They are read on each request, so an edited stylesheet shows up on reload. Only files
that are in static/ can be served, found by name one folder at a time, so there is no
path to traverse. The fonts are in static/fonts/<family>/, each with its license; they
are served by the viewer itself, so pages never ask another site for anything.
"""

from __future__ import annotations

from collections.abc import Iterator
from importlib.resources import files
from importlib.resources.abc import Traversable
from pathlib import PurePosixPath

PREFIX = "/static/"

# Explicit types: on Windows, mimetypes reads the registry, which can be wrong.
CONTENT_TYPES = {
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".woff2": "font/woff2",
    ".txt": "text/plain; charset=utf-8",
}


def url(name: str) -> str:
    return PREFIX + name


def load(path: str) -> tuple[bytes, str] | None:
    """The content and type of the asset at this URL path, if there is one."""
    if not path.startswith(PREFIX):
        return None
    name = PurePosixPath(path.removeprefix(PREFIX))
    content_type = CONTENT_TYPES.get(name.suffix)
    if content_type is None:
        return None
    entry: Traversable = _static()
    for part in name.parts:
        found = next((child for child in entry.iterdir() if child.name == part), None) \
            if entry.is_dir() else None
        if found is None:
            return None
        entry = found
    return (entry.read_bytes(), content_type) if entry.is_file() else None


def every() -> Iterator[tuple[str, bytes]]:
    """Every file that can be served, by its path in static/, such as fonts/inter/OFL.txt."""
    def walk(folder: Traversable, prefix: str) -> Iterator[tuple[str, bytes]]:
        for entry in sorted(folder.iterdir(), key=lambda entry: entry.name):
            if entry.is_dir():
                yield from walk(entry, f"{prefix}{entry.name}/")
            elif PurePosixPath(entry.name).suffix in CONTENT_TYPES:
                yield prefix + entry.name, entry.read_bytes()
    yield from walk(_static(), "")


def _static() -> Traversable:
    return files("image_catalog.view").joinpath("static")

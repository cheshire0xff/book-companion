"""The book-view application: the library's pages, on image_catalog's viewer.

The library is scanned afresh for every request, and only what the scan found can be
served (see scan.py), plus the viewer's own static files. An entity's favorite.txt is the
only file the viewer ever changes.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from book_companion.core.sidecar import LIBRARY
from book_companion.view import pages
from book_companion.view.scan import Library, scan
from image_catalog.view import app, rejected
from image_catalog.view.app import Route, bind, file_response
from image_catalog.view.model import Page
from image_catalog.view.scan import Image, link_path

PROGRAM = "book-view"
PALETTE_COOKIE = f"{PROGRAM}-palette"


class App(app.App):
    def __init__(self, root: Path, rejected: bool = False) -> None:
        super().__init__(root, LIBRARY, PROGRAM, rejected)

    def routes(self) -> dict[str, Route]:
        return routes(scan(self.root, self.rejected))

    def kept_images(self) -> Iterator[tuple[Path, str | None, Image]]:
        for series in scan(self.root).series:
            for entity in series.entities:
                for image in entity.images:
                    yield entity.path, entity.favorite, image

    def error_page(self, status: int, message: str) -> Page:
        return pages.error_page(status, message)


def routes(library: Library) -> dict[str, Route]:
    """Every library URL path the viewer answers, each with what renders it. Each picture
    has a page of its own beside its file, at <entry>/pics/<stem>/."""
    root = library.root
    table: dict[str, Route] = {"/": lambda: pages.index_page(library)}
    for series in library.series:
        table[link_path(root, series.path, directory=True)] = bind(
            pages.series_page, library, series)
        if series.note is not None:
            table[link_path(root, series.note)] = bind(
                pages.note_page, library, series, None, series.note)
        for volume in series.volumes:
            for note in volume.notes:
                table[link_path(root, note)] = bind(
                    pages.note_page, library, series, volume, note)
        for entity in series.entities:
            table[link_path(root, entity.path, directory=True)] = bind(
                pages.entity_page, library, series, entity)
            for image in entity.images:
                table[link_path(root, image.path)] = bind(file_response, image.path)
                table[link_path(root, image.path.with_suffix(""), directory=True)] = bind(
                    pages.picture_page, library, series, entity, image)
    if library.rejected is not None:
        table[rejected.URL] = bind(pages.rejected_page, library)
    for found in library.rejected or []:
        table[link_path(root, found.path, directory=True)] = bind(
            pages.rejected_series_page, library, found)
        for rejected_entity in found.entities:
            table[link_path(root, rejected_entity.path, directory=True)] = bind(
                pages.rejected_entity_page, library, found, rejected_entity)
            for image in rejected_entity.images:
                table[link_path(root, image.path)] = bind(file_response, image.path)
    return table

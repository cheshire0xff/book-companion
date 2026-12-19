"""The gallery view application: the gallery's pages, on image_catalog's viewer.

The gallery is scanned afresh for every request, and only what the scan found can be
served (see scan.py), plus the viewer's own static files. A subject's favorite.txt is the
only file the viewer ever changes.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from gallery import pages
from gallery.catalog import GALLERY
from gallery.scan import Gallery, scan
from image_catalog.view import app, rejected
from image_catalog.view.app import Route, bind, file_response
from image_catalog.view.model import Page
from image_catalog.view.parts import LIVE, View
from image_catalog.view.scan import Image, link_path

PROGRAM = "gallery view"


class App(app.App):
    def __init__(self, root: Path, rejected: bool = False) -> None:
        super().__init__(root, GALLERY, PROGRAM, rejected)

    def routes(self) -> dict[str, Route]:
        return routes(scan(self.root, self.rejected))

    def kept_images(self) -> Iterator[tuple[Path, str | None, Image]]:
        for _, subject in scan(self.root).subjects():
            for image in subject.images:
                yield subject.path, subject.favorite, image

    def error_page(self, status: int, message: str) -> Page:
        return pages.error_page(status, message)


def routes(gallery: Gallery, view: View = LIVE) -> dict[str, Route]:
    """Every gallery URL path the viewer answers, each with what renders it; a page's
    path ends with /. Each image has a page of its own beside its file, at
    <subject>/pics/<stem>/. A static export renders the pages through its own `view`."""
    root = gallery.root
    table: dict[str, Route] = {"/": bind(pages.home_page, gallery, view),
                               pages.ALL: bind(pages.all_page, gallery, view)}
    for collection in gallery.collections:
        table[link_path(root, collection.path, directory=True)] = bind(
            pages.collection_page, gallery, collection, view)
        for subject in collection.subjects:
            table[link_path(root, subject.path, directory=True)] = bind(
                pages.subject_page, gallery, collection, subject, view)
            for image in subject.images:
                table[link_path(root, image.path)] = bind(file_response, image.path)
                table[link_path(root, image.path.with_suffix(""), directory=True)] = bind(
                    pages.image_page, gallery, collection, subject, image, view)
    if gallery.rejected is not None:
        table[rejected.URL] = bind(pages.rejected_page, gallery)
    for found in gallery.rejected or []:
        table[link_path(root, found.path, directory=True)] = bind(
            pages.rejected_collection_page, gallery, found)
        for rejected_subject in found.subjects:
            table[link_path(root, rejected_subject.path, directory=True)] = bind(
                pages.rejected_subject_page, gallery, found, rejected_subject)
            for image in rejected_subject.images:
                table[link_path(root, image.path)] = bind(file_response, image.path)
    return table

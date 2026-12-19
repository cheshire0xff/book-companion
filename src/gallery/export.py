"""gallery export: the gallery as a static website, with the same pages as gallery view.

Only what a visitor should see is exported: the kept images of subjects that have any,
with their prompts, and the descriptions. Rejected images, images waiting in _incoming/,
prompts waiting for an image, originals and the viewer's forms never are. See
image_catalog.view.export for how the files are written.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from gallery.app import routes
from gallery.catalog import CONTENT, GALLERY
from gallery.scan import Gallery, scan
from image_catalog.errors import CatalogError
from image_catalog.view.export import Export, Summary
from image_catalog.view.layouts import DEFAULT, Layout
from image_catalog.view.model import Page
from image_catalog.view.themes import Palette


def published(gallery: Gallery) -> Gallery:
    """The part of a scanned gallery that the site shows: subjects with kept images, and
    the collections that have such subjects."""
    collections = []
    for collection in gallery.collections:
        subjects = [subject for subject in collection.subjects if subject.images]
        if subjects:
            collections.append(replace(collection, subjects=subjects))
    return Gallery(gallery.root, collections)


def export(root: Path, out: Path, palette: Palette, layout: Layout = DEFAULT) -> Summary:
    """Write the gallery in `root` as a static site into `out`, with `layout`'s home as
    the root page."""
    root = root.resolve()
    if not (root / CONTENT).is_dir():
        raise CatalogError(f"{root} has no {CONTENT}/ folder. Run gallery export in your "
                           "gallery folder, or pass the gallery's path with --gallery.")
    site = Export(root, out, GALLERY, palette, layout)
    for url, route in routes(published(scan(root)), site.view).items():
        # Only pages: their paths end with /, and images are added as the pages show them.
        if url.endswith("/") and isinstance(page := route(), Page):
            site.page(url, page)
    return site.write()

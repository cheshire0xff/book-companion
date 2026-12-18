"""The content of each gallery view page, as a `Page` for image_catalog's layout to frame.

The home page shows the newest images, then the collections; a collection's page, its
description and subjects; a subject's page, its images beside its description. Images,
prompts and favorites are rendered as in every catalogue (image_catalog.view.parts), which
escapes every value from the gallery and renders Markdown without raw HTML.
"""

from __future__ import annotations

from collections.abc import Sequence
from html import escape
from pathlib import Path

from gallery.scan import (
    Collection,
    Gallery,
    RejectedCollection,
    RejectedSubject,
    Subject,
)
from image_catalog.view import parts
from image_catalog.view.layout import Crumb, Page
from image_catalog.view.parts import LIVE, View, count, render_markdown, without_title
from image_catalog.view.scan import Image, read_text

NEWEST = 12  # how many of the newest images the home page shows
HOME = Crumb("Gallery", "/")
REJECTED_IMAGES = Crumb("Rejected images", "/#rejected")


def home_page(gallery: Gallery, view: View = LIVE) -> Page:
    crumbs = (Crumb("Gallery"),)
    if not gallery.collections:
        hint = (" Ask the gallery skill for an image, then reload this page."
                if view.live else "")
        body = f'<h1>Gallery</h1><p class="muted">Nothing here yet.{hint}</p>'
        return Page("Gallery", crumbs, body + _rejected_section(gallery))
    out = ["<h1>Gallery</h1>"]
    if newest := gallery.newest(NEWEST):
        cards = [_card(gallery, subject.path, [image], subject.name, collection.name, view)
                 for collection, subject, image in newest]
        out.append(f'<h2>Newest</h2><div class="grid">{"".join(cards)}</div>')
    cards = [_collection_card(gallery, collection, _counts(collection), view)
             for collection in gallery.collections]
    out.append(f'<h2>Collections</h2><div class="grid" style="--min: 320px">'
               f'{"".join(cards)}</div>')
    return Page("Gallery", crumbs, "".join(out) + _rejected_section(gallery))


def collection_page(gallery: Gallery, collection: Collection, view: View = LIVE) -> Page:
    out = [f"<h1>{escape(collection.name)}</h1>",
           f'<p class="byline">{escape(" · ".join(_counts(collection)))}</p>']
    if collection.description is not None:
        text = without_title(read_text(collection.description))
        out.append(f'<div class="prose">{render_markdown(text)}</div>')
    out.append(_subjects(gallery, collection.subjects, view))
    return Page(f"{collection.name} · Gallery", (HOME, Crumb(collection.name)), "".join(out))


def subject_page(gallery: Gallery, collection: Collection, subject: Subject,
                 view: View = LIVE) -> Page:
    out = [f"<h1>{escape(subject.name)}</h1>",
           f'<p class="byline">{escape(collection.name)}</p>',
           _rejected_link(gallery, subject),
           "" if subject.images else '<p class="muted">No images yet.</p>',
           parts.images_and_description(gallery.root, subject.name, subject.images,
                                        subject.favorite, subject.description,
                                        subject.pending, missing=None, view=view)]
    crumbs = (HOME, Crumb(collection.name, _url(gallery, collection.path)),
              Crumb(subject.name))
    return Page(f"{subject.name} · {collection.name}", crumbs, "".join(out))


def rejected_collection_page(gallery: Gallery, rejected: RejectedCollection) -> Page:
    """Like collection_page, but with only the subjects that have rejected images."""
    out = [f"<h1>{escape(rejected.name)}</h1>",
           '<p class="byline">Rejected images</p>',
           _gallery_link(gallery, rejected.collection),
           _subjects(gallery, rejected.subjects)]
    crumbs = (HOME, REJECTED_IMAGES, Crumb(rejected.name))
    return Page(f"Rejected images · {rejected.name}", crumbs, "".join(out))


def rejected_subject_page(gallery: Gallery, rejected: RejectedCollection,
                          subject: RejectedSubject) -> Page:
    figures = "".join(parts.rejected_figure(gallery.root, image, subject.name)
                      for image in subject.images)
    body = (f"<h1>{escape(subject.name)}</h1>"
            f'<p class="byline">Rejected images · {escape(rejected.name)}</p>'
            f"{_gallery_link(gallery, subject.subject)}"
            f'<div class="grid rejected" style="--min: 300px">{figures}</div>')
    crumbs = (HOME, REJECTED_IMAGES, Crumb(rejected.name, _url(gallery, rejected.path)),
              Crumb(subject.name))
    return Page(f"{subject.name} · Rejected images · {rejected.name}", crumbs, body)


def error_page(status: int, message: str) -> Page:
    return Page(str(status), (HOME,), f"<h1>{status}</h1><p>{escape(message)}</p>")


# Pieces


def _counts(collection: Collection | RejectedCollection) -> list[str]:
    if isinstance(collection, RejectedCollection):
        return [count(len(collection.subjects), "subject"),
                count(collection.image_count, "rejected image")]
    return [count(len(collection.subjects), "subject"), count(collection.image_count, "image")]


def _collection_card(gallery: Gallery, collection: Collection | RejectedCollection,
                     counts: list[str], view: View = LIVE) -> str:
    strip = "".join(parts.thumb(gallery.root, subject.images, subject.name, css="",
                                view=view)
                    for subject in collection.subjects if subject.images)
    return (f'<a class="card series-card" href="{_href(gallery, collection.path)}">'
            f"<h2>{escape(collection.name)}</h2>"
            f'<div class="muted">{escape(" · ".join(counts))}</div>'
            + (f'<div class="strip">{strip}</div>' if strip else "") + "</a>")


def _card(gallery: Gallery, folder: Path, images: list[Image], name: str,
          detail: str, view: View = LIVE) -> str:
    """A card that links to a folder's page, with the first image as its thumbnail."""
    return (f'<a class="card" href="{_href(gallery, folder)}">'
            f"{parts.thumb(gallery.root, images, name, view=view)}"
            f'<div class="body"><div class="name">{escape(name)}</div>'
            f'<div class="muted">{escape(detail)}</div></div></a>')


def _subjects(gallery: Gallery, subjects: Sequence[Subject | RejectedSubject],
              view: View = LIVE) -> str:
    if not subjects:
        return '<p class="muted">No subjects yet.</p>'
    cards = []
    for subject in subjects:
        if isinstance(subject, RejectedSubject):
            detail = count(len(subject.images), "rejected image")
        else:
            detail = count(len(subject.images), "image") if subject.images else "no images"
        cards.append(_card(gallery, subject.path, subject.images, subject.name, detail,
                           view))
    return (f'<h2>Subjects <span class="muted">({len(subjects)})</span></h2>'
            f'<div class="grid">{"".join(cards)}</div>')


def _rejected_section(gallery: Gallery) -> str:
    """The home page's section of rejected images, if the viewer shows them."""
    if gallery.rejected is None:
        return ""
    total = sum(rejected.image_count for rejected in gallery.rejected)
    heading = f'<h2 id="rejected">Rejected images <span class="muted">({total})</span></h2>'
    if not gallery.rejected:
        return heading + '<p class="muted">No rejected images.</p>'
    cards = [_collection_card(gallery, rejected, _counts(rejected))
             for rejected in gallery.rejected]
    return f'{heading}<div class="grid" style="--min: 320px">{"".join(cards)}</div>'


def _rejected_link(gallery: Gallery, subject: Subject) -> str:
    """A subject's link to its rejected images, if it has any and the viewer shows them."""
    for collection in gallery.rejected or []:
        for rejected in collection.subjects:
            if rejected.subject is subject:
                href = _href(gallery, rejected.path)
                return f'<p><a class="pill" href="{href}">' \
                       f'{count(len(rejected.images), "rejected image")}</a></p>'
    return ""


def _gallery_link(gallery: Gallery, kept: Collection | Subject | None) -> str:
    """The link from a page of rejected images back to the normal page, if there is one."""
    if kept is None:
        return ""
    return f'<p><a class="pill" href="{_href(gallery, kept.path)}">View in gallery</a></p>'


def _url(gallery: Gallery, folder: Path) -> str:
    """The percent-encoded URL of a gallery folder's page."""
    return parts.url(gallery.root, folder, directory=True)


def _href(gallery: Gallery, folder: Path) -> str:
    return parts.href(gallery.root, folder, directory=True)

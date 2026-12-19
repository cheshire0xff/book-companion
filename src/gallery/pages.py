"""The content of each gallery view page, in image_catalog's page model, for its layouts to
render.

The home page holds the newest image, the newest images and the collections with their
subjects; /all/, every image; a collection's page, its description and subjects; a
subject's page, its first image (the favorite, or else the newest), as that image's own
page does. Previous and next walk every image of the gallery, newest first, in Wall, and
its subjects collection by collection in the other layouts. Images, prompts and favorites
are rendered as in every catalogue (image_catalog.view.parts), which escapes every value
from the gallery and renders Markdown without raw HTML.
"""

from __future__ import annotations

from collections.abc import Sequence
from html import escape
from pathlib import Path
from typing import Any

from gallery.catalog import GALLERY
from gallery.scan import (
    Collection,
    Gallery,
    RejectedCollection,
    RejectedSubject,
    Subject,
)
from image_catalog.view import parts
from image_catalog.view.model import (
    Check,
    Count,
    Crumb,
    Featured,
    Flag,
    Group,
    Index,
    Item,
    Link,
    Listing,
    Page,
    Picture,
    Prose,
    Site,
    Stream,
    Viewer,
    Walk,
)
from image_catalog.view.parts import LIVE, View, count, render_markdown
from image_catalog.view.scan import Image, prepared

NEWEST = 60  # how many of the newest images the home page shows
NEIGHBOURS = 7  # how many images the viewer's strip shows, the current one included
HOME = Crumb("Gallery", "/")
ALL = "/all/"
REJECTED_IMAGES = Crumb("Rejected images", "/#rejected")

type Found = tuple[Collection, Subject, Image]


def site(gallery: Gallery, view: View = LIVE) -> Site:
    """The header's collections and the footer's counts; in the live viewer, what needs a
    look."""
    images = sum(collection.image_count for collection in gallery.collections)
    subjects = sum(len(collection.subjects) for collection in gallery.collections)
    summary = " · ".join((count(images, "image"), count(subjects, "subject"),
                          count(len(gallery.collections), "collection")))
    groups = tuple(Count(collection.name, _url(gallery, collection.path),
                         collection.image_count,
                         tuple(Count(subject.name, _url(gallery, subject.path),
                                     len(subject.images))
                               for subject in collection.subjects))
                   for collection in gallery.collections)
    return Site("Gallery", "gallery", "Collections", groups, images, summary, "collection",
                "subject", home="All images", checks=_checks(gallery) if view.live else (),
                rejected=gallery.rejected is not None)


def _checks(gallery: Gallery) -> tuple[Check, ...]:
    """The subjects with several images and no favorite, without images, with prompts
    waiting, and (when the viewer shows them) with rejected images."""
    found = [(subject, _url(gallery, subject.path)) for _, subject in gallery.subjects()]
    unchosen = tuple(Flag(subject.name, url, f"{count(len(subject.images), 'version')}, "
                                             "no favorite")
                     for subject, url in found
                     if len(subject.images) > 1
                     and not parts.chosen(subject.images, subject.favorite))
    empty = tuple(Flag(subject.name, url, "no images") for subject, url in found
                  if not subject.images)
    waiting = tuple(Flag(subject.name, url, f"{count(len(subject.pending), 'prompt')} waiting")
                    for subject, url in found if subject.pending)
    checks = [Check("No favorite", unchosen, len(unchosen)),
              Check("No images", empty, len(empty)),
              Check("Waiting for an image", waiting, len(waiting))]
    if gallery.rejected is not None:
        rejected = [subject for collection in gallery.rejected for subject in collection.subjects]
        checks.append(Check("Rejected images", tuple(
            Flag(subject.name, _url(gallery, (subject.subject or subject).path),
                 f"{len(subject.images)} rejected") for subject in rejected),
            sum(len(subject.images) for subject in rejected), adds=True))
    return tuple(checks)


def home_page(gallery: Gallery, view: View = LIVE) -> Page:
    every = gallery.newest()
    stream = Stream(tuple(_image_item(gallery, found, view) for found in every[:NEWEST]),
                    len(every),
                    Link(f"See all {count(len(every), 'image')}", ALL)
                    if len(every) > NEWEST else None)
    featured = None
    if every:
        collection, subject, image = every[0]
        day = prepared(image)
        info = (("Collection", collection.name),
                *((("Prepared", parts.day_label(day)),) if day is not None else ()),
                ("Versions", str(len(subject.images))))
        featured = Featured("Newest work", subject.name, parts.page_url(gallery.root, image),
                            _picture(gallery, subject, image, view),
                            parts.sidecar_title(image, GALLERY), info, "View the work")
    hint = " Ask the gallery skill for an image, then reload this page." if view.live else ""
    groups = tuple(_room(gallery, collection, view) for collection in gallery.collections)
    index = Index("All images" if len(every) <= NEWEST else "Newest images", groups,
                  featured=featured, stream=stream,
                  blocks=(_rejected_section(gallery),) if gallery.rejected is not None else (),
                  empty=f"Nothing here yet.{hint}")
    return Page("Gallery", (Crumb("Gallery"),), index, site(gallery, view), current="/")


def all_page(gallery: Gallery, view: View = LIVE) -> Page:
    every = gallery.newest()
    items = tuple(_image_item(gallery, found, view) for found in every)
    listing = Listing("All images", (), byline=count(len(every), "image"),
                      stream=Stream(items, len(items)), empty="Nothing here yet.")
    return Page("All images · Gallery", (HOME, Crumb("All images")), listing,
                site(gallery, view), current="/")


def collection_page(gallery: Gallery, collection: Collection, view: View = LIVE) -> Page:
    description = parts.description(collection.description)
    shown = parts.backdrop((subject, image) for subject in collection.subjects
                           for image in subject.images)
    listing = Listing(collection.name, (_collection_group(gallery, collection, view),),
                      byline=" · ".join(_counts(collection)), eyebrow="Collection",
                      description=render_markdown(description) if description.strip() else "",
                      backdrop=_picture(gallery, *shown, view) if shown else None,
                      backdrop_of=_subject_link(gallery, (collection, shown[0]))
                      if shown else None)
    return Page(f"{collection.name} · Gallery", (HOME, Crumb(collection.name)), listing,
                site(gallery, view), current=_url(gallery, collection.path))


def subject_page(gallery: Gallery, collection: Collection, subject: Subject,
                 view: View = LIVE) -> Page:
    """The subject's first image, the favorite or else the newest, as its page shows it."""
    image = subject.images[0] if subject.images else None
    return _viewer_page(gallery, collection, subject, image, view)


def image_page(gallery: Gallery, collection: Collection, subject: Subject, image: Image,
               view: View = LIVE) -> Page:
    return _viewer_page(gallery, collection, subject, image, view)


def rejected_collection_page(gallery: Gallery, rejected: RejectedCollection) -> Page:
    """Like collection_page, but with only the subjects that have rejected images."""
    out = [f"<h1>{escape(rejected.name)}</h1>",
           '<p class="byline">Rejected images</p>',
           _gallery_link(gallery, rejected.collection),
           _subjects(gallery, rejected.subjects)]
    crumbs = (HOME, REJECTED_IMAGES, Crumb(rejected.name))
    return Page(f"Rejected images · {rejected.name}", crumbs, Prose("".join(out)),
                site(gallery))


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
    return Page(f"{subject.name} · Rejected images · {rejected.name}", crumbs, Prose(body),
                site(gallery))


def error_page(status: int, message: str) -> Page:
    empty = Site("Gallery", "gallery", "Collections", (), 0, "", "collection", "subject")
    return Page(str(status), (HOME,), Prose(f"<h1>{status}</h1><p>{escape(message)}</p>"),
                empty)


# The viewer


def _viewer_page(gallery: Gallery, collection: Collection, subject: Subject,
                 image: Image | None, view: View) -> Page:
    root = gallery.root
    collection_url = _url(gallery, collection.path)
    description = parts.description(subject.description)
    shown: dict[str, Any] = {
        "profile": parts.text(description, "Show the whole description")
        if description.strip() else None,
        "live": _rejected_link(gallery, subject) + parts.waiting_prompts(subject.pending)
        if view.live else "",
    }
    subjects = [(group, each) for group in gallery.collections for each in group.subjects]
    here = next(i for i, (_, each) in enumerate(subjects) if each is subject)
    before, after = parts.around(subjects, here)
    shown["walk"] = Walk(Link(collection.name, collection_url), _subject_link(gallery, before),
                         _subject_link(gallery, after))
    title = f"{subject.name} · {collection.name}"
    picture = None
    if image is not None:
        every = gallery.newest()
        place = next(i for i, found in enumerate(every) if found[2] is image)
        about = parts.about(image, GALLERY)
        picture = _picture(gallery, subject, image, view, about.title)
        shown |= {
            "subtitle": about.title,
            "position": f"{place + 1} of {len(every)}",
            "version": parts.position(subject.images, image),
            "previous": _link(gallery, every[place - 1]) if place > 0 else None,
            "next": _link(gallery, every[place + 1]) if place + 1 < len(every) else None,
            "neighbours": tuple(_image_item(gallery, found, view, current=found[2] is image)
                                for found in _nearest(every, place)),
            "neighbours_label": "Nearby images",
            "versions": parts.versions(root, GALLERY, subject.images, subject.name,
                                       subject.favorite, image,
                                       lambda version: parts.page_url(root, version), view),
            "info": about.info, "prompt": about.prompt, "sections": about.sections,
            "sidecar": about.sidecar,
            "actions": parts.favorite_button(root, subject.favorite, image)
            if view.live else "",
        }
        title = f"{_name(subject, image)} · {collection.name}"
    viewer = Viewer(subject.name, Link(collection.name, collection_url),
                    Link("All images", "/"), picture, empty="No images yet.", **shown)
    crumbs = (HOME, Crumb(collection.name, collection_url), Crumb(subject.name))
    return Page(title, crumbs, viewer, site(gallery, view), current=collection_url,
                subject=_url(gallery, subject.path))


def _nearest(every: Sequence[Found], place: int) -> Sequence[Found]:
    start = max(0, min(place - NEIGHBOURS // 2, len(every) - NEIGHBOURS))
    return every[start:start + NEIGHBOURS]


def _subject_link(gallery: Gallery, found: tuple[Collection, Subject] | None) -> Link | None:
    if found is None:
        return None
    return Link(found[1].name, _url(gallery, found[1].path))


def _link(gallery: Gallery, found: Found) -> Link:
    _, subject, image = found
    return Link(_name(subject, image), parts.page_url(gallery.root, image))


def _name(subject: Subject, image: Image) -> str:
    """The subject's name, and the version if it has several."""
    if len(subject.images) > 1:
        return f"{subject.name}, {parts.version_labels(subject.images)[image.path].lower()}"
    return subject.name


# Pieces


def _picture(gallery: Gallery, subject: Subject, image: Image, view: View,
             title: str = "") -> Picture:
    alt = _name(subject, image) + (f": {title}" if title else "")
    return parts.picture(gallery.root, image, alt, view, image.path.name == subject.favorite)


def _image_item(gallery: Gallery, found: Found, view: View, current: bool = False) -> Item:
    collection, subject, image = found
    return Item(subject.name, parts.page_url(gallery.root, image),
                _picture(gallery, subject, image, view), detail=collection.name,
                versions=len(subject.images), made=prepared(image), current=current,
                chosen=parts.chosen(subject.images, subject.favorite),
                rejected=_rejected_count(gallery, subject))


def _collection_group(gallery: Gallery, collection: Collection, view: View) -> Group:
    items = tuple(
        _subject_item(gallery, subject, view,
                      count(len(subject.images), "image") if subject.images else "no images")
        for subject in collection.subjects)
    return Group("Subjects", items, url=_url(gallery, collection.path),
                 byline=collection.name, facts=tuple(_counts(collection)),
                 empty="No subjects yet.")


def _room(gallery: Gallery, collection: Collection, view: View) -> Group:
    """A collection on the home page: its subjects, each with its first image's title."""
    items = tuple(
        _subject_item(gallery, subject, view,
                      parts.sidecar_title(subject.images[0], GALLERY) if subject.images
                      else "No images yet.")
        for subject in collection.subjects)
    return Group(collection.name, items, url=_url(gallery, collection.path),
                 anchor=collection.path.name, facts=tuple(_counts(collection)),
                 total=len(items), empty="No subjects yet.")


def _subject_item(gallery: Gallery, subject: Subject, view: View, detail: str) -> Item:
    """A subject's tile, with its first image: the favorite, or else the newest."""
    first = subject.images[0] if subject.images else None
    return Item(subject.name, _url(gallery, subject.path),
                _picture(gallery, subject, first, view) if first is not None else None,
                detail=detail, versions=len(subject.images),
                made=prepared(first) if first is not None else None,
                chosen=parts.chosen(subject.images, subject.favorite),
                rejected=_rejected_count(gallery, subject))


def _rejected_count(gallery: Gallery, subject: Subject) -> int:
    """How many rejected images the subject has, if the viewer shows them."""
    return sum(len(rejected.images) for collection in gallery.rejected or []
               for rejected in collection.subjects if rejected.subject is subject)


def _counts(collection: Collection | RejectedCollection) -> list[str]:
    if isinstance(collection, RejectedCollection):
        return [count(len(collection.subjects), "subject"),
                count(collection.image_count, "rejected image")]
    return [count(len(collection.subjects), "subject"), count(collection.image_count, "image")]


def _collection_card(gallery: Gallery, collection: RejectedCollection) -> str:
    strip = "".join(parts.thumb(gallery.root, subject.images, subject.name, css="")
                    for subject in collection.subjects if subject.images)
    return (f'<a class="card series-card" href="{_href(gallery, collection.path)}">'
            f"<h2>{escape(collection.name)}</h2>"
            f'<div class="muted">{escape(" · ".join(_counts(collection)))}</div>'
            + (f'<div class="strip">{strip}</div>' if strip else "") + "</a>")


def _card(gallery: Gallery, folder: Path, images: list[Image], name: str,
          detail: str) -> str:
    """A card that links to a folder's page, with the first image as its thumbnail."""
    return (f'<a class="card" href="{_href(gallery, folder)}">'
            f"{parts.thumb(gallery.root, images, name)}"
            f'<div class="body"><div class="name">{escape(name)}</div>'
            f'<div class="muted">{escape(detail)}</div></div></a>')


def _subjects(gallery: Gallery, subjects: Sequence[RejectedSubject]) -> str:
    if not subjects:
        return '<p class="muted">No subjects yet.</p>'
    cards = [_card(gallery, subject.path, subject.images, subject.name,
                   count(len(subject.images), "rejected image"))
             for subject in subjects]
    return (f'<h2>Subjects <span class="muted">({len(subjects)})</span></h2>'
            f'<div class="grid">{"".join(cards)}</div>')


def _rejected_section(gallery: Gallery) -> str:
    """The home page's section of rejected images, if the viewer shows them."""
    if gallery.rejected is None:
        return ""
    total = sum(rejected.image_count for rejected in gallery.rejected)
    heading = f'<h2 id="rejected">Rejected images <span class="muted">({total})</span></h2>'
    if not gallery.rejected:
        return f'<section class="rejected-images">{heading}' \
               '<p class="muted">No rejected images.</p></section>'
    cards = [_collection_card(gallery, rejected) for rejected in gallery.rejected]
    return (f'<section class="rejected-images">{heading}<div class="grid" '
            f'style="--min: 320px">{"".join(cards)}</div></section>')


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

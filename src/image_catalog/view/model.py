"""The page model: what a catalogue's pages hold, for the layouts to render.

A catalogue (the gallery, the book library) fills these types from its scan, and each
layout (layouts/) renders them in its own way, so neither knows the other. Text fields
are plain text, which the layouts escape; the fields documented as HTML were rendered by
image_catalog.view.parts, which escapes every value it takes from the catalogue. URLs are
percent-encoded paths from the site's root.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

DEFAULT_RATIO = 4 / 5  # a picture's width over its height, when it can't be read


@dataclass(frozen=True)
class Link:
    label: str
    url: str


@dataclass(frozen=True)
class Crumb:
    label: str
    url: str | None = None  # None for the current page


@dataclass(frozen=True)
class Picture:
    """An image as a page shows it."""

    full: str  # the URL of the file shown at full size
    thumb: str  # the URL of the file shown small; the same as full in the live viewer
    alt: str
    width: int | None = None  # pixels, if the image's header could be read
    height: int | None = None
    thumb_width: int | None = None  # the thumbnail's width, when it is a file of its own
    favorite: bool = False
    filename: str = ""  # its file's name in the catalogue
    file_size: int | None = None  # that file's size in bytes, if it could be read

    @property
    def ratio(self) -> float:
        if self.width and self.height:
            return self.width / self.height
        return DEFAULT_RATIO


@dataclass(frozen=True)
class Item:
    """A tile or card: an image, a subject or an entry, linking to its page."""

    name: str
    url: str
    picture: Picture | None
    detail: str = ""  # a second line, such as the collection or "4 pictures"
    versions: int = 1  # how many images its subject or entry has
    made: date | None = None  # the day its prompt was prepared, for streams by date
    current: bool = False  # the one the page shows, in a strip of neighbours or versions
    chosen: bool = False  # whether its subject or entry has a favorite chosen
    rejected: int = 0  # how many rejected images its subject or entry has, if pages show them


@dataclass(frozen=True)
class Version(Item):
    """One of a subject's or an entry's images, with what its sidecar says, for a page
    that lists every version in full (Contact sheet)."""

    info: tuple[tuple[str, str], ...] = ()  # the sidecar's header fields, as name and value
    prompt: Text | None = None
    sidecar: str = ""  # HTML: the whole sidecar
    action: str = ""  # HTML only the live viewer has: its favorite button


@dataclass(frozen=True)
class Group:
    """A collection, a series or a category, with some or all of its items."""

    name: str
    items: tuple[Item, ...]
    url: str | None = None  # its own page, if it has one
    anchor: str | None = None  # the id of its section on the page
    byline: str = ""
    facts: tuple[str, ...] = ()  # such as counts and reading progress
    columns: tuple[tuple[str, str], ...] = ()  # its facts as name and value, for a table
    total: int | None = None  # how many items it has in all, if more than are shown
    more: Link | None = None  # where the rest are
    empty: str = ""  # what it says when it has no items


@dataclass(frozen=True)
class Featured:
    """The hero of a home page: the newest image, or the series read last."""

    eyebrow: str
    title: str
    url: str
    picture: Picture | None
    text: str = ""  # a line under the title, such as the image's sidecar title
    info: tuple[tuple[str, str], ...] = ()  # facts as name and value, such as "Prepared"
    action: str = "Open"  # what its link says, such as "View the work"
    caption: str = ""  # under the picture, when it isn't the title's own


@dataclass(frozen=True)
class Stream:
    """Images one after another, newest first, as Wall shows a whole gallery."""

    items: tuple[Item, ...]
    total: int  # how many there are in all
    more: Link | None = None  # where all of them are, when items are only the newest


@dataclass(frozen=True)
class Index:
    """A home page."""

    title: str
    groups: tuple[Group, ...]
    lead: str = ""
    featured: Featured | None = None
    stream: Stream | None = None
    blocks: tuple[str, ...] = ()  # HTML placed after the groups, such as rejected images
    empty: str = ""  # what it says when the catalogue is empty


@dataclass(frozen=True)
class Listing:
    """A collection, a series, or every image."""

    title: str
    groups: tuple[Group, ...]
    byline: str = ""
    eyebrow: str = ""  # what it is, such as "Collection" or "Series · 2 books"
    description: str = ""  # HTML
    blocks: tuple[str, ...] = ()  # HTML placed before the groups, such as reading progress
    stream: Stream | None = None
    empty: str = ""
    backdrop: Picture | None = None  # its newest wide picture, for a layout to show behind it
    backdrop_of: Link | None = None  # the subject or entry that picture is of


@dataclass(frozen=True)
class Text:
    """A text shown in part, with the rest behind a disclosure."""

    lead: str  # HTML
    rest: str = ""  # HTML; empty if the lead is all of it
    more: str = "Show more"  # the disclosure's label


@dataclass(frozen=True)
class Walk:
    """Previous and next through the catalogue's subjects or entries, in its order and
    across its collections or categories, as every layout but Wall walks them; the last
    leads back to the first."""

    up: Link  # the collection or series the page is in
    previous: Link | None = None  # none when it is the only one
    next: Link | None = None


@dataclass(frozen=True)
class Viewer:
    """A subject's or an entry's page, or one of its images' pages."""

    title: str
    eyebrow: Link  # the collection or category it is in
    back: Link  # where closing the viewer leads
    picture: Picture | None
    subtitle: str = ""  # the shown image's sidecar title
    empty: str = ""  # what the picture's place says when there is none
    position: str = ""  # such as "5 of 6"
    version: str = ""  # where the image is among its subject's, such as "Version 2 of 3"
    previous: Link | None = None  # Wall's: the neighbouring images
    next: Link | None = None
    walk: Walk | None = None  # the other layouts': the neighbouring subjects or entries
    neighbours: tuple[Item, ...] = ()
    neighbours_label: str = ""  # such as "Nearby images"
    versions: tuple[Version, ...] = ()
    info: tuple[tuple[str, str], ...] = ()  # the sidecar's header fields, as name and value
    profile: Text | None = None  # the subject's or entry's description
    profile_title: str = "Description"
    prompt: Text | None = None
    sections: tuple[tuple[str, str], ...] = ()  # the sidecar's other sections: name, HTML
    sidecar: str = ""  # HTML: the whole sidecar
    actions: str = ""  # HTML only the live viewer has, by the versions: the favorite button
    live: str = ""  # HTML only the live viewer has, at the end: rejected images, waiting prompts


@dataclass(frozen=True)
class Prose:
    """A page of text: a note, the rejected images, an error."""

    body: str  # HTML


type Content = Index | Listing | Viewer | Prose


@dataclass(frozen=True)
class Count:
    """A group of the catalogue in its menu, with its number of images, and what it holds:
    a collection's subjects, or a series' categories and their entries."""

    label: str
    url: str
    count: int
    children: tuple[Count, ...] = ()


@dataclass(frozen=True)
class Flag:
    """A subject or an entry that needs a look, and why, such as "3 versions, no favorite"."""

    name: str
    url: str
    said: str


@dataclass(frozen=True)
class Check:
    """What needs a look, such as subjects without a favorite: only the live viewer has
    these, for Contact sheet's Check list."""

    label: str  # such as "No favorite"
    items: tuple[Flag, ...]
    count: int  # what its badge says: how many subjects, or how many rejected images
    adds: bool = False  # True if it only adds to what else a subject needs, as rejected do


@dataclass(frozen=True)
class Site:
    """What the header and footer of every page of a catalogue show."""

    brand: str  # such as "Gallery"
    icon: str  # an icons.BRANDS key
    menu: str  # what its groups are called, such as "Collections"
    groups: tuple[Count, ...]  # each with its number of images
    total: int  # images in all
    summary: str  # the footer's counts
    group: str  # what one group is called, such as "collection"
    subject: str  # what one subject is called, such as "subject" or "entry"
    home: str = "All"  # what its home lists, such as "All images"
    image: str = "image"  # what one image is called, such as "picture"
    checks: tuple[Check, ...] = ()  # the live viewer's
    rejected: bool = False  # whether its pages count rejected images (the live viewer's choice)
    rejected_page: Link | None = None  # with them, the page of every rejected image


@dataclass(frozen=True)
class Page:
    title: str
    crumbs: tuple[Crumb, ...]
    content: Content
    site: Site
    current: str | None = None  # the URL of the group the page is in, if any
    subject: str | None = None  # the URL of the subject's or entry's page it is of, if any
    summary: str | None = None  # the footer's counts, if not the site's

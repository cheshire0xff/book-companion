"""The content of each book-view page, in image_catalog's page model, for its layouts to
render.

The library page holds the series read last and the series, each with its first
pictures; a series page, its reading progress, books and notes, and its entries by
category; an entry's page, its first picture (the favorite, or else the newest) beside its
profile, as that picture's own page does. Previous and next walk the series' pictures in
its page's order in Wall, and its entries in the other layouts.

Every value from the library is HTML-escaped here, and Markdown is rendered with raw HTML
disabled, so a note can never inject markup or scripts. Images, prompts and favorites are
rendered as in every catalogue (image_catalog.view.parts).
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from html import escape
from pathlib import Path
from typing import Any
from urllib.parse import quote

from book_companion.core.layout import PROGRESS_FILE
from book_companion.core.progress import Status
from book_companion.core.sidecar import LIBRARY
from book_companion.view.scan import (
    Entity,
    Library,
    RejectedEntity,
    RejectedSeries,
    Series,
    Volume,
    is_spoiler,
)
from image_catalog.catalog import Field
from image_catalog.view import parts
from image_catalog.view.icons import icon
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
    Viewer,
    Walk,
)
from image_catalog.view.parts import count, render_markdown
from image_catalog.view.scan import Image, prepared, slug_title
from image_catalog.view.scan import read_text as _read

NOTE_LABELS = {
    "metadata.md": "Metadata",
    "review.md": "Review",
    "reference.md": "Reference",
    "chapters.md": "Chapter notes",
    "chapters-condensed.md": "Condensed notes",
    "series.md": "Series notes",
}

HOME = Crumb("Library", "/")
REJECTED_IMAGES = Crumb("Rejected images", "/#rejected")
NEIGHBOURS = 7  # how many entries the viewer's strip shows, the current one included
NOT_INFO = frozenset({Field.COST, "Entity"})  # the page's title already names the entity
EMPTY = Site("Library", "library", "Series", (), 0, "", "series", "entry", image="picture")

type Stop = tuple[Entity, Image | None]  # a place previous and next can go to


def describe_progress(series: Series) -> str:
    progress = series.progress
    if progress is None:
        return "Reading progress unavailable"
    said = _reading(series)
    if progress.updated is not None:
        said.append(f"updated {progress.updated.isoformat()}")
    return " · ".join(said)


def _reading(series: Series) -> list[str]:
    """Where the reader is, such as ["Volume 2", "read through chapter 42"]."""
    progress = series.progress
    if progress is None:
        return ["Reading progress unavailable"]
    said = []
    if not series.standalone and progress.volume is not None:
        said.append(f"Volume {progress.volume}")
    if progress.status is Status.READING and progress.chapter is not None:
        part = f"part {progress.part}, " if progress.part is not None else ""
        said.append(f"read through {part}chapter {progress.chapter}")
    elif progress.status is Status.READING and progress.section is not None:
        said.append(f"read through section {progress.section}")
    else:
        said.append(progress.status.value)
    return said


def site(library: Library) -> Site:
    """The header's series and the footer's counts, and what needs a look."""
    pictures = sum(_pictures(series) for series in library.series)
    entries = sum(len(series.entities) for series in library.series)
    summary = " · ".join((count(pictures, "picture"), count(entries, "entry", "entries"),
                          count(len(library.series), "series", "series")))
    groups = tuple(_tree(library, series) for series in library.series)
    return Site("Library", "library", "Series", groups, pictures, summary, "series", "entry",
                home="All series", image="picture", checks=_checks(library),
                rejected=library.rejected is not None)


def _tree(library: Library, series: Series) -> Count:
    """A series with its categories, and their entries, each with its number of pictures."""
    url = _url(library, series.path, directory=True)
    return Count(series.title, url, _pictures(series), tuple(
        Count(slug_title(name), f"{url}#{quote(name)}",
              sum(len(entity.images) for entity in entities),
              tuple(Count(entity.name, _url(library, entity.path, directory=True),
                          len(entity.images)) for entity in entities))
        for name, entities in series.categories.items()))


def _checks(library: Library) -> tuple[Check, ...]:
    """The entries with several pictures and no favorite, without pictures, with prompts
    waiting, and (when the viewer shows them) with rejected images."""
    found = [(entity, _url(library, entity.path, directory=True))
             for series in library.series for entity in series.entities]
    unchosen = tuple(Flag(entity.name, url, f"{count(len(entity.images), 'picture')}, "
                                            "no favorite")
                     for entity, url in found
                     if len(entity.images) > 1
                     and not parts.chosen(entity.images, entity.favorite))
    empty = tuple(Flag(entity.name, url, "no pictures") for entity, url in found
                  if not entity.images)
    waiting = tuple(Flag(entity.name, url, f"{count(len(entity.pending), 'prompt')} waiting")
                    for entity, url in found if entity.pending)
    checks = [Check("No favorite", unchosen, len(unchosen)),
              Check("No pictures", empty, len(empty)),
              Check("Waiting for a picture", waiting, len(waiting))]
    if library.rejected is not None:
        rejected = [entity for series in library.rejected for entity in series.entities]
        checks.append(Check("Rejected images", tuple(
            Flag(entity.name, _url(library, (entity.entity or entity).path, directory=True),
                 f"{len(entity.images)} rejected") for entity in rejected),
            sum(len(entity.images) for entity in rejected), adds=True))
    return tuple(checks)


# Pages


def index_page(library: Library) -> Page:
    groups = tuple(_series_group(library, series) for series in library.series)
    read = [(series.progress.updated, series) for series in library.series
            if series.progress is not None and series.progress.updated is not None]
    featured = None
    if read:  # the series whose reading progress was updated last
        _, last = max(read, key=lambda found: found[0])
        newest = _newest_picture(last)
        featured = Featured(
            "Now reading", last.title, _url(library, last.path, directory=True),
            _picture(library, *newest) if newest else None, _byline(last),
            _progress_info(last), "Visit the series", newest[0].name if newest else "")
    rejected = (_rejected_section(library),) if library.rejected is not None else ()
    index = Index("Book library", groups,
                  lead="Characters, places and things from your books, up to where "
                       "you've read.",
                  featured=featured, blocks=rejected,
                  empty="No books yet. Import an EPUB with the book-import skill, then reload "
                        "this page.")
    return Page("Book library", (Crumb("Library"),), index, site(library), current="/")


def series_page(library: Library, series: Series) -> Page:
    blocks = []
    if series.progress_error:
        blocks.append(f'<div class="banner error">Could not read the reading progress: '
                      f"{escape(series.progress_error)} Every memory note is treated as a "
                      "spoiler until it is fixed.</div>")
    else:
        blocks.append(f'<section class="panel" aria-label="Reading progress">'
                      f'<h2 class="eyebrow">Reading progress</h2>'
                      f"<p>{escape(describe_progress(series))}</p>"
                      f"{_progress_notes(series)}</section>")
    blocks.append(_books(library, series))
    groups = tuple(
        Group(slug_title(name), tuple(_entry_item(library, entity) for entity in entities),
              anchor=name)
        for name, entities in series.categories.items())
    eyebrow = ("Standalone" if series.standalone
               else f"Series · {count(len(series.volumes), 'book')}")
    shown = parts.backdrop((entity, image) for entity in series.entities
                           for image in entity.images)
    listing = Listing(series.title, groups, byline=_byline(series), eyebrow=eyebrow,
                      blocks=tuple(blocks),
                      empty="No characters, locations or other entities yet.",
                      backdrop=_picture(library, *shown) if shown else None,
                      backdrop_of=_entry_link(library, shown[0]) if shown else None)
    summary = " · ".join((count(_pictures(series), "picture"),
                          count(len(series.entities), "entry", "entries"),
                          count(len(series.volumes), "book")))
    url = _url(library, series.path, directory=True)
    return Page(series.title, (HOME, Crumb(series.title)), listing, site(library),
                current=url, summary=summary)


def entity_page(library: Library, series: Series, entity: Entity) -> Page:
    """The entry's first picture, the favorite or else the newest, as its page shows it."""
    return _viewer_page(library, series, entity, entity.images[0] if entity.images else None)


def picture_page(library: Library, series: Series, entity: Entity, image: Image) -> Page:
    return _viewer_page(library, series, entity, image)


def rejected_series_page(library: Library, rejected: RejectedSeries) -> Page:
    """Like series_page, but with only the entities that have rejected images."""
    out = [f"<h1>{escape(rejected.title)}</h1>",
           f'<p class="byline">Rejected images · {escape(rejected.author)}</p>',
           _library_link(library, rejected.series)]
    for name, entities in rejected.categories.items():
        out.append(_category(library, name, entities))
    crumbs = (HOME, REJECTED_IMAGES, Crumb(rejected.title))
    return Page(f"Rejected images · {rejected.title}", crumbs, Prose("".join(out)),
                site(library))


def rejected_entity_page(library: Library, rejected: RejectedSeries,
                         entity: RejectedEntity) -> Page:
    category = slug_title(entity.category)
    figures = "".join(parts.rejected_figure(library.root, image, entity.name)
                      for image in entity.images)
    body = (f"<h1>{escape(entity.name)}</h1>"
            f'<p class="byline">Rejected images · {escape(category.rstrip("s"))} · '
            f"{escape(rejected.title)}</p>{_library_link(library, entity.entity)}"
            f'<div class="grid rejected" style="--min: 300px">{figures}</div>')
    series_url = _url(library, rejected.path, directory=True)
    crumbs = (HOME, REJECTED_IMAGES, Crumb(rejected.title, series_url),
              Crumb(category, f"{series_url}#{quote(entity.category)}"), Crumb(entity.name))
    return Page(f"{entity.name} · Rejected images · {rejected.title}", crumbs, Prose(body),
                site(library))


def note_page(library: Library, series: Series, volume: Volume | None, note: Path) -> Page:
    label = NOTE_LABELS.get(note.name, note.name)
    content = f'<div class="prose">{render_markdown(_read(note))}</div>'
    if volume is not None and is_spoiler(volume, note):
        where = ("This book" if series.standalone or volume.number is None
                 else f"Volume {volume.number}")
        content = (f'<details class="spoiler"><summary>{icon("warning")} Spoilers: '
                   f"{escape(where)} is past your reading progress "
                   f"({escape(describe_progress(series))}). Show anyway"
                   f"</summary>{content}</details>")
    series_url = _url(library, series.path, directory=True)
    crumbs = [HOME, Crumb(series.title, series_url)]
    title = series.title
    if volume is not None and not series.standalone:
        crumbs.append(Crumb(_volume_label(series, volume)))
        title = volume.title
    crumbs.append(Crumb(label))
    return Page(f"{label} · {title}", tuple(crumbs), Prose(content), site(library),
                current=series_url)


def error_page(status: int, message: str) -> Page:
    return Page(str(status), (HOME,), Prose(f"<h1>{status}</h1><p>{escape(message)}</p>"),
                EMPTY)


# The viewer


def _viewer_page(library: Library, series: Series, entity: Entity,
                 image: Image | None) -> Page:
    root = library.root
    category = slug_title(entity.category)
    series_url = _url(library, series.path, directory=True)
    category_url = f"{series_url}#{quote(entity.category)}"
    stops = _stops(series)
    place = next(i for i, (stop, shown) in enumerate(stops)
                 if stop is entity and shown is image)
    entries = series.entities
    here = entries.index(entity)
    start = max(0, min(here - NEIGHBOURS // 2, len(entries) - NEIGHBOURS))
    before, after = parts.around(entries, here)
    description = parts.description(entity.description)
    shown: dict[str, Any] = {
        "previous": _link(library, stops[place - 1]) if place > 0 else None,
        "next": _link(library, stops[place + 1]) if place + 1 < len(stops) else None,
        "neighbours": tuple(_entry_item(library, other, current=other is entity)
                            for other in entries[start:start + NEIGHBOURS]),
        "neighbours_label": "Nearby entries",
        "walk": Walk(Link(series.title, series_url), _entry_link(library, before),
                     _entry_link(library, after)),
        "profile": parts.text(description, "Show the whole profile")
        if description.strip() else None,
        "profile_title": "Profile",
        "live": _rejected_link(library, entity) + parts.waiting_prompts(entity.pending),
    }
    picture = None
    title = f"{entity.name} · {series.title}"
    if image is not None:
        about = parts.about(image, LIBRARY, NOT_INFO)
        picture = _picture(library, entity, image, about.title)
        shown |= {
            "subtitle": about.title,
            "position": parts.position(entity.images, image),
            "version": parts.position(entity.images, image),
            "versions": parts.versions(root, LIBRARY, entity.images, entity.name,
                                       entity.favorite, image,
                                       lambda version: parts.page_url(root, version),
                                       not_info=NOT_INFO),
            "info": about.info, "prompt": about.prompt, "sections": about.sections,
            "sidecar": about.sidecar,
            "actions": parts.favorite_button(root, entity.favorite, image),
        }
        title = f"{_name(entity, image)} · {series.title}"
    viewer = Viewer(entity.name, Link(f"{category.rstrip('s')} · {series.title}", category_url),
                    Link(series.title, series_url), picture, empty="No pictures yet.", **shown)
    crumbs = (HOME, Crumb(series.title, series_url), Crumb(category, category_url),
              Crumb(entity.name))
    return Page(title, crumbs, viewer, site(library), current=series_url,
                subject=_url(library, entity.path, directory=True))


def _stops(series: Series) -> list[Stop]:
    """Every picture of the series in its page's order, and each entry without one."""
    stops: list[Stop] = []
    for entity in series.entities:
        stops.extend((entity, image) for image in entity.images)
        if not entity.images:
            stops.append((entity, None))
    return stops


def _entry_link(library: Library, entity: Entity | None) -> Link | None:
    if entity is None:
        return None
    return Link(entity.name, _url(library, entity.path, directory=True))


def _link(library: Library, stop: Stop) -> Link:
    entity, image = stop
    if image is None:
        return Link(entity.name, _url(library, entity.path, directory=True))
    return Link(_name(entity, image), parts.page_url(library.root, image))


def _name(entity: Entity, image: Image) -> str:
    """The entry's name, and the version if it has several."""
    if len(entity.images) > 1:
        return f"{entity.name}, {parts.version_labels(entity.images)[image.path].lower()}"
    return entity.name


# Pieces


def _byline(series: Series) -> str:
    return series.author + (" · standalone" if series.standalone else "")


def _newest_picture(series: Series) -> tuple[Entity, Image] | None:
    """The series' picture whose prompt was prepared last, with its entry."""
    pictures = [(entity, image) for entity in series.entities for image in entity.images]
    if not pictures:
        return None
    return max(pictures, key=lambda found: prepared(found[1]) or date.min)


def _progress_info(series: Series) -> tuple[tuple[str, str], ...]:
    """The reading progress and the series' counts, as name and value."""
    info = [("Reading", ", ".join(_reading(series)))]
    if series.progress is not None and series.progress.updated is not None:
        info.append(("Updated", parts.day_label(series.progress.updated)))
    info.append(("Books", str(len(series.volumes))))
    if series.entities:
        entries = count(len(series.entities), "entry", "entries")
        info.append(("Pictures", f"{_pictures(series)}, of {entries}"))
    return tuple(info)


def _pictures(series: Series) -> int:
    return sum(len(entity.images) for entity in series.entities)


def _picture(library: Library, entity: Entity, image: Image, title: str = "") -> Picture:
    alt = _name(entity, image) + (f": {title}" if title else "")
    return parts.picture(library.root, image, alt, favorite=image.path.name == entity.favorite)


def _entry_item(library: Library, entity: Entity, current: bool = False,
                with_category: bool = False) -> Item:
    detail = count(len(entity.images), "picture") if entity.images else "no pictures"
    if with_category:
        detail = f"{slug_title(entity.category).rstrip('s')} · {detail}"
    if entity.description is None:
        detail += " · no description"
    first = entity.images[0] if entity.images else None
    return Item(entity.name, _url(library, entity.path, directory=True),
                _picture(library, entity, first) if first is not None else None,
                detail=detail, versions=len(entity.images),
                made=prepared(first) if first is not None else None, current=current,
                chosen=parts.chosen(entity.images, entity.favorite),
                rejected=_rejected_count(library, entity))


def _rejected_count(library: Library, entity: Entity) -> int:
    """How many rejected images the entry has, if the viewer shows them."""
    return sum(len(rejected.images) for series in library.rejected or []
               for rejected in series.entities if rejected.entity is entity)


def _series_group(library: Library, series: Series) -> Group:
    url = _url(library, series.path, directory=True)
    pictured = [entity for entity in series.entities if entity.images]
    counts = [count(len(series.volumes), "book"), *_category_counts(series)]
    entries = len(series.entities)
    more = Link(f"See all {count(entries, 'entry', 'entries')}" if entries
                else "Open the series", url)
    columns = [("Reading progress", describe_progress(series)),
               ("Books", str(len(series.volumes))), ("Entries", str(entries)),
               ("Pictures", str(_pictures(series))),
               ("No favorite", str(sum(len(entity.images) > 1
                                       and not parts.chosen(entity.images, entity.favorite)
                                       for entity in series.entities)))]
    if library.rejected is not None:
        columns.append(("Rejected", str(sum(_rejected_count(library, entity)
                                            for entity in series.entities))))
    return Group(series.title,
                 tuple(_entry_item(library, entity, with_category=True)
                       for entity in pictured),
                 url=url, byline=_byline(series),
                 facts=(describe_progress(series), " · ".join(counts)),
                 columns=tuple(columns), total=entries,
                 more=more, empty="No pictures of this series yet. Its notes are on the series "
                                  "page.")


def _books(library: Library, series: Series) -> str:
    heading = "Book" if series.standalone else "Books"
    current = series.progress.volume if series.progress is not None and \
        series.progress.status is Status.READING else None
    out = [f'<section class="panel books" aria-label="{heading}">'
           f'<h2 class="eyebrow">{heading}</h2>']
    for volume in series.volumes:
        links = []
        for note in volume.notes:
            label = escape(NOTE_LABELS.get(note.name, note.name))
            if is_spoiler(volume, note):
                links.append(f'<a class="pill past" href="{_href(library, note)}" '
                             f'title="Past your reading progress">{icon("warning", 14)}'
                             f"{label}</a>")
            else:
                links.append(f'<a class="pill" href="{_href(library, note)}">{label}</a>')
        notes = "".join(links) or '<span class="muted">no notes</span>'
        reading = ('<span class="badge-reading">Reading</span>'
                   if current is not None and volume.number == current
                   and not series.standalone else "")
        out.append(f'<div class="book"><span class="book-title">'
                   f"{escape(_volume_label(series, volume))}{reading}</span>{notes}</div>")
    if series.note:
        out.append(f'<div class="book"><a class="pill" href="{_href(library, series.note)}">'
                   "Series notes</a></div>")
    out.append("</section>")
    return "".join(out)


def _series_card(library: Library, series: RejectedSeries, status: str,
                 counts: list[str]) -> str:
    strip = "".join(_thumb(library, entity, css="") for entity in series.entities
                    if entity.images)
    return (f'<a class="card series-card" href="{_href(library, series.path, directory=True)}">'
            f"<h2>{escape(series.title)}</h2>"
            f'<div class="muted">{escape(series.author)}</div>'
            f"<div>{escape(status)}</div>"
            f'<div class="muted">{escape(" · ".join(counts))}</div>'
            + (f'<div class="strip">{strip}</div>' if strip else "") + "</a>")


def _category_counts(series: Series | RejectedSeries) -> list[str]:
    return [count(len(group), slug_title(name).lower().rstrip("s"))
            for name, group in series.categories.items()]


def _category(library: Library, name: str, entities: Sequence[RejectedEntity]) -> str:
    cards = []
    for entity in entities:
        detail = count(len(entity.images), "rejected image")
        cards.append(f'<a class="card" href="{_href(library, entity.path, directory=True)}">'
                     f"{_thumb(library, entity)}"
                     f'<div class="body"><div class="name">{escape(entity.name)}</div>'
                     f'<div class="muted">{detail}</div></div></a>')
    return (f'<h2 id="{escape(name)}">{escape(slug_title(name))} '
            f'<span class="muted">({len(entities)})</span></h2>'
            f'<div class="grid">{"".join(cards)}</div>')


def _rejected_section(library: Library) -> str:
    """The home page's section of rejected images, if the viewer shows them."""
    if library.rejected is None:
        return ""
    total = sum(rejected.image_count for rejected in library.rejected)
    heading = f'<h2 id="rejected">Rejected images <span class="muted">({total})</span></h2>'
    if not library.rejected:
        return f'<section class="rejected-images">{heading}' \
               '<p class="muted">No rejected images.</p></section>'
    cards = [_series_card(library, rejected, count(rejected.image_count, "rejected image"),
                          _category_counts(rejected))
             for rejected in library.rejected]
    return (f'<section class="rejected-images">{heading}<div class="grid" '
            f'style="--min: 320px">{"".join(cards)}</div></section>')


def _rejected_link(library: Library, entity: Entity) -> str:
    """An entity's link to its rejected images, if it has any and the viewer shows them."""
    for series in library.rejected or []:
        for rejected in series.entities:
            if rejected.entity is entity:
                href = _href(library, rejected.path, directory=True)
                return (f'<p><a class="pill" href="{href}">'
                        f'{count(len(rejected.images), "rejected image")}</a></p>')
    return ""


def _library_link(library: Library, kept: Series | Entity | None) -> str:
    """The link from a page of rejected images back to the normal page, if there is one."""
    if kept is None:
        return ""
    href = _href(library, kept.path, directory=True)
    return f'<p><a class="pill" href="{href}">View in library</a></p>'


def _progress_notes(series: Series) -> str:
    """The free-form notes below the front matter of reading-progress.md."""
    lines = _read(series.path / PROGRESS_FILE).splitlines()
    if lines and lines[0].strip() == "---":
        end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), 0)
        lines = lines[end + 1:]
    text = "\n".join(lines)
    if not text.strip():
        return ""
    return (f'<details class="more"><summary>Progress notes</summary><div class="prose">'
            f"{render_markdown(text)}</div></details>")


def _thumb(library: Library, entity: RejectedEntity, css: str = "thumb") -> str:
    return parts.thumb(library.root, entity.images, entity.name, css)


def _volume_label(series: Series, volume: Volume) -> str:
    if series.standalone or volume.number is None:
        return volume.title
    return f"Volume {volume.number}: {volume.title}"


def _url(library: Library, path: Path, directory: bool = False) -> str:
    """The percent-encoded URL of a library file or folder."""
    return parts.url(library.root, path, directory)


def _href(library: Library, path: Path, directory: bool = False) -> str:
    return parts.href(library.root, path, directory)

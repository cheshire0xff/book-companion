"""The content of each book-view page, as a `Page` for image_catalog's layout to frame.

Every value from the library is HTML-escaped here, and Markdown is rendered with
raw HTML disabled, so a note can never inject markup or scripts. Images, prompts and
favorites are rendered as in every catalogue (image_catalog.view.parts).
"""

from __future__ import annotations

from collections.abc import Sequence
from html import escape
from pathlib import Path
from urllib.parse import quote

from book_companion.core.layout import PROGRESS_FILE
from book_companion.core.progress import Status
from book_companion.view.scan import (
    Entity,
    Library,
    RejectedEntity,
    RejectedSeries,
    Series,
    Volume,
    is_spoiler,
)
from image_catalog.view import parts
from image_catalog.view.layout import Crumb, Page
from image_catalog.view.parts import count as _count
from image_catalog.view.parts import render_markdown
from image_catalog.view.scan import read_text as _read
from image_catalog.view.scan import slug_title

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


def describe_progress(series: Series) -> str:
    progress = series.progress
    if progress is None:
        return "Reading progress unavailable"
    parts = []
    if not series.standalone and progress.volume is not None:
        parts.append(f"Volume {progress.volume}")
    if progress.status is Status.READING and progress.chapter is not None:
        part = f"part {progress.part}, " if progress.part is not None else ""
        parts.append(f"read through {part}chapter {progress.chapter}")
    elif progress.status is Status.READING and progress.section is not None:
        parts.append(f"read through section {progress.section}")
    else:
        parts.append(progress.status.value)
    if progress.updated is not None:
        parts.append(f"updated {progress.updated.isoformat()}")
    return " · ".join(parts)


# Pages


def index_page(library: Library) -> Page:
    crumbs = (Crumb("Library"),)
    if not library.series:
        return Page("Book library", crumbs,
                    '<h1>Book library</h1><p class="muted">No books yet. Import an EPUB with '
                    "the book-import skill, then reload this page.</p>"
                    + _rejected_section(library))
    cards = [_series_card(library, series, describe_progress(series),
                          [_count(len(series.volumes), "book"), *_category_counts(series)])
             for series in library.series]
    body = f'<h1>Book library</h1><div class="grid" style="--min: 320px">{"".join(cards)}</div>'
    return Page("Book library", crumbs, body + _rejected_section(library))


def series_page(library: Library, series: Series) -> Page:
    out = [f"<h1>{escape(series.title)}</h1>",
           f'<p class="byline">{escape(series.author)}'
           f"{' · standalone' if series.standalone else ''}</p>"]
    if series.progress_error:
        out.append(f'<div class="banner error">Could not read the reading progress: '
                   f"{escape(series.progress_error)} Every memory note is treated as a spoiler "
                   "until it is fixed.</div>")
    else:
        out.append(f'<div class="panel"><strong>Reading progress:</strong> '
                   f"{escape(describe_progress(series))}{_progress_notes(series)}</div>")
    out.append(_books(library, series))
    for name, entities in series.categories.items():
        out.append(_category(library, name, entities))
    if not series.categories:
        out.append('<p class="muted">No characters, locations or other entities yet.</p>')
    return Page(series.title, (HOME, Crumb(series.title)), "".join(out))


def entity_page(library: Library, series: Series, entity: Entity) -> Page:
    category = slug_title(entity.category)
    out = [f"<h1>{escape(entity.name)}</h1>",
           f'<p class="byline">{escape(category.rstrip("s"))} · {escape(series.title)}</p>',
           _rejected_link(library, entity),
           parts.images_and_description(library.root, entity.name, entity.images,
                                        entity.favorite, entity.description, entity.pending)]
    series_url = _url(library, series.path, directory=True)
    crumbs = (HOME, Crumb(series.title, series_url),
              Crumb(category, f"{series_url}#{quote(entity.category)}"), Crumb(entity.name))
    return Page(f"{entity.name} · {series.title}", crumbs, "".join(out))


def rejected_series_page(library: Library, rejected: RejectedSeries) -> Page:
    """Like series_page, but with only the entities that have rejected images."""
    out = [f"<h1>{escape(rejected.title)}</h1>",
           f'<p class="byline">Rejected images · {escape(rejected.author)}</p>',
           _library_link(library, rejected.series)]
    for name, entities in rejected.categories.items():
        out.append(_category(library, name, entities))
    crumbs = (HOME, REJECTED_IMAGES, Crumb(rejected.title))
    return Page(f"Rejected images · {rejected.title}", crumbs, "".join(out))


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
    return Page(f"{entity.name} · Rejected images · {rejected.title}", crumbs, body)


def note_page(library: Library, series: Series, volume: Volume | None, note: Path) -> Page:
    label = NOTE_LABELS.get(note.name, note.name)
    content = f'<div class="prose">{render_markdown(_read(note))}</div>'
    if volume is not None and is_spoiler(volume, note):
        where = ("This book" if series.standalone or volume.number is None
                 else f"Volume {volume.number}")
        content = (f'<details class="spoiler"><summary>⚠ Spoilers: {escape(where)} is past your '
                   f"reading progress ({escape(describe_progress(series))}). Show anyway"
                   f"</summary>{content}</details>")
    crumbs = [HOME, Crumb(series.title, _url(library, series.path, directory=True))]
    title = series.title
    if volume is not None and not series.standalone:
        crumbs.append(Crumb(_volume_label(series, volume)))
        title = volume.title
    crumbs.append(Crumb(label))
    return Page(f"{label} · {title}", tuple(crumbs), content)


def error_page(status: int, message: str) -> Page:
    return Page(str(status), (HOME,), f"<h1>{status}</h1><p>{escape(message)}</p>")


# Pieces


def _books(library: Library, series: Series) -> str:
    heading = "Book" if series.standalone else "Volumes"
    out = [f'<h2>{heading}</h2><ul class="books">']
    for volume in series.volumes:
        links = []
        for note in volume.notes:
            label = escape(NOTE_LABELS.get(note.name, note.name))
            if is_spoiler(volume, note):
                links.append(f'<a class="pill past" href="{_href(library, note)}" '
                             f'title="Past your reading progress">⚠ {label}</a>')
            else:
                links.append(f'<a class="pill" href="{_href(library, note)}">{label}</a>')
        notes = "".join(links) or '<span class="muted">no notes</span>'
        out.append(f"<li><span>{escape(_volume_label(series, volume))}</span>{notes}</li>")
    if series.note:
        out.append(f'<li><a class="pill" href="{_href(library, series.note)}">Series notes</a>'
                   "</li>")
    out.append("</ul>")
    return "".join(out)


def _series_card(library: Library, series: Series | RejectedSeries, status: str,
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
    return [_count(len(group), slug_title(name).lower().rstrip("s"))
            for name, group in series.categories.items()]


def _category(library: Library, name: str,
              entities: Sequence[Entity | RejectedEntity]) -> str:
    cards = []
    for entity in entities:
        if isinstance(entity, RejectedEntity):
            detail = _count(len(entity.images), "rejected image")
        else:
            detail = _count(len(entity.images), "image") if entity.images else "no images"
            if entity.description is None:
                detail += " · no description"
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
        return heading + '<p class="muted">No rejected images.</p>'
    cards = [_series_card(library, rejected, _count(rejected.image_count, "rejected image"),
                          _category_counts(rejected))
             for rejected in library.rejected]
    return f'{heading}<div class="grid" style="--min: 320px">{"".join(cards)}</div>'


def _rejected_link(library: Library, entity: Entity) -> str:
    """An entity's link to its rejected images, if it has any and the viewer shows them."""
    for series in library.rejected or []:
        for rejected in series.entities:
            if rejected.entity is entity:
                href = _href(library, rejected.path, directory=True)
                count = _count(len(rejected.images), "rejected image")
                return f'<p><a class="pill" href="{href}">{count}</a></p>'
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
    return (f'<details><summary>Progress notes</summary><div class="prose">'
            f"{render_markdown(text)}</div></details>")


def _thumb(library: Library, entity: Entity | RejectedEntity, css: str = "thumb") -> str:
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

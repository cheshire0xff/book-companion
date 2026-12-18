"""Wall: every image whole, in justified rows; an image opens a page of its own.

The rows are justified by CSS alone: each tile's flex-grow and flex-basis come from its
picture's aspect ratio (the --ar property), so a row's tiles share one height, and a filler
after the last tile keeps the last row from stretching. Nothing is cropped beyond what
rounding needs. A home page shows its images as a stream grouped by the day their prompts
were prepared (the gallery), or a row per group (the library's series).

The image page is a large viewer with previous and next, a strip of its neighbours, its
versions, and its sidecar beside it. "Hide the details" is a checkbox that the stylesheet
reads with :has(), so it needs no script.
"""

from __future__ import annotations

from datetime import date
from html import escape
from itertools import groupby

from image_catalog.view.icons import icon
from image_catalog.view.layouts import Chrome
from image_catalog.view.layouts.common import CURRENT, crumbs, footer, header, initial
from image_catalog.view.model import (
    Group,
    Index,
    Item,
    Listing,
    Page,
    Prose,
    Stream,
    Text,
    Viewer,
)
from image_catalog.view.parts import count, day_label, picture_html

TILE_SIZES = "(max-width: 700px) 100vw, 40vw"  # how wide a tile is at most, for srcset


def render(page: Page, chrome: Chrome) -> str:
    content = page.content
    if isinstance(content, Viewer):
        return _viewer(page, content, chrome)
    if isinstance(content, Index):
        main = _index(content)
    elif isinstance(content, Listing):
        main = crumbs(page.crumbs) + _listing(content)
    elif isinstance(content, Prose):
        main = crumbs(page.crumbs) + f'<div class="prose-page">{content.body}</div>'
    return (f'<div class="site" id="top">{header(page, chrome)}'
            f"<main>{main}</main>{footer(page)}</div>")


# Home pages and listings


def _index(index: Index) -> str:
    out = [_title(index.title, index.lead, "lead")]
    if index.empty and not (index.stream and index.stream.items) and not index.groups:
        out.append(f'<p class="muted">{escape(index.empty)}</p>')
    elif index.stream is not None:
        out.append(_stream(index.stream))
    else:
        out.extend(_series_row(group) for group in index.groups)
    out.extend(index.blocks)
    return "".join(out)


def _listing(listing: Listing) -> str:
    out = [_title(listing.title, listing.byline, "byline")]
    if listing.description:
        out.append(f'<div class="description prose">{listing.description}</div>')
    if listing.blocks:
        out.append(f'<div class="blocks">{"".join(listing.blocks)}</div>')
    if listing.stream is not None:
        out.append(_stream(listing.stream))
    anchored = [group for group in listing.groups if group.anchor]
    if len(anchored) > 1:
        out.append('<nav class="chips sections" aria-label="Sections">'
                   + "".join(f'<a class="chip" href="#{escape(group.anchor or "")}">'
                             f'{escape(group.name)} <span class="n">{_total(group)}</span></a>'
                             for group in anchored)
                   + "</nav>")
    out.extend(_section(group) for group in listing.groups)
    if listing.empty and not listing.groups and listing.stream is None:
        out.append(f'<p class="muted">{escape(listing.empty)}</p>')
    return "".join(out)


def _title(title: str, line: str, css: str) -> str:
    second = f'<p class="{css}">{escape(line)}</p>' if line else ""
    return f'<div class="title-row"><h1>{escape(title)}</h1>{second}</div>'


def _stream(stream: Stream) -> str:
    """The images grouped by the day they were prepared, newest first."""
    out = []
    for day, items in groupby(stream.items, key=lambda item: item.made):
        shown = list(items)
        out.append(f'<section class="day" aria-label="{escape(_day(day))}">'
                   f'<h2 class="eyebrow">{escape(_day(day))} '
                   f'<span>· {count(len(shown), "image")}</span></h2>'
                   f"{_rows(shown, hover=True)}</section>")
    if stream.more is not None:
        out.append(f'<p class="more"><a class="button" href="{escape(stream.more.url)}">'
                   f'{escape(stream.more.label)}{icon("right", 16)}</a></p>')
    return "".join(out)


def _day(day: date | None) -> str:
    return day_label(day) if day is not None else "Undated"


def _series_row(group: Group) -> str:
    """A group on a home page: its name and facts, then a row of its first items."""
    name = escape(group.name)
    title = f'<a href="{escape(group.url)}">{name}</a>' if group.url else name
    more = (f'<a class="more-link" href="{escape(group.more.url)}">{escape(group.more.label)}'
            f'{icon("right", 16)}</a>' if group.more else "")
    byline = f'<span class="byline">{escape(group.byline)}</span>' if group.byline else ""
    facts = f'<p class="facts">{escape(" · ".join(group.facts))}</p>' if group.facts else ""
    body = (_rows(list(group.items)) if group.items
            else f'<p class="empty-note">{escape(group.empty)}</p>' if group.empty else "")
    return (f'<section class="group" aria-label="{name}"><div class="group-head">'
            f"<h2>{title}</h2>{byline}{more}</div>{facts}{body}</section>")


def _section(group: Group) -> str:
    """A group on a listing: a small heading, then all its items in rows."""
    anchor = f' id="{escape(group.anchor)}"' if group.anchor else ""
    body = (_rows(list(group.items)) if group.items
            else f'<p class="empty-note">{escape(group.empty)}</p>' if group.empty else "")
    more = (f'<p class="more"><a class="button" href="{escape(group.more.url)}">'
            f'{escape(group.more.label)}{icon("right", 16)}</a></p>' if group.more else "")
    return (f'<section class="group listed"{anchor} aria-label="{escape(group.name)}">'
            f'<h2 class="eyebrow">{escape(group.name)} <span>· {_total(group)}</span></h2>'
            f"{body}{more}</section>")


def _total(group: Group) -> int:
    return group.total if group.total is not None else len(group.items)


def _rows(items: list[Item], hover: bool = False) -> str:
    """Tiles in justified rows; with `hover`, names show only on hover and focus."""
    tiles = "".join(_tile(item, hover) for item in items)
    return f'<div class="rows">{tiles}<span class="fill" aria-hidden="true"></span></div>'


def _tile(item: Item, hover: bool) -> str:
    """A picture with its name; in a stream of images (`hover`), the name shows on hover
    and a badge says how many versions its subject has."""
    ratio = item.picture.ratio if item.picture else 0.8
    shown = (picture_html(item.picture, sizes=TILE_SIZES) if item.picture
             else initial(item.name))
    badge = (f'<span class="badge">{icon("versions", 13)}{item.versions} versions</span>'
             if hover and item.versions > 1 else "")
    detail = f'<span class="detail">{escape(item.detail)}</span>' if item.detail else ""
    css = "tile hover" if hover else "tile"
    return (f'<a class="{css}" href="{escape(item.url)}" style="--ar: {ratio:.4f}">{shown}'
            f'{badge}<span class="caption"><span class="name">{escape(item.name)}</span>'
            f"{detail}</span></a>")


# The image viewer


def _viewer(page: Page, viewer: Viewer, chrome: Chrome) -> str:
    back = escape(viewer.back.url)
    trail = page.crumbs[1:]  # the back button stands for the first crumb
    position = f'<span class="position">{escape(viewer.position)}</span>' \
        if viewer.position else ""
    full = (f'<a class="icon-button" href="{escape(viewer.picture.full)}" '
            f'aria-label="Open the full-size image">{icon("expand", 19)}</a>'
            if viewer.picture else "")
    tools = (f'<div class="tools">{position}{full}'
             '<input type="checkbox" id="hide-details" class="hide-details" '
             'aria-label="Hide the details">'
             f'<label for="hide-details" class="icon-button" title="Hide the details">'
             f'{icon("info", 19)}</label>'
             f'<a class="icon-button" href="{back}" aria-label="Close">{icon("close", 20)}</a>'
             "</div>")
    bar = (f'<div class="bar"><a class="back" href="{back}">{icon("back")}'
           f"{escape(viewer.back.label)}</a>{crumbs(trail)}{tools}</div>")
    if viewer.picture is not None:
        shown = picture_html(viewer.picture, css="shown", small=False, lazy=False)
    else:
        shown = f'<p class="empty-note">{escape(viewer.empty)}</p>'
    arrows = "".join(
        f'<a class="arrow {css}" href="{escape(link.url)}" '
        f'aria-label="{escape(label)}: {escape(link.label)}">{icon(name, 22)}</a>'
        for css, name, label, link in (("previous", "left", "Previous", viewer.previous),
                                       ("next", "right", "Next", viewer.next))
        if link is not None)
    strip = ""
    if viewer.neighbours:
        films = "".join(
            f'<a class="film" href="{escape(item.url)}" aria-label="{escape(item.name)}"'
            f'{CURRENT if item.current else ""} style="--ar: {_ratio(item):.4f}">'
            f'{picture_html(item.picture, sizes="120px") if item.picture else initial(item.name)}'
            "</a>"
            for item in viewer.neighbours)
        strip = (f'<nav class="strip" aria-label="{escape(viewer.neighbours_label)}">'
                 f"{films}</nav>")
    stage = (f'<section class="stage" aria-label="Image">{bar}'
             f'<div class="frame">{shown}{arrows}</div>{strip}</section>')
    return (f'<div class="viewer" id="top">{stage}{_about(viewer, chrome)}</div>')


def _ratio(item: Item) -> float:
    return item.picture.ratio if item.picture else 0.8


def _about(viewer: Viewer, chrome: Chrome) -> str:
    out = [f'<a class="eyebrow-link" href="{escape(viewer.eyebrow.url)}">'
           f"{escape(viewer.eyebrow.label)}</a>",
           f"<h1>{escape(viewer.title)}</h1>"]
    if viewer.subtitle:
        out.append(f'<p class="subtitle">{escape(viewer.subtitle)}</p>')
    if len(viewer.versions) > 1:
        out.append(f'<h2 class="eyebrow">Versions <span>{len(viewer.versions)}</span></h2>'
                   f'<div class="versions">{"".join(map(_version, viewer.versions))}</div>')
    out.append(viewer.actions)
    if viewer.info:
        rows = "".join(f"<dt>{escape(name)}</dt><dd>{escape(value)}</dd>"
                       for name, value in viewer.info)
        out.append(f'<dl class="info">{rows}</dl>')
    if viewer.profile is not None:
        out.append(f'<h2 class="eyebrow">{escape(viewer.profile_title)}</h2>'
                   f'<div class="profile prose">{_text(viewer.profile)}</div>')
    if viewer.prompt is not None:
        if viewer.profile is not None:  # the profile comes first; the prompt can wait
            out.append(_disclosure("Prompt", viewer.prompt.lead + viewer.prompt.rest))
        else:
            out.append(f'<h2 class="eyebrow">Prompt</h2>'
                       f'<div class="prompt-text">{_text(viewer.prompt)}</div>')
    out.extend(_disclosure(name, html) for name, html in viewer.sections)
    if viewer.sidecar:
        out.append(_disclosure("The whole sidecar", viewer.sidecar))
    out.append(viewer.live)
    out.append(f'<div class="controls">{chrome.switch}{chrome.palette}</div>')
    return f'<aside class="about" aria-label="About this image">{"".join(out)}</aside>'


def _version(item: Item) -> str:
    star = ""
    if item.picture is not None and item.picture.favorite:
        star = icon("star", 12, label="Favorite", css="star", filled=True)
    shown = picture_html(item.picture, sizes="96px") if item.picture else initial(item.name)
    return (f'<a class="version" href="{escape(item.url)}"{CURRENT if item.current else ""}>'
            f'{shown}<span>{escape(item.name)}{star}</span></a>')


def _text(text: Text) -> str:
    if not text.rest:
        return text.lead
    return (f'{text.lead}<details class="more"><summary>{escape(text.more)}</summary>'
            f"{text.rest}</details>")


def _disclosure(name: str, html: str) -> str:
    return (f'<details class="section"><summary>{escape(name)}{icon("down", 16)}</summary>'
            f'<div class="prose">{html}</div></details>')

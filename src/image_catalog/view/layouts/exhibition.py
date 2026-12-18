"""Exhibition: a white-cube gallery, calm and readable, with fewer images per screen.

A home page shows one featured work (the newest image, or the series read last), then a
room per group (a collection, or a series) with its first few works and a link to the
rest. A collection's or series' page is a room per section of it (a series' categories).
A subject's or entry's page is the work with its wall label (the info list), its essay
(the profile if it has one, or else the prompt), its other versions, and the previous and
next works, which walk the catalogue's subjects or entries across its groups.

Works keep their shape: each is as wide as its aspect ratio (the --ar property) times the
room's height, so nothing is cropped.
"""

from __future__ import annotations

from html import escape

from image_catalog.view.icons import icon
from image_catalog.view.layouts import Chrome
from image_catalog.view.layouts.common import (
    crumbs,
    disclosure,
    footer,
    header,
    initial,
    text,
)
from image_catalog.view.model import (
    Featured,
    Group,
    Index,
    Item,
    Listing,
    Page,
    Site,
    Stream,
    Viewer,
)
from image_catalog.view.parts import count, picture_html

ROOM = 6  # how many works a room on a home page shows, at most
HOME_HEIGHT = 240  # pixels: how tall the works in a home page's rooms are, or a listing's
LISTING_HEIGHT = 180  # in a listing of several sections, such as a series' categories
VERSION_HEIGHT = 160  # a work's other versions
FEATURED_WIDTH = 400  # the featured work's width, at most


def render(page: Page, chrome: Chrome) -> str:
    content = page.content
    if isinstance(content, Index):
        main = _index(page, content)
    elif isinstance(content, Listing):
        main = crumbs(page.crumbs) + _listing(page.site, content)
    elif isinstance(content, Viewer):
        main = crumbs(page.crumbs) + _work(page.site, content)
    else:
        main = crumbs(page.crumbs) + f'<div class="prose-page">{content.body}</div>'
    return (f'<div class="site" id="top">{header(page, chrome, chips=False, logo=False)}'
            f"<main>{main}</main>{footer(page)}</div>")


def _subject(site: Site) -> str:
    """What the layout calls a subject: a gallery's subjects are its works."""
    return "work" if site.subject == "subject" else site.subject


def _plural(word: str) -> str:
    return word[:-1] + "ies" if word.endswith("y") else word + "s"


# Home pages


def _index(page: Page, index: Index) -> str:
    if index.featured is not None:
        out = [f'<h1 class="sr-only">{escape(page.title)}</h1>', _featured(index.featured)]
    else:
        lead = f'<p class="essay-line">{escape(index.lead)}</p>' if index.lead else ""
        out = [f'<div class="masthead"><h1 class="display">{escape(index.title)}</h1>'
               f"{lead}</div>"]
    if index.empty and not index.groups:
        out.append(f'<p class="empty-note">{escape(index.empty)}</p>')
    out.extend(_room(page.site, group) for group in index.groups)
    out.extend(index.blocks)
    return "".join(out)


def _featured(featured: Featured) -> str:
    url = escape(featured.url)
    if featured.picture is not None:
        shown = picture_html(featured.picture, sizes=f"(max-width: 700px) 100vw, "
                                                     f"{FEATURED_WIDTH}px", lazy=False)
        ratio = featured.picture.ratio
    else:
        shown, ratio = initial(featured.title), 0.8
    caption = (f"<figcaption>{escape(featured.caption)}</figcaption>"
               if featured.caption else "")
    line = f'<p class="essay-line">{escape(featured.text)}</p>' if featured.text else ""
    return (f'<section class="featured" aria-label="{escape(featured.eyebrow)}">'
            f'<figure class="piece" style="--ar: {ratio:.4f}"><a href="{url}">{shown}</a>'
            f'{caption}</figure><div class="label">'
            f'<p class="kicker">{escape(featured.eyebrow)}</p>'
            f'<h2 class="display">{escape(featured.title)}</h2>{line}'
            f"{_facts(tuple((name, escape(value)) for name, value in featured.info))}"
            f'<a class="go" href="{url}">{escape(featured.action)}{icon("right", 18)}</a>'
            "</div></section>")


def _room(site: Site, group: Group) -> str:
    """A group on a home page: its name, byline and facts, then its first works."""
    name = escape(group.name)
    anchor = f' id="{escape(group.anchor)}"' if group.anchor else ""
    title = f'<a href="{escape(group.url)}">{name}</a>' if group.url else name
    byline = f'<p class="essay-line">{escape(group.byline)}</p>' if group.byline else ""
    facts = "".join(f'<p class="fact">{escape(fact)}</p>' for fact in group.facts)
    see = (f'<a class="go" href="{escape(group.url)}">See the {escape(site.group)}</a>'
           if group.url else "")
    if group.items:
        body = _works(group.items[:ROOM], HOME_HEIGHT, versions=True)
    else:
        body = f'<p class="empty-note">{escape(group.empty)}</p>' if group.empty else ""
    return (f'<section class="room"{anchor} aria-label="{name}"><div class="room-head"><div>'
            f'<p class="kicker">{escape(site.group.capitalize())}</p>'
            f'<h2 class="display">{title}</h2>{byline}{facts}</div>'
            f'<div class="room-meta">{see}</div></div>{body}</section>')


# Collections, series and every image


def _listing(site: Site, listing: Listing) -> str:
    kicker = f'<p class="kicker">{escape(listing.eyebrow)}</p>' if listing.eyebrow else ""
    byline = f'<p class="essay-line">{escape(listing.byline)}</p>' if listing.byline else ""
    out = [f'<div class="masthead">{kicker}<h1 class="display">{escape(listing.title)}</h1>'
           f"{byline}</div>"]
    if listing.description:
        out.append(f'<div class="description prose">{listing.description}</div>')
    if listing.blocks:
        out.append(f'<div class="blocks">{"".join(listing.blocks)}</div>')
    anchored = [group for group in listing.groups if group.anchor]
    if len(anchored) > 1:
        out.append('<nav class="rooms" aria-label="Sections">'
                   + "".join(f'<a href="#{escape(group.anchor or "")}">{escape(group.name)} '
                             f'<span>{_total(group)}</span></a>' for group in anchored)
                   + "</nav>")
    if listing.stream is not None:
        out.append(_stream(listing.stream))
    if len(listing.groups) == 1 and not listing.groups[0].anchor:
        out.append(_only(listing.groups[0]))  # the masthead already names it
    else:
        out.extend(_section(site, group) for group in listing.groups)
    if listing.empty and not listing.groups and listing.stream is None:
        out.append(f'<p class="empty-note">{escape(listing.empty)}</p>')
    return "".join(out)


def _stream(stream: Stream) -> str:
    if not stream.items:
        return ""
    return (f'<section class="room listed" aria-label="Works">'
            f"{_works(stream.items, HOME_HEIGHT)}</section>")


def _only(group: Group) -> str:
    """A listing's only section: all its works, under the listing's own title."""
    body = (_works(group.items, HOME_HEIGHT) if group.items
            else f'<p class="empty-note">{escape(group.empty)}</p>' if group.empty else "")
    return f'<section class="room listed" aria-label="{escape(group.name)}">{body}</section>'


def _section(site: Site, group: Group) -> str:
    """A section of a listing: its name and how many works, then all of them."""
    anchor = f' id="{escape(group.anchor)}"' if group.anchor else ""
    total = _total(group)
    noun = _subject(site)
    body = (_works(group.items, LISTING_HEIGHT) if group.items
            else f'<p class="empty-note">{escape(group.empty)}</p>' if group.empty else "")
    return (f'<section class="room listed"{anchor} aria-label="{escape(group.name)}">'
            f'<div class="room-head"><h2 class="display">{escape(group.name)}</h2>'
            f"<span>{count(total, noun, _plural(noun))}</span></div>{body}</section>")


def _total(group: Group) -> int:
    return group.total if group.total is not None else len(group.items)


def _works(items: tuple[Item, ...], height: int, versions: bool = False) -> str:
    """Works side by side, each as wide as its shape at `height`; with `versions`, each
    says how many versions it has."""
    return (f'<div class="works" style="--h: {height}px">'
            f'{"".join(_work_figure(item, height, versions) for item in items)}</div>')


def _work_figure(item: Item, height: int, versions: bool) -> str:
    ratio = item.picture.ratio if item.picture else 0.8
    if item.picture is not None:
        width = round(ratio * height)
        shown = picture_html(item.picture, sizes=f"(max-width: 700px) 100vw, {width}px")
        label = ""
    else:
        shown, label = initial(item.name), f' aria-label="{escape(item.name)}"'
    detail = f'<span class="detail">{escape(item.detail)}</span>' if item.detail else ""
    more = (f'<span class="version-count">{item.versions} versions</span>'
            if versions and item.versions > 1 else "")
    return (f'<figure class="work" style="--ar: {ratio:.4f}"><a href="{escape(item.url)}"'
            f"{label}>{shown}</a><figcaption>"
            f'<span class="name">{escape(item.name)}</span>{detail}{more}</figcaption></figure>')


# A work's page


def _work(site: Site, viewer: Viewer) -> str:
    picture = viewer.picture
    if picture is not None:
        shape = "tall" if picture.ratio < 1 else "wide"
        piece = (f'<figure class="piece" style="--ar: {picture.ratio:.4f}">'
                 f'{picture_html(picture, small=False, lazy=False)}</figure>')
    else:
        shape, piece = "wide", f'<p class="empty-note piece">{escape(viewer.empty)}</p>'
    out = [f'<article class="work-page {shape}">{piece}{_label(site, viewer)}'
           f"{_essay(viewer)}</article>"]
    others = tuple(item for item in viewer.versions if not item.current)
    if others:
        out.append(f'<section class="others" aria-label="Other versions">'
                   f'<h2 class="kicker">Other versions <span>· {len(others)}</span></h2>'
                   f"{_works(others, VERSION_HEIGHT)}</section>")
    if viewer.live:
        out.append(f'<div class="live">{viewer.live}</div>')
    out.append(_walk(site, viewer))
    return "".join(out)


def _label(site: Site, viewer: Viewer) -> str:
    """The wall label: the version, the title, the sidecar's title and its fields."""
    kicker = [escape(viewer.version)] if viewer.version else []
    if viewer.picture is not None and viewer.picture.favorite:
        kicker.append(f'{icon("star", 13, css="star", filled=True)}'
                      '<span class="favorite-mark">Favorite</span>')
    out = [f'<p class="kicker">{"".join(kicker)}</p>' if kicker else "",
           f'<h1 class="display">{escape(viewer.title)}</h1>']
    if viewer.subtitle:
        out.append(f'<p class="essay-line">{escape(viewer.subtitle)}</p>')
    rows = []
    if viewer.walk is not None:
        rows.append((site.group.capitalize(),
                     f'<a href="{escape(viewer.walk.up.url)}">'
                     f"{escape(viewer.walk.up.label)}</a>"))
    rows.extend((name, escape(value)) for name, value in viewer.info)
    out.append(_facts(tuple(rows)))
    full = (f'<a class="go" href="{escape(viewer.picture.full)}">Full size</a>'
            if viewer.picture is not None else "")
    if viewer.actions or full:
        out.append(f'<div class="label-actions">{viewer.actions}{full}</div>')
    return f'<div class="label">{"".join(out)}</div>'


def _facts(rows: tuple[tuple[str, str], ...]) -> str:
    """A list of facts: each name, and its value as HTML."""
    if not rows:
        return ""
    return ('<dl class="facts">'
            + "".join(f"<dt>{escape(name)}</dt><dd>{value}</dd>" for name, value in rows)
            + "</dl>")


def _essay(viewer: Viewer) -> str:
    """The profile if there is one, with the prompt and the sidecar's other sections
    behind disclosures; or else the prompt, with those sections after it; then the whole
    sidecar."""
    out = []
    if viewer.profile is not None:
        out.append(f'<h2 class="kicker">{escape(viewer.profile_title)}</h2>'
                   f'<div class="prose">{text(viewer.profile)}</div>')
        if viewer.prompt is not None:
            out.append(disclosure("The prompt", viewer.prompt.lead + viewer.prompt.rest))
        out.extend(disclosure(name, html) for name, html in viewer.sections)
    else:
        if viewer.prompt is not None:
            out.append(f'<h2 class="kicker">The prompt</h2>'
                       f'<div class="prose">{text(viewer.prompt)}</div>')
        out.extend(f'<h2 class="kicker">{escape(name)}</h2><div class="prose">{html}</div>'
                   for name, html in viewer.sections)
    if viewer.sidecar:
        out.append(disclosure("The whole sidecar", viewer.sidecar))
    return f'<div class="essay">{"".join(out)}</div>' if out else ""


def _walk(site: Site, viewer: Viewer) -> str:
    """Previous and next works, and the way back to their group."""
    walk = viewer.walk
    if walk is None:
        return ""
    noun = _subject(site)
    stops = [("previous", f"Previous {noun}", walk.previous),
             ("up", f"Back to the {site.group}", walk.up),
             ("next", f"Next {noun}", walk.next)]
    links = "".join(
        f'<a class="{css}" href="{escape(link.url)}"><span class="kicker">{escape(label)}'
        f'</span><span class="display">{escape(link.label)}</span></a>'
        if link is not None else f'<span class="{css}"></span>'
        for css, label, link in stops)
    return f'<nav class="walk" aria-label="More {_plural(noun)}">{links}</nav>'

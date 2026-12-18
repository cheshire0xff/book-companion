"""Cinema: a streaming service's look, dark until the viewer chooses light, in each
picture's own colors.

A home page opens on a hero: the featured work (the newest image, or the series read last)
over a blurred copy of its own picture, so the glow matches any picture. Then a shelf per
group (a collection, or a series): a row of up to SHELF cards that scrolls sideways, with
a link to the rest. A collection's or series' page opens over one of its pictures (the
newest wide one, sharp; when none is wide, the newest, as a glow), then shows every card,
section by section. A subject's or entry's page shows the picture over its own glow with
its title and details, then its versions, its profile and prompt, and the works near it.

Cards keep their picture's shape at the shelf's height, so nothing is cropped. The glows
load the thumbnail, the smallest copy, and the blur hides that it is small.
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
    plural,
    text,
)
from image_catalog.view.model import (
    Featured,
    Group,
    Index,
    Item,
    Link,
    Listing,
    Page,
    Picture,
    Site,
    Stream,
    Viewer,
)
from image_catalog.view.parts import count, picture_html

SHELF = 20  # how many cards a shelf on a home page shows, at most
HOME_HEIGHT = 260  # pixels: how tall the cards on a home page's shelves are
LISTING_HEIGHT = 220  # on a collection's or series' page, and every image's
NEARBY_HEIGHT = 180  # the works near the one a page shows
POSTER_WIDTH = 440  # the featured picture's width, at most


def render(page: Page, chrome: Chrome) -> str:
    content = page.content
    if isinstance(content, Index):
        main = _index(page, content)
    elif isinstance(content, Listing):
        main = _listing(page.site, content)
    elif isinstance(content, Viewer):
        main = _work(content)
    else:
        main = crumbs(page.crumbs) + f'<div class="prose-page">{content.body}</div>'
    return (f'<div class="site" id="top">{header(page, chrome, chips=False, logo=False)}'
            f"<main>{main}</main>{footer(page)}</div>")


def _glow(picture: Picture | None, sharp: bool = False) -> str:
    """The picture behind a hero, blurred into a glow or, `sharp`, as a backdrop, under a
    scrim that keeps the text over it readable. It reaches up behind the header."""
    if picture is None:
        return ""
    css = "backdrop" if sharp else "glow"
    return (f'<div class="{css}" aria-hidden="true">'
            f'<img src="{escape(picture.thumb if not sharp else picture.full)}" alt=""></div>')


def _poster(picture: Picture | None, name: str, url: str = "", caption: str = "",
            small: bool = True) -> str:
    """A picture large, over a halo of its own colors; its first letter if there is none."""
    if picture is not None:
        shown = picture_html(picture, sizes=f"(max-width: 700px) 100vw, {POSTER_WIDTH}px",
                             small=small, lazy=False)
        halo = (f'<img class="halo" src="{escape(picture.thumb)}" alt="" '
                'aria-hidden="true">')
        ratio = picture.ratio
    else:
        shown, halo, ratio = initial(name), "", 0.8
    inner = f'<a href="{escape(url)}">{shown}</a>' if url else shown
    below = f"<figcaption>{escape(caption)}</figcaption>" if caption else ""
    return (f'<figure class="poster" style="--ar: {ratio:.4f}"><div class="frame">{halo}'
            f"{inner}</div>{below}</figure>")


def _meta(info: tuple[tuple[str, str], ...]) -> str:
    """Facts as small pills: each name, then its value."""
    if not info:
        return ""
    return ('<dl class="meta">' + "".join(
        f"<div><dt>{escape(name)}</dt><dd>{escape(value)}</dd></div>" for name, value in info)
        + "</dl>")


# Home pages


def _index(page: Page, index: Index) -> str:
    if index.featured is not None:
        out = [f'<h1 class="sr-only">{escape(page.title)}</h1>', _featured(index.featured)]
    else:
        lead = f'<p class="lead">{escape(index.lead)}</p>' if index.lead else ""
        out = [f'<div class="masthead"><h1 class="display">{escape(index.title)}</h1>'
               f"{lead}</div>"]
    if index.empty and not index.groups:
        out.append(f'<p class="empty-note">{escape(index.empty)}</p>')
    out.extend(_shelf(group) for group in index.groups)
    if index.blocks:
        out.append(f'<div class="blocks">{"".join(index.blocks)}</div>')
    return "".join(out)


def _featured(featured: Featured) -> str:
    url = escape(featured.url)
    line = f'<p class="lead">{escape(featured.text)}</p>' if featured.text else ""
    return (f'<section class="hero home" aria-label="{escape(featured.eyebrow)}">'
            f'{_glow(featured.picture)}<div class="hero-text">'
            f'<p class="kicker">{escape(featured.eyebrow)}</p>'
            f'<h2 class="display">{escape(featured.title)}</h2>{line}{_meta(featured.info)}'
            f'<p class="actions"><a class="button primary" href="{url}">'
            f'{escape(featured.action)}{icon("right", 18)}</a></p></div>'
            f"{_poster(featured.picture, featured.title, featured.url, featured.caption)}"
            "</section>")


def _shelf(group: Group) -> str:
    """A group on a home page: its name and facts, a link to all of it, and a row of its
    first cards."""
    name = escape(group.name)
    anchor = f' id="{escape(group.anchor)}"' if group.anchor else ""
    title = f'<a href="{escape(group.url)}">{name}</a>' if group.url else name
    byline = f'<span class="byline">{escape(group.byline)}</span>' if group.byline else ""
    facts = f'<p class="facts">{escape(" · ".join(group.facts))}</p>' if group.facts else ""
    label = group.more.label if group.more is not None else "See all"
    see = (f'<a class="see-all" href="{escape(group.url)}">{escape(label)}'
           f'{icon("right", 16)}</a>' if group.url else "")
    if group.items:
        body = _reel(group.items[:SHELF], HOME_HEIGHT, versions=True)
    else:
        body = f'<p class="empty-note">{escape(group.empty)}</p>' if group.empty else ""
    return (f'<section class="shelf"{anchor} aria-label="{name}"><div class="shelf-head">'
            f'<div><h2 class="display">{title}</h2>{byline}{facts}</div>{see}</div>{body}'
            "</section>")


def _reel(items: tuple[Item, ...], height: int, wrap: bool = False,
          versions: bool = False) -> str:
    """Cards side by side, each as wide as its shape at `height`: one row that scrolls
    sideways, or with `wrap`, rows that hold them all."""
    css = "reel wrap" if wrap else "reel"
    cards = "".join(_card(item, height, versions) for item in items)
    return f'<div class="{css}" style="--h: {height}px">{cards}</div>'


def _card(item: Item, height: int, versions: bool) -> str:
    """A card: the picture at the reel's height, its name and its detail; with `versions`,
    how many versions it has."""
    if item.picture is not None:
        ratio = item.picture.ratio
        shown = picture_html(item.picture, sizes=f"{round(ratio * height)}px")
    else:
        ratio, shown = 0.8, initial(item.name)
    label = f' aria-label="{escape(item.name)}"' if item.picture is None else ""
    current = ' aria-current="page"' if item.current else ""
    detail = f'<span class="detail">{escape(item.detail)}</span>' if item.detail else ""
    more = (f'<span class="version-count">{item.versions} versions</span>'
            if versions and item.versions > 1 else "")
    return (f'<a class="still" href="{escape(item.url)}" style="--ar: {ratio:.4f}"{label}'
            f'{current}><span class="shot">{shown}</span>'
            f'<span class="name">{escape(item.name)}</span>{detail}{more}</a>')


# Collections, series and every image


def _listing(site: Site, listing: Listing) -> str:
    kicker = f'<p class="kicker">{escape(listing.eyebrow)}</p>' if listing.eyebrow else ""
    byline = f'<p class="lead">{escape(listing.byline)}</p>' if listing.byline else ""
    anchored = [group for group in listing.groups if group.anchor]
    jump = ""
    if len(anchored) > 1:
        jump = ('<nav class="jump" aria-label="Sections">' + "".join(
            f'<a class="button" href="#{escape(group.anchor or "")}">{escape(group.name)} '
            f"<span>{_total(group)}</span></a>" for group in anchored) + "</nav>")
    of = _backdrop_of(listing.backdrop_of) if listing.backdrop is not None else ""
    css = "hero listing" + (" pictured" if listing.backdrop is not None else "")
    sharp = listing.backdrop is not None and listing.backdrop.ratio > 1  # a tall one, blurred
    out = [f'<section class="{css}" aria-label="{escape(listing.title)}">'
           f"{_glow(listing.backdrop, sharp)}<div class=\"hero-text\">{kicker}"
           f'<h1 class="display">{escape(listing.title)}</h1>{byline}{jump}{of}</div>'
           "</section>"]
    if listing.description:
        out.append(f'<div class="description prose">{listing.description}</div>')
    if listing.blocks:
        out.append(f'<div class="blocks">{"".join(listing.blocks)}</div>')
    if listing.stream is not None:
        out.append(_stream(listing.stream))
    if len(listing.groups) == 1 and not listing.groups[0].anchor:
        out.append(_only(listing.groups[0]))  # the hero already names it
    else:
        out.extend(_section(site, group) for group in listing.groups)
    if listing.empty and not listing.groups and listing.stream is None:
        out.append(f'<p class="empty-note">{escape(listing.empty)}</p>')
    return "".join(out)


def _backdrop_of(link: Link | None) -> str:
    """Whose picture is behind the title, linking to it."""
    if link is None:
        return ""
    return (f'<p class="backdrop-of">Backdrop: <a href="{escape(link.url)}">'
            f"{escape(link.label)}</a></p>")


def _stream(stream: Stream) -> str:
    if not stream.items:
        return ""
    return (f'<section class="shelf listed" aria-label="Images">'
            f"{_reel(stream.items, LISTING_HEIGHT, wrap=True)}</section>")


def _only(group: Group) -> str:
    """A listing's only section: all its cards, under the listing's own title."""
    body = (_reel(group.items, LISTING_HEIGHT, wrap=True) if group.items
            else f'<p class="empty-note">{escape(group.empty)}</p>' if group.empty else "")
    return f'<section class="shelf listed" aria-label="{escape(group.name)}">{body}</section>'


def _section(site: Site, group: Group) -> str:
    """A section of a listing: its name and how many cards, then all of them."""
    anchor = f' id="{escape(group.anchor)}"' if group.anchor else ""
    total = count(_total(group), site.subject, plural(site.subject))
    body = (_reel(group.items, LISTING_HEIGHT, wrap=True) if group.items
            else f'<p class="empty-note">{escape(group.empty)}</p>' if group.empty else "")
    return (f'<section class="shelf listed"{anchor} aria-label="{escape(group.name)}">'
            f'<div class="shelf-head"><div><h2 class="display">{escape(group.name)}</h2>'
            f'<p class="facts">{escape(total)}</p></div></div>{body}</section>')


def _total(group: Group) -> int:
    return group.total if group.total is not None else len(group.items)


# A work's page


def _work(viewer: Viewer) -> str:
    picture = viewer.picture
    if picture is not None:
        shape = "tall" if picture.ratio < 1 else "wide"
        piece = _poster(picture, viewer.title, small=False)
    else:
        shape, piece = "wide", f'<p class="empty-note">{escape(viewer.empty)}</p>'
    out = [f'<section class="hero work {shape}" aria-label="{escape(viewer.title)}">'
           f"{_glow(picture)}{piece}{_title(viewer)}</section>"]
    if len(viewer.versions) > 1:
        # Every version's box has the shape of the one shown, which the others mostly share
        shown = picture.ratio if picture is not None else 0.8
        out.append(f'<section class="takes" aria-label="Versions" style="--ar: {shown:.4f}">'
                   f'<h2 class="display">{count(len(viewer.versions), "version")}</h2>'
                   f'<div class="take-grid">{"".join(map(_take, viewer.versions))}</div>'
                   "</section>")
    if viewer.profile is not None:
        out.append(f'<section class="panel-text" aria-label="{escape(viewer.profile_title)}">'
                   f'<h2 class="display">{escape(viewer.profile_title)}</h2>'
                   f'<div class="prose lead-text">{text(viewer.profile)}</div></section>')
    out.append(_prompt(viewer))
    if viewer.live:
        out.append(f'<div class="live">{viewer.live}</div>')
    nearby = tuple(item for item in viewer.neighbours if not item.current)
    if nearby:
        label = escape(viewer.neighbours_label)
        out.append(f'<section class="shelf nearby" aria-label="{label}">'
                   f'<h2 class="display">{label}</h2>{_reel(nearby, NEARBY_HEIGHT)}</section>')
    return "".join(out)


def _title(viewer: Viewer) -> str:
    """The work's name, where it is, its details as pills, and the ways on."""
    pills = []
    if viewer.version or (viewer.picture is not None and viewer.picture.favorite):
        favorite = viewer.picture is not None and viewer.picture.favorite
        star = icon("star", 13, css="star", filled=True) if favorite else ""
        said = " · ".join(part for part in (viewer.version, "favorite" if favorite else "")
                          if part)
        pills.append(f'<p class="version-pill{" favorite" if favorite else ""}">{star}'
                     f"{escape(said)}</p>")
    walk = viewer.walk
    steps = []
    if walk is not None:
        for css, name, link in (("previous", "Previous", walk.previous),
                                ("next", "Next", walk.next)):
            if link is not None:
                steps.append(f'<a class="round {css}" href="{escape(link.url)}" '
                             f'aria-label="{name}: {escape(link.label)}">'
                             f'{icon("left" if css == "previous" else "right", 18)}</a>')
    full = (f'<a class="button primary" href="{escape(viewer.picture.full)}">'
            f'{icon("expand", 16)}Full size</a>' if viewer.picture is not None else "")
    subtitle = f'<p class="lead">{escape(viewer.subtitle)}</p>' if viewer.subtitle else ""
    return (f'<div class="hero-text"><a class="kicker" href="{escape(viewer.eyebrow.url)}">'
            f"{escape(viewer.eyebrow.label)}</a>"
            f'<h1 class="display">{escape(viewer.title)}</h1>{subtitle}{"".join(pills)}'
            f"{_meta(viewer.info)}"
            f'<div class="actions">{"".join(steps)}{viewer.actions}{full}</div></div>')


def _take(item: Item) -> str:
    """A version in a box of one shape, over a blur of its own colors, so none is cropped."""
    if item.picture is not None:
        fill = (f'<img class="fill" src="{escape(item.picture.thumb)}" alt="" '
                'aria-hidden="true">')
        shown = fill + picture_html(item.picture, sizes="(max-width: 700px) 50vw, 260px")
    else:
        shown = initial(item.name)
    current = ' aria-current="page"' if item.current else ""
    star = ('<span class="favorite-mark">' + icon("star", 14, css="star", filled=True)
            + "Favorite</span>" if item.picture is not None and item.picture.favorite else "")
    detail = f'<span class="detail">{escape(item.detail)}</span>' if item.detail else ""
    return (f'<a class="take" href="{escape(item.url)}"{current}><span class="box">{shown}'
            f'</span><span class="name">{escape(item.name)}{star}</span>{detail}</a>')


def _prompt(viewer: Viewer) -> str:
    """The prompt, then the sidecar's other sections in columns (closed, when the profile
    came first), and the whole sidecar."""
    if viewer.prompt is None and not viewer.sections and not viewer.sidecar:
        return ""
    out = []
    if viewer.prompt is not None:
        out.append(f'<h2 class="display">Prompt</h2>'
                   f'<div class="prose lead-text">{text(viewer.prompt)}</div>')
    if viewer.profile is not None:
        out.extend(disclosure(name, html) for name, html in viewer.sections)
    elif viewer.sections:
        out.append('<div class="sections">' + "".join(
            f'<div class="part"><h3 class="kicker">{escape(name)}</h3>'
            f'<div class="prose">{html}</div></div>' for name, html in viewer.sections)
            + "</div>")
    if viewer.sidecar:
        out.append(disclosure("The whole sidecar", viewer.sidecar))
    return f'<section class="panel-text" aria-label="Prompt">{"".join(out)}</section>'

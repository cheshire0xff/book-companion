"""Contact sheet: a dense working view for managing and checking a catalogue.

A sidebar holds the tree of every group and its subjects (a series' categories and their
entries), folded except where the page is; in the live viewer, the Check list of what
needs a look; and the layout switch and the palette menu. Beside it, a toolbar names the
page and holds its controls, and under it are the frames: each image or subject whole in
a square mat, with its file's details or its counts under it.

The toolbar's controls are radio buttons that the stylesheet reads with :has(), so they
work in an export too, with no script: Frames or Table, the frames' size (S, M or L), and
on a listing which subjects to show (All, No favorite, With rejected). They aren't
remembered between pages.

A subject's or entry's page, and each of its images' pages, lists every version with its
details, its prompt and, in the live viewer, its favorite button; the shown one is marked.
"""

from __future__ import annotations

from html import escape

from image_catalog.view.icons import icon
from image_catalog.view.layouts import Chrome
from image_catalog.view.layouts.common import (
    CURRENT,
    HOME,
    brand,
    crumbs,
    footer,
    initial,
    plural,
    text,
)
from image_catalog.view.model import (
    Count,
    Group,
    Index,
    Item,
    Listing,
    Page,
    Picture,
    Site,
    Version,
    Viewer,
)
from image_catalog.view.parts import count, picture_html, shape, size_label

FRAME_SIZES = "(max-width: 700px) 50vw, 380px"  # how wide a frame's picture is at most (L)
TABLE_THUMB = 48  # pixels: how tall a table row's picture is


def render(page: Page, chrome: Chrome) -> str:
    content = page.content
    if isinstance(content, Index):
        main = _index(page, content)
    elif isinstance(content, Listing):
        main = _listing(page, content)
    elif isinstance(content, Viewer):
        main = _viewer(page, content)
    else:
        main = (f'<div class="toolbar">{_back(page)}{crumbs(page.crumbs)}</div>'
                f'<div class="body"><div class="prose-page">{content.body}</div></div>')
    return (f'<div class="sheet" id="top">{_side(page, chrome)}'
            f"<main>{main}{footer(page)}</main></div>")


# The sidebar: the tree, the Check list, the layout switch and the palette menu


def _side(page: Page, chrome: Chrome) -> str:
    site = page.site
    home = page.current == HOME and page.subject is None
    out = [f'<div class="tree-head">{brand(page)}'
           f'<span class="n">{escape(site.summary)}</span></div>',
           f'<a class="row" href="{HOME}"{CURRENT if home else ""}>'
           f'<span class="label">{escape(site.home)}</span><span class="n">{site.total}</span></a>']
    if site.groups:
        out.append(f'<h2 class="tree-label">{escape(site.menu)}</h2>')
        out.extend(_branch(group, page, 0) for group in site.groups)
    return (f'<div class="side"><nav class="tree" aria-label="{escape(site.brand)}">'
            f'{"".join(out)}</nav>{_checks(site)}<div class="tree-foot">'
            f'<h2 class="tree-label">Layout</h2>{chrome.switch}{chrome.palette}</div></div>')


def _branch(node: Count, page: Page, depth: int) -> str:
    """A group and what it holds, open if the page is in it; a leaf is a link."""
    indent = f' style="--depth: {depth}"'
    quiet = " quiet" if node.count == 0 else ""
    label = (f'<span class="label">{escape(node.label)}</span>'
             f'<span class="n">{node.count}</span>')
    if not node.children:
        here = node.url == page.subject or (page.subject is None and node.url == page.current)
        return (f'<a class="row{quiet}" href="{escape(node.url)}"{indent}'
                f'{CURRENT if here else ""}>{label}</a>')
    opened = " open" if _holds(node, {page.current, page.subject}) else ""
    here = page.subject is None and node.url == page.current
    overview = (f'<a class="row" href="{escape(node.url)}" style="--depth: {depth + 1}"'
                f'{CURRENT if here else ""}><span class="label">Overview</span></a>')
    children = "".join(_branch(child, page, depth + 1) for child in node.children)
    return (f'<details class="branch"{opened}><summary class="row{quiet}"{indent}>'
            f'{icon("right", 14, css="chev")}{label}</summary>{overview}{children}</details>')


def _holds(node: Count, here: set[str | None]) -> bool:
    return node.url in here or any(_holds(child, here) for child in node.children)


def _checks(site: Site) -> str:
    """The live viewer's Check list: what needs a look, each folded."""
    if not site.checks:
        return ""
    out = []
    for check in site.checks:
        badge = f'<span class="badge{"" if check.count else " quiet"}">{check.count}</span>'
        label = f'<span class="label">{escape(check.label)}</span>'
        if not check.items:
            out.append(f'<p class="row quiet">{label}{badge}</p>')
            continue
        flags = "".join(f'<a class="row" href="{escape(flag.url)}" style="--depth: 1">'
                        f'<span class="label">{escape(flag.name)}'
                        f'<span class="said">{escape(flag.said)}</span></span></a>'
                        for flag in check.items)
        out.append(f'<details class="branch"><summary class="row">'
                   f'{icon("right", 14, css="chev")}{label}{badge}</summary>{flags}</details>')
    return (f'<section class="checks" aria-label="Check"><h2 class="tree-label">Check</h2>'
            f'{"".join(out)}</section>')


# The toolbar


def _toolbar(title: str, number: int | None = None, back: str = "", meta: str = "",
             controls: str = "", end: str = "") -> str:
    shown = f' <span class="n">{number}</span>' if number is not None else ""
    said = f'<span class="meta">{escape(meta)}</span>' if meta else ""
    return (f'<div class="toolbar">{back}<h1>{escape(title)}{shown}</h1>{said}{controls}'
            f"{end}</div>")


def _back(page: Page) -> str:
    """A button back to the page this one is in, from its crumbs."""
    for crumb in reversed(page.crumbs[:-1]):
        if crumb.url is not None:
            return (f'<a class="square" href="{escape(crumb.url)}" '
                    f'aria-label="Back to {escape(crumb.label)}">{icon("back")}</a>')
    return ""


def _choice(name: str, legend: str, options: tuple[tuple[str, str], ...],
            checked: str) -> str:
    """Radio buttons drawn as a row of buttons; the stylesheet reads which is checked.
    Each option is its value and its label (HTML)."""
    inputs = "".join(
        f'<input type="radio" name="{name}" id="{name}-{value}" value="{value}"'
        f'{" checked" if value == checked else ""}><label for="{name}-{value}">{label}</label>'
        for value, label in options)
    return (f'<fieldset class="choice"><legend class="sr-only">{escape(legend)}</legend>'
            f"{inputs}</fieldset>")


def _view_choice(checked: str) -> str:
    return _choice("view", "View", (("frames", "Frames"), ("table", "Table")), checked)


def _size_choice(checked: str) -> str:
    return _choice("size", "Frame size", (("s", "S"), ("m", "M"), ("l", "L")), checked)


def _show_choice(site: Site, items: list[Item]) -> str:
    """Which subjects the frames show: all, those without a favorite, or (when the viewer
    shows them) those with rejected images; each with how many there are."""
    options = [("all", f'All <span class="n">{len(items)}</span>'),
               ("unchosen", f'No favorite <span class="n">'
                            f"{sum(map(_unchosen, items))}</span>")]
    if site.rejected:
        options.append(("rejected", f'With rejected <span class="n">'
                                    f"{sum(item.rejected > 0 for item in items)}</span>"))
    return _choice("show", "Show", tuple(options), "all")


def _needs(site: Site) -> str:
    """The live viewer's bar of what needs a look, each subject once with its reasons; a
    check that only adds, such as rejected images, adds to a subject already there."""
    found: dict[str, tuple[str, list[str]]] = {}
    for check in sorted(site.checks, key=lambda check: check.adds):
        for flag in check.items:
            if not check.adds:
                found.setdefault(flag.url, (flag.name, []))
            if flag.url in found:
                found[flag.url][1].append(flag.said)
    if not found:
        return ""
    flags = "".join(f'<a class="flag" href="{escape(url)}">{escape(name)}: '
                    f'{escape(", ".join(said))}</a>' for url, (name, said) in found.items())
    return (f'<section class="needs" aria-label="Needs a look"><h2>Needs a look</h2>'
            f"{flags}</section>")


# Home pages


def _index(page: Page, index: Index) -> str:
    site = page.site
    out = []
    if index.stream is not None:  # the newest images, then all of them on another page
        items = list(index.stream.items)
        newest = max((item.made for item in items if item.made is not None), default=None)
        meta = " · ".join(([f"newest prepared {newest.isoformat()}"] if newest else [])
                          + [count(len(items), "frame")])
        out.append(_toolbar(index.title, index.stream.total, meta=meta,
                            controls=_view_choice("frames") + _size_choice("m")))
        out.append(_needs(site))
        body = [_frames(items, numbered=True), _table(site, items, numbered=True)]
        if index.stream.more is not None:
            body.append(f'<p class="see-all"><a class="button" href="'
                        f'{escape(index.stream.more.url)}">{escape(index.stream.more.label)}'
                        f'{icon("right", 16)}</a></p>')
        if not items and index.empty:
            body = [f'<p class="empty-note">{escape(index.empty)}</p>']
    else:  # a table of the groups, or their pictured subjects by group
        out.append(_toolbar(index.title, len(index.groups),
                            controls=_view_choice("table") + _size_choice("s")))
        out.append(_needs(site))
        body = [_groups_table(site, index.groups),
                *(_group(site, group, heading=True) for group in index.groups)]
        if not index.groups and index.empty:
            body = [f'<p class="empty-note">{escape(index.empty)}</p>']
    body.extend(index.blocks)
    out.append(f'<div class="body">{"".join(body)}</div>')
    return "".join(out)


def _groups_table(site: Site, groups: tuple[Group, ...]) -> str:
    """Every group as a row, its facts as columns; a column of counts is right-aligned."""
    named = [group for group in groups if group.columns]
    if not named:
        return ""
    names = [name for name, _ in named[0].columns]
    numeric = [all(group.columns[place][1].isdigit() for group in named)
               for place in range(len(names))]
    align = [' class="num"' if number else "" for number in numeric]
    head = "".join(f'<th scope="col"{css}>{escape(name)}</th>'
                   for name, css in zip(names, align, strict=True))
    rows = []
    for group in named:
        title = (f'<a href="{escape(group.url)}">{escape(group.name)}</a>' if group.url
                 else escape(group.name))
        byline = f'<span class="byline">{escape(group.byline)}</span>' if group.byline else ""
        cells = "".join(f"<td{css}>{escape(value)}</td>"
                        for (_, value), css in zip(group.columns, align, strict=True))
        rows.append(f'<tr><th scope="row">{title}{byline}</th>{cells}</tr>')
    return (f'<div class="table-wrap"><table class="list"><thead><tr>'
            f'<th scope="col">{escape(site.group.capitalize())}</th>{head}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


# Listings: a collection, a series, every image


def _listing(page: Page, listing: Listing) -> str:
    site = page.site
    subjects = [item for group in listing.groups for item in group.items]
    controls = _view_choice("frames")
    if subjects:
        controls += _show_choice(site, subjects)
    controls += _size_choice("s" if subjects else "m")
    meta = " · ".join(part for part in (listing.eyebrow, listing.byline) if part)
    out = [_toolbar(listing.title, back=_back(page), meta=meta, controls=controls)]
    body = []
    if listing.description:
        body.append(f'<details class="fold description"><summary>{icon("right", 14, css="chev")}'
                    f'Description</summary><div class="prose">{listing.description}</div>'
                    "</details>")
    if listing.blocks:
        body.append(f'<div class="blocks">{"".join(listing.blocks)}</div>')
    if listing.stream is not None:
        items = list(listing.stream.items)
        body.append(_frames(items, numbered=True) + _table(site, items, numbered=True))
    only = len(listing.groups) == 1 and not listing.groups[0].anchor
    body.extend(_group(site, group, heading=not only, table=True) for group in listing.groups)
    if subjects:
        body.append(_key(site))
    if listing.empty and not listing.groups and listing.stream is None:
        body.append(f'<p class="empty-note">{escape(listing.empty)}</p>')
    out.append(f'<div class="body">{"".join(body)}</div>')
    return "".join(out)


def _group(site: Site, group: Group, heading: bool, table: bool = False) -> str:
    """A group's subjects as frames (and with `table`, as rows), under its name and counts."""
    anchor = f' id="{escape(group.anchor)}"' if group.anchor else ""
    head = ""
    if heading:
        name = escape(group.name)
        title = f'<a href="{escape(group.url)}">{name}</a>' if group.url else name
        total = group.total if group.total is not None else len(group.items)
        counts = [count(total, site.subject, plural(site.subject)),
                  count(sum(item.versions for item in group.items), site.image)]
        rejected = sum(item.rejected for item in group.items)
        if rejected:
            counts.append(f"{rejected} rejected")
        head = (f'<h2 class="group-head">{title} <span class="n">'
                f'{escape(" · ".join(counts))}</span></h2>')
    if group.items:
        body = _frames(list(group.items)) + (_table(site, list(group.items)) if table else "")
    else:
        body = f'<p class="empty-note">{escape(group.empty)}</p>' if group.empty else ""
    css = "group" if table else "group frames-only"  # Table shows the groups' own table
    return (f'<section class="{css}"{anchor} aria-label="{escape(group.name)}">{head}'
            f"{body}</section>")


def _key(site: Site) -> str:
    """What the frames' marks mean; rejected images only when the viewer shows them."""
    images = plural(site.image)
    rejected = f'<span>{icon("close", 13)}rejected</span>' if site.rejected else ""
    return ('<p class="key"><span>Key</span>'
            f'<span>{icon("gallery", 13)}{images}</span>{rejected}'
            f'<span>{icon("star", 13, css="star", filled=True)}favorite chosen</span>'
            f'<span>{icon("star", 13, css="star")}several {images}, no favorite</span></p>')


# Frames and tables


def _unchosen(item: Item) -> bool:
    return item.versions > 1 and not item.chosen


def _states(item: Item) -> str:
    return (" unchosen" if _unchosen(item) else "") + (" has-rejected" if item.rejected else "")


def _frames(items: list[Item], numbered: bool = False) -> str:
    """The items as frames; `numbered` for a stream of images, with each file's details."""
    frames = "".join(_shot(item, number) if numbered else _frame(item)
                     for number, item in enumerate(items, start=1))
    return f'<div class="frames">{frames}</div>'


def _mat(item: Item) -> str:
    shown = (picture_html(item.picture, sizes=FRAME_SIZES) if item.picture is not None
             else initial(item.name))
    return f'<span class="mat">{shown}</span>'


def _facts(picture: Picture | None) -> str:
    """A picture's shape, pixels and file size, such as "2:3 · 1024×1536 · 246 KB"."""
    if picture is None:
        return ""
    said = []
    if picture.width and picture.height:
        said += [shape(picture.width, picture.height), f"{picture.width}×{picture.height}"]
    if picture.file_size is not None:
        said.append(size_label(picture.file_size))
    return " · ".join(said)


def _shot(item: Item, number: int) -> str:
    """An image: its number and file, its details, and its subject, with what it lacks."""
    picture = item.picture
    filename = picture.filename if picture is not None else ""
    star = (icon("star", 12, label="Favorite", css="star", filled=True)
            if picture is not None and picture.favorite else "")
    lacks = (["no favorite"] if _unchosen(item) else []) + (
        [f"{item.rejected} rejected"] if item.rejected else [])
    lack = f'<span class="lack">{escape(" · ".join(lacks))}</span>' if lacks else ""
    return (f'<a class="frame{_states(item)}" href="{escape(item.url)}">{_mat(item)}'
            f'<span class="line"><span class="no">{number:02d}</span>'
            f'<span class="file">{escape(filename)}</span>{star}</span>'
            f'<span class="line quiet">{escape(_facts(picture))}</span>'
            f'<span class="line"><span class="name">{escape(item.name)}</span>{lack}</span></a>')


def _frame(item: Item) -> str:
    """A subject: its name, how many images and rejected images it has, and its favorite."""
    rejected = (f'<span class="mark quiet">{icon("close", 12)}{item.rejected}'
                '<span class="sr-only"> rejected</span></span>' if item.rejected else "")
    if item.chosen:
        star = icon("star", 13, label="Favorite chosen", css="star", filled=True)
    elif _unchosen(item):
        star = icon("star", 13, label="No favorite", css="star")
    else:
        star = ""
    return (f'<a class="frame{_states(item)}" href="{escape(item.url)}">{_mat(item)}'
            f'<span class="name">{escape(item.name)}</span>'
            f'<span class="line marks"><span class="mark">{icon("gallery", 12)}{item.versions}'
            f'<span class="sr-only"> {"version" if item.versions == 1 else "versions"}'
            f"</span></span>{rejected}<span class=\"end\">{star}</span></span></a>")


def _table(site: Site, items: list[Item], numbered: bool = False) -> str:
    """The items as rows: each picture small, its name and detail, and its file's details;
    shown in place of the frames when the toolbar says Table."""
    head = ["#"] if numbered else []
    head += ["Picture", "Name", "File", "Shape", "Pixels", "Size", "Prepared", "Versions",
             "Favorite"]
    if site.rejected:
        head.append("Rejected")
    rows = []
    for number, item in enumerate(items, start=1):
        picture = item.picture
        thumb = (picture_html(picture, sizes=f"{TABLE_THUMB}px") if picture is not None
                 else initial(item.name))
        detail = f'<span class="byline">{escape(item.detail)}</span>' if item.detail else ""
        width, height = (picture.width, picture.height) if picture is not None else (None, None)
        cells = [f'<td class="num">{number:02d}</td>'] if numbered else []
        cells += [f'<td class="pic">{thumb}</td>',
                  f'<th scope="row"><a href="{escape(item.url)}">{escape(item.name)}</a>'
                  f"{detail}</th>",
                  f'<td class="file">{escape(picture.filename if picture else "")}</td>',
                  f"<td>{escape(shape(width, height)) if width and height else ''}</td>",
                  f'<td class="num">{f"{width}×{height}" if width and height else ""}</td>',
                  f'<td class="num">{escape(_size(picture))}</td>',
                  f"<td>{item.made.isoformat() if item.made else ''}</td>",
                  f'<td class="num">{item.versions}</td>',
                  f"<td>{_favorite(item)}</td>"]
        if site.rejected:
            cells.append(f'<td class="num">{item.rejected}</td>')
        rows.append(f'<tr class="item{_states(item)}">{"".join(cells)}</tr>')
    heads = "".join(f'<th scope="col">{escape(name)}</th>' for name in head)
    return (f'<div class="table-wrap"><table class="list"><thead><tr>{heads}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def _size(picture: Picture | None) -> str:
    if picture is None or picture.file_size is None:
        return ""
    return size_label(picture.file_size)


def _favorite(item: Item) -> str:
    if item.chosen:
        return "chosen"
    return '<span class="warn">none</span>' if _unchosen(item) else ""


# A subject's or entry's page: every version, the shown one marked


def _viewer(page: Page, viewer: Viewer) -> str:
    site = page.site
    up = viewer.walk.up if viewer.walk is not None else viewer.back
    back = (f'<a class="square" href="{escape(up.url)}" aria-label="Back to '
            f'{escape(up.label)}">{icon("back")}</a>')
    steps = []
    if viewer.walk is not None:
        for css, name, link in (("previous", "Previous", viewer.walk.previous),
                                ("next", "Next", viewer.walk.next)):
            if link is not None:
                steps.append(f'<a class="square {css}" href="{escape(link.url)}" '
                             f'aria-label="{name} {escape(site.subject)}: {escape(link.label)}">'
                             f'{icon("left" if css == "previous" else "right")}</a>')
    meta = " · ".join((viewer.eyebrow.label, count(len(viewer.versions), "version")))
    end = f'<div class="steps">{"".join(steps)}</div>' if steps else ""
    out = [_toolbar(viewer.title, back=back, meta=meta, end=end)]
    favorite = next((version for version in viewer.versions
                     if version.picture is not None and version.picture.favorite), None)
    if (len(viewer.versions) > 1 and favorite is None
            and any(version.action for version in viewer.versions)):
        out.append(f'<p class="notice">{icon("star", 15)}No favorite yet, so the newest '
                   f"{escape(site.image)} is shown first. Choose one to show it everywhere.</p>")
    if viewer.versions:
        cards = "".join(_card(version) for version in viewer.versions)
        shown = f'<div class="cards">{cards}</div>'
    else:
        shown = f'<p class="empty-note">{escape(viewer.empty)}</p>'
    out.append(f'<div class="body version-page">{shown}{_about(site, viewer, favorite)}</div>')
    return "".join(out)


def _card(version: Version) -> str:
    """A version: its label and favorite, the picture whole, its title, its details, and its
    prompt and sidecar folded."""
    picture = version.picture
    favorite = picture is not None and picture.favorite
    css = "version-card" + (" current" if version.current else "") + (
        " favorite" if favorite else "")
    current = ' aria-current="true"' if version.current else ""
    mark = version.action or (f'<span class="fav-mark">'
                              f'{icon("star", 14, css="star", filled=True)}Favorite</span>'
                              if favorite else "")
    if picture is not None:
        mat = (f'<a class="mat" href="{escape(picture.full)}" title="Open full size">'
               f'{picture_html(picture, sizes="(max-width: 700px) 100vw, 420px")}</a>')
    else:
        mat = f'<span class="mat">{initial(version.name)}</span>'
    title = f'<p class="title">{escape(version.detail)}</p>' if version.detail else ""
    rows = []
    if picture is not None:
        if picture.filename:
            rows.append(("File", picture.filename))
        if picture.width and picture.height:
            rows.append(("Pixels", f"{picture.width}×{picture.height} · "
                                   f"{shape(picture.width, picture.height)}"))
        if picture.file_size is not None:
            rows.append(("Size", size_label(picture.file_size)))
    rows.extend(version.info)
    facts = "".join(f"<dt>{escape(name)}</dt><dd>{escape(value)}</dd>" for name, value in rows)
    folds = []
    if version.prompt is not None:
        folds.append(_fold("Prompt", version.prompt.lead + version.prompt.rest))
    if version.sidecar:
        folds.append(_fold("The whole sidecar", version.sidecar))
    return (f'<article class="{css}"{current} aria-label="{escape(version.name)}">'
            f'<div class="version-card-head"><h2>{escape(version.name)}</h2>{mark}</div>'
            f'{mat}{title}<dl class="facts">{facts}</dl>{"".join(folds)}</article>')


def _fold(name: str, html: str) -> str:
    return (f'<details class="fold"><summary>{icon("right", 14, css="chev")}{escape(name)}'
            f'</summary><div class="prose">{html}</div></details>')


def _about(site: Site, viewer: Viewer, favorite: Version | None) -> str:
    """Beside the versions: the profile, the favorite, and the live viewer's parts."""
    out = []
    if viewer.profile is not None:
        out.append(f'<section class="box" aria-label="{escape(viewer.profile_title)}">'
                   f"<h2>{escape(viewer.profile_title)}</h2>"
                   f'<div class="prose">{text(viewer.profile)}</div></section>')
    if viewer.versions:
        if favorite is not None and favorite.picture is not None:
            said = (f'<p class="file">{escape(favorite.name)} · '
                    f"{escape(favorite.picture.filename)}</p>"
                    f"<p>Shown first on every page of this {escape(site.subject)}.</p>")
        else:
            said = "<p>None chosen.</p>"
        out.append(f'<section class="box" aria-label="Favorite"><h2>Favorite</h2>{said}</section>')
    if viewer.live:
        out.append(f'<section class="box live" aria-label="More">{viewer.live}</section>')
    if not out:
        return ""
    return (f'<aside class="beside" aria-label="About this {escape(site.subject)}">'
            f'{"".join(out)}</aside>')

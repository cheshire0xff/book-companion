"""The parts every layout shares: the site's header and footer, breadcrumbs, and tiles'
small pieces. Each layout styles them under its own [data-layout] in the stylesheet."""

from __future__ import annotations

from html import escape

from image_catalog.view.icons import icon
from image_catalog.view.layouts import Chrome
from image_catalog.view.model import Crumb, Page, Text

CURRENT = ' aria-current="page"'
HOME = "/"


def header(page: Page, chrome: Chrome, chips: bool = True, logo: bool = True) -> str:
    """The brand, the menu (and with `chips`, the chips) of the catalogue's groups, the
    layout switch and the palette menu."""
    shown = group_menu(page) + (group_chips(page) if chips else "")
    return (f'<header class="site-header">{brand(page, logo)}{shown}'
            f'<div class="controls">{chrome.switch}{chrome.palette}</div></header>')


def brand(page: Page, logo: bool = True) -> str:
    """The catalogue's name, linking home, after its icon with `logo`."""
    site = page.site
    shown = icon(site.icon, 22) if logo else ""
    return f'<a class="brand" href="{HOME}">{shown}<span>{escape(site.brand)}</span></a>'


def group_menu(page: Page) -> str:
    """A menu of every group, with its number of images."""
    site = page.site
    if not site.groups:
        return ""
    entries = "".join(
        f'<a href="{escape(group.url)}"{CURRENT if group.url == page.current else ""}>'
        f'{escape(group.label)} <span class="n">{group.count}</span></a>'
        for group in site.groups)
    return (f'<details class="menu"><summary class="chip">{escape(site.menu)}'
            f'{icon("down", 14)}</summary><nav aria-label="All '
            f'{escape(site.menu.lower())}">{entries}</nav></details>')


def group_chips(page: Page) -> str:
    """A chip for every image, then one for each group."""
    site = page.site
    if not site.groups:
        return ""
    return (f'<nav class="chips" aria-label="{escape(site.menu)}">'
            f'<a class="chip" href="{HOME}"{CURRENT if page.current == HOME else ""}>'
            f'All <span class="n">{site.total}</span></a>'
            + "".join(f'<a class="chip" href="{escape(group.url)}"'
                      f'{CURRENT if group.url == page.current else ""}>'
                      f'{escape(group.label)} <span class="n">{group.count}</span></a>'
                      for group in site.groups)
            + "</nav>")


def footer(page: Page) -> str:
    """The page's counts, the link to the rejected images when the viewer shows them, and
    the way back to the top."""
    summary = page.summary if page.summary is not None else page.site.summary
    shown = page.site.rejected_page
    rejected = (f'<a class="rejected-link" href="{escape(shown.url)}">{escape(shown.label)}</a>'
                if shown else "")
    return (f'<footer class="site-footer"><span>{escape(summary)}</span>{rejected}'
            f'<a href="#top">Back to top</a></footer>')


def crumbs(trail: tuple[Crumb, ...]) -> str:
    if not trail:
        return ""
    links = '<span aria-hidden="true">›</span>'.join(
        f'<a href="{escape(crumb.url)}">{escape(crumb.label)}</a>' if crumb.url
        else f'<span aria-current="page">{escape(crumb.label)}</span>'
        for crumb in trail)
    return f'<nav class="crumbs" aria-label="Breadcrumbs">{links}</nav>'


def text(shown: Text) -> str:
    """A text's lead, then the rest behind a disclosure."""
    if not shown.rest:
        return shown.lead
    return (f'{shown.lead}<details class="more"><summary>{escape(shown.more)}</summary>'
            f"{shown.rest}</details>")


def disclosure(name: str, html: str) -> str:
    """A section of text behind its name, closed."""
    return (f'<details class="section"><summary>{escape(name)}{icon("down", 16)}</summary>'
            f'<div class="prose">{html}</div></details>')


def plural(word: str) -> str:
    """A noun's plural, such as "entries" for "entry"."""
    return word[:-1] + "ies" if word.endswith("y") else word + "s"


def initial(name: str) -> str:
    """A stand-in for a missing picture: the name's first letter."""
    return f'<span class="no-picture" aria-hidden="true">{escape(name[:1])}</span>'

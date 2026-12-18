"""The parts every layout shares: the site's header and footer, breadcrumbs, and tiles'
small pieces. Each layout styles them under its own [data-layout] in the stylesheet."""

from __future__ import annotations

from html import escape

from image_catalog.view.icons import icon
from image_catalog.view.layouts import Chrome
from image_catalog.view.model import Crumb, Page

CURRENT = ' aria-current="page"'
HOME = "/"


def header(page: Page, chrome: Chrome) -> str:
    """The brand, the menu and chips of the catalogue's groups, the layout switch and the
    palette menu."""
    site = page.site
    brand = (f'<a class="brand" href="{HOME}">{icon(site.icon, 22)}'
             f"<span>{escape(site.brand)}</span></a>")
    menu = chips = ""
    if site.groups:
        entries = "".join(
            f'<a href="{escape(group.url)}"{CURRENT if group.url == page.current else ""}>'
            f'{escape(group.label)} <span class="n">{group.count}</span></a>'
            for group in site.groups)
        menu = (f'<details class="menu"><summary class="chip">{escape(site.menu)}'
                f'{icon("down", 14)}</summary><nav aria-label="All '
                f'{escape(site.menu.lower())}">{entries}</nav></details>')
        chips = (f'<nav class="chips" aria-label="{escape(site.menu)}">'
                 f'<a class="chip" href="{HOME}"{CURRENT if page.current == HOME else ""}>'
                 f'All <span class="n">{site.total}</span></a>'
                 + "".join(f'<a class="chip" href="{escape(group.url)}"'
                           f'{CURRENT if group.url == page.current else ""}>'
                           f'{escape(group.label)} <span class="n">{group.count}</span></a>'
                           for group in site.groups)
                 + "</nav>")
    return (f'<header class="site-header">{brand}{menu}{chips}'
            f'<div class="controls">{chrome.switch}{chrome.palette}</div></header>')


def footer(page: Page) -> str:
    summary = page.summary if page.summary is not None else page.site.summary
    return (f'<footer class="site-footer"><span>{escape(summary)}</span>'
            f'<a href="#top">Back to top</a></footer>')


def crumbs(trail: tuple[Crumb, ...]) -> str:
    if not trail:
        return ""
    links = '<span aria-hidden="true">›</span>'.join(
        f'<a href="{escape(crumb.url)}">{escape(crumb.label)}</a>' if crumb.url
        else f'<span aria-current="page">{escape(crumb.label)}</span>'
        for crumb in trail)
    return f'<nav class="crumbs" aria-label="Breadcrumbs">{links}</nav>'


def initial(name: str) -> str:
    """A stand-in for a missing picture: the name's first letter."""
    return f'<span class="no-picture" aria-hidden="true">{escape(name[:1])}</span>'

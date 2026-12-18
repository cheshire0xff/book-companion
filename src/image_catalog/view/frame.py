"""The frame of every page: the document's head, the chosen layout's body, and the
controls that choose the layout and the palette.

Pages describe their content in the page model (model.py); this module turns a page into
a full HTML document in the layout and palette the viewer has chosen. In the live viewer
the layout switch and the palette menu are forms that post to the server, which keeps
each choice in a cookie; a static export has no server, so its switch is links to the
same page in each layout's folder, and it has no palette menu.
"""

from __future__ import annotations

from html import escape
from urllib.parse import quote

from image_catalog.view import assets
from image_catalog.view.layouts import BUILT, Chrome, Layout, render
from image_catalog.view.model import Page
from image_catalog.view.themes import PALETTES, Palette

PALETTE_PATH = "/palette"  # the palette menu posts here (fields: palette, next)
LAYOUT_PATH = "/layout"  # the layout switch posts here (fields: layout, next)
CURRENT = ' aria-current="page"'


def document(page: Page, palette: Palette, path: str, layout: Layout = Layout.WALL,
             live: bool = True) -> str:
    """The HTML document for a page; `path` is the page's own URL path (not encoded),
    where the forms return to. A static export (`live` False) has no forms."""
    chrome = Chrome(_switch(layout, path, live), _picker(palette, path) if live else "")
    return f"""<!doctype html>
<html lang="en" data-palette="{escape(palette.key)}" data-layout="{layout.value}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(page.title)}</title>
<link rel="icon" href="{assets.url("icon.svg")}" type="image/svg+xml">
<link rel="stylesheet" href="{assets.url("style.css")}">
<style>
{palette.css(dark=layout.dark)}
</style>
</head>
<body>
{render(layout, page, chrome)}
</body>
</html>
"""


def _switch(current: Layout, path: str, live: bool) -> str:
    """The layout switch: a form in the live viewer, links to each layout's copy of the
    page in an export. It lists only the layouts that are built."""
    if live:
        options = "".join(
            f'<button type="submit" name="layout" value="{layout.value}" '
            f'aria-pressed="{"true" if layout is current else "false"}">'
            f"{escape(layout.label)}</button>"
            for layout in BUILT)
        return (f'<form class="layout-switch" method="post" action="{LAYOUT_PATH}" '
                f'aria-label="Layout"><input type="hidden" name="next" '
                f'value="{escape(path)}">{options}</form>')
    links = "".join(
        f'<a href="{escape(quote(f"/{layout.value}{path}"))}"'
        f"{CURRENT if layout is current else ''}>{escape(layout.label)}</a>"
        for layout in BUILT)
    return f'<nav class="layout-switch" aria-label="Layout">{links}</nav>'


def _picker(current: Palette, path: str) -> str:
    """A quiet text menu (a <details> disclosure, no script) listing the palettes."""
    options = "".join(
        f'<button type="submit" name="palette" value="{escape(palette.key)}" '
        f'aria-pressed="{"true" if palette.key == current.key else "false"}">'
        f"{escape(palette.name)}</button>"
        for palette in PALETTES)
    return (f'<details class="palette-menu"><summary>Palette: {escape(current.name)}</summary>'
            f'<form method="post" action="{PALETTE_PATH}" aria-label="Color palette">'
            f'<input type="hidden" name="next" value="{escape(path)}">{options}</form></details>')

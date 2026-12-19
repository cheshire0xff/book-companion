"""The layouts: four ways to show the same pages, chosen like the palettes.

Every layout renders every kind of page in the model (model.py), so every layout of a
catalogue answers the same URLs, and switching layouts keeps the page. The frame
(frame.py) puts the chosen layout's body in the document, with `data-layout` on <html>,
and the stylesheet styles each layout under that attribute.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from image_catalog.view.model import Page
from image_catalog.view.themes import Mode


class Layout(StrEnum):
    WALL = "wall"
    EXHIBITION = "exhibition"
    CINEMA = "cinema"
    SHEET = "sheet"

    @property
    def label(self) -> str:
        return _LABELS[self]

    @property
    def mode(self) -> Mode:
        """Light or dark until the viewer chooses: Cinema is dark, the others as the
        system setting says."""
        return Mode.DARK if self is Layout.CINEMA else Mode.AUTO


_LABELS = {Layout.WALL: "Wall", Layout.EXHIBITION: "Exhibition", Layout.CINEMA: "Cinema",
           Layout.SHEET: "Contact sheet"}

# The layouts that are built, in the switch's order; neither viewer nor export offers any
# other.
BUILT: tuple[Layout, ...] = (Layout.WALL, Layout.EXHIBITION, Layout.CINEMA, Layout.SHEET)
DEFAULT = Layout.WALL


def find_layout(key: str | None) -> Layout | None:
    """The built layout with this key, if there is one."""
    return next((layout for layout in BUILT if layout.value == key), None)


@dataclass(frozen=True)
class Chrome:
    """The controls the frame gives a layout to place: the layout switch and, in the live
    viewer, the palette menu (HTML; empty when there is none)."""

    switch: str
    palette: str = ""


def render(layout: Layout, page: Page, chrome: Chrome) -> str:
    """The body of the page in this layout (HTML)."""
    # Each layout imports this module's types, so they are imported here.
    from image_catalog.view.layouts import cinema, exhibition, sheet, wall

    renderers = {Layout.WALL: wall.render, Layout.EXHIBITION: exhibition.render,
                 Layout.CINEMA: cinema.render, Layout.SHEET: sheet.render}
    return renderers[layout](page, chrome)

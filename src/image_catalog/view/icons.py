"""Inline stroke icons (24-pixel grid), drawn as on the design boards.

Each is decorative (aria-hidden) unless given a label; the control around it carries the
accessible name.
"""

from __future__ import annotations

from html import escape

_PATHS = {
    "gallery": '<rect x="3" y="4" width="18" height="16" rx="2"></rect>'
               '<path d="m3 16 5-5 4 4 3-3 6 6"></path><circle cx="16" cy="9" r="1.6"></circle>',
    "library": '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"></path>'
               '<path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"></path>',
    "down": '<path d="m6 9 6 6 6-6"></path>',
    "left": '<path d="m15 18-6-6 6-6"></path>',
    "right": '<path d="m9 18 6-6-6-6"></path>',
    "back": '<path d="M19 12H5"></path><path d="m12 19-7-7 7-7"></path>',
    "close": '<path d="M18 6 6 18"></path><path d="m6 6 12 12"></path>',
    "expand": '<path d="M15 3h6v6"></path><path d="M9 21H3v-6"></path>'
              '<path d="M21 3l-7 7"></path><path d="M3 21l7-7"></path>',
    "info": '<circle cx="12" cy="12" r="9"></circle><path d="M12 16v-5"></path>'
            '<path d="M12 8h.01"></path>',
    "versions": '<rect x="7" y="7" width="14" height="14" rx="2"></rect>'
                '<path d="M3 17V5a2 2 0 0 1 2-2h12"></path>',
    "star": '<path d="m12 3 2.8 5.7 6.2.9-4.5 4.4 1.1 6.2L12 17.3l-5.6 2.9 1.1-6.2L3 9.6l6.2-.9z">'
            "</path>",
    "warning": '<path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0'
               '-3.4 0z"></path><path d="M12 9v4"></path><path d="M12 17h.01"></path>',
}

BRANDS = frozenset({"gallery", "library"})


def icon(name: str, size: int = 18, label: str | None = None, css: str = "icon",
         filled: bool = False) -> str:
    """The icon as inline SVG; with a label it is an image of its own, else decorative."""
    role = f'role="img" aria-label="{escape(label)}"' if label else 'aria-hidden="true"'
    fill = "currentColor" if filled else "none"
    return (f'<svg class="{css}" width="{size}" height="{size}" viewBox="0 0 24 24" '
            f'fill="{fill}" stroke="currentColor" stroke-width="2" stroke-linecap="round" '
            f'stroke-linejoin="round" {role}>{_PATHS[name]}</svg>')

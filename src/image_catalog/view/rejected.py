"""The pages of rejected images, which only the live viewer has, and only with --rejected:
one of every rejected image, one for each collection or series, and one for each subject
or entry. They are prose pages, which every layout shows in its own frame and fonts; the
catalogues fill them with these parts. A static export never has them.

Every value from the catalogue is HTML-escaped here, and a sidecar's Markdown is rendered
without raw HTML, as on every other page.
"""

from __future__ import annotations

from collections.abc import Sequence
from html import escape
from pathlib import Path

from image_catalog.layout import REJECTED
from image_catalog.view.icons import icon
from image_catalog.view.model import Crumb, Link
from image_catalog.view.parts import count, href, picture, picture_html, render_markdown
from image_catalog.view.scan import Image, fields, read_text

URL = f"/{REJECTED}/"  # the page of every rejected image
TITLE = "Rejected images"
CRUMB = Crumb(TITLE, URL)
CARD_SIZES = "(max-width: 700px) 50vw, 240px"  # how wide a card's picture is at most

# What sidecar reject adds to the end of a rejected image's sidecar
REJECTION = "\n## Rejection\n"
REJECTION_LABELS = {  # its fields that the page shows, and what it calls them
    "reason given by the user": "Your reason",
    "noticed by the agent": "Agent's notes",
    "skill version when rejected (the prompt may be older)": "Skill version when rejected",
}


def link(total: int) -> Link:
    """The footer's link to the page of every rejected image, with how many there are."""
    return Link(f"{TITLE} ({total})", URL)


def head(title: str, byline: str, back: Link | None = None) -> str:
    """A page's title, what it holds, and the way to the kept images' page, if there is one."""
    way = (f'<p><a class="pill" href="{escape(back.url)}">{escape(back.label)}</a></p>'
           if back else "")
    return (f'<header class="prose-head"><h1>{escape(title)}</h1>'
            f'<p class="byline">{escape(byline)}</p>{way}</header>')


def card(root: Path, folder: Path, images: Sequence[Image], name: str, detail: str) -> str:
    """A subject or an entry with rejected images: the newest of them whole, its name, and
    how many there are."""
    if images:
        shown = picture_html(picture(root, images[0], name), sizes=CARD_SIZES)
    else:
        shown = f'<span class="no-picture" aria-hidden="true">{escape(name[:1])}</span>'
    return (f'<a class="rejected-card" href="{href(root, folder, directory=True)}">'
            f'<span class="rejected-mat">{shown}</span>'
            f'<span class="name">{escape(name)}</span>'
            f'<span class="detail">{escape(detail)}</span></a>')


def cards(shown: Sequence[str]) -> str:
    return f'<div class="rejected-cards">{"".join(shown)}</div>'


def group(title: str, url: str, byline: str, shown: Sequence[str]) -> str:
    """A collection's or series' subjects or entries with rejected images, under its name,
    which links to its own page."""
    return (f'<section class="rejected-group"><h2><a href="{escape(url)}">{escape(title)}</a>'
            f'</h2><p class="byline">{escape(byline)}</p>{cards(shown)}</section>')


def empty() -> str:
    return '<p class="empty-note">No rejected images.</p>'


def figure(root: Path, image: Image, name: str) -> str:
    """A rejected image whole, with when and why it was rejected, and its prompt."""
    full = href(root, image.path)
    caption, details = escape(image.path.parent.name), ""
    if image.prompt is not None:
        prompt, marker, section = read_text(image.prompt).rpartition(REJECTION)
        if not marker:  # no Rejection section, so it's all prompt
            prompt, section = section, ""
        values = fields(section.splitlines())
        if day := values.get("rejected"):
            caption += f" · rejected {escape(day)}"
        rows = "".join(f"<dt>{escape(label)}</dt><dd>{escape(values[key])}</dd>"
                       for key, label in REJECTION_LABELS.items() if key in values)
        details = ((f"<dl>{rows}</dl>" if rows else "")
                   + f'<details class="rejected-prompt"><summary>{icon("down", 16)}Prompt'
                     f'</summary><div class="prose">{render_markdown(prompt)}</div></details>')
    shown = picture_html(picture(root, image, name), small=False)
    return (f'<article class="rejected-figure"><a class="rejected-picture" href="{full}" '
            f'title="Open full size">{shown}</a><div class="rejected-about">'
            f'<p class="rejected-caption">{caption}</p>{details}</div></article>')


def counted(images: int, *more: str) -> str:
    """Such as "8 rejected images · 6 subjects"."""
    return " · ".join((count(images, "rejected image"), *more))

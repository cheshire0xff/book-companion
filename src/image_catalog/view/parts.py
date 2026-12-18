"""The HTML every catalogue's pages share: images with their prompts and favorite buttons,
rejected images, thumbnails, and Markdown.

Every value from the catalogue is HTML-escaped here, and Markdown is rendered with raw
HTML disabled, so a note can never inject markup or scripts.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from html import escape
from pathlib import Path
from urllib.parse import quote

from markdown_it import MarkdownIt

from image_catalog.view.scan import Image, fields, link_path, read_text

_MARKDOWN = MarkdownIt("commonmark", {"html": False}).enable("table")

FAVORITE_PATH = "/favorite"  # the favorite buttons post here (fields: image, favorite)

# What sidecar reject adds to the end of a rejected image's sidecar
REJECTION = "\n## Rejection\n"
REJECTION_LABELS = {  # its fields that the page shows, and what it calls them
    "reason given by the user": "Your reason",
    "noticed by the agent": "Agent's notes",
    "skill version when rejected (the prompt may be older)": "Skill version when rejected",
}


def _same(path: Path) -> Path:
    return path


@dataclass(frozen=True)
class View:
    """What differs between the live viewer and a static export of it: whether pages have
    what only the live viewer can use (favorite buttons, prompts waiting for an image), and
    which file shows an image at full size and as a thumbnail."""

    live: bool = True
    full: Callable[[Path], Path] = _same  # the file shown at full size, in the catalogue
    thumb: Callable[[Path], Path] = _same  # the file shown as a thumbnail


LIVE = View()


def render_markdown(text: str) -> str:
    html: str = _MARKDOWN.render(text)  # typed Any: the renderer is pluggable
    return html


def images_and_description(root: Path, name: str, images: list[Image], favorite: str | None,
                           description: Path | None, pending: list[Path],
                           missing: str | None = "No description yet.",
                           view: View = LIVE) -> str:
    """A folder's images, each with its prompt and favorite button, beside its description,
    then the prompts still waiting for an image. Without a description, `missing` says so,
    unless it is None. Only a live `view` has the buttons and the waiting prompts."""
    figures = []
    for image in images:
        prompt = ""
        if image.prompt is not None:
            prompt = (f'<details class="prompt"><summary>Prompt</summary>'
                      f'<div class="prose">{render_markdown(read_text(image.prompt))}</div>'
                      f"</details>")
        link = href(root, view.full(image.path))
        button = favorite_button(root, favorite, image) if view.live else ""
        figures.append(f'<figure><a href="{link}"><img src="{link}" alt="{escape(name)}">'
                       f"</a><figcaption>{escape(image.path.name)}</figcaption>"
                       f"{button}{prompt}</figure>")
    if description is not None:
        text = without_title(read_text(description))
        shown = f'<div class="prose">{render_markdown(text)}</div>'
    elif missing is not None:
        shown = f'<p class="muted">{escape(missing)}</p>'
    else:
        shown = ""
    if figures:
        out = [f'<div class="entity has-images"><div class="gallery">{"".join(figures)}</div>'
               f"<div>{shown}</div></div>"]
    else:
        out = [f'<div class="entity">{shown}</div>']
    if pending and view.live:
        out.append("<h2>Prompts waiting for an image</h2>")
        for path in pending:
            out.append(f'<details class="prompt"><summary>{escape(path.name)}</summary>'
                       f'<div class="prose">{render_markdown(read_text(path))}</div></details>')
    return "".join(out)


def favorite_button(root: Path, favorite: str | None, image: Image) -> str:
    """Makes the image the favorite, or removes it as the favorite if it already is."""
    if image.path.name == favorite:
        button = ('<button name="favorite" value="no" title="Remove as favorite">'
                  "★ Favorite</button>")
    else:
        button = '<button name="favorite" value="yes">☆ Make favorite</button>'
    return (f'<form class="favorite" method="post" action="{FAVORITE_PATH}">'
            f'<input type="hidden" name="image" '
            f'value="{escape(link_path(root, image.path))}">{button}</form>')


def rejected_figure(root: Path, image: Image, name: str) -> str:
    """A rejected image, with when and why it was rejected, and its prompt."""
    link = href(root, image.path)
    caption, details = escape(image.path.parent.name), ""
    if image.prompt is not None:
        prompt, marker, section = read_text(image.prompt).rpartition(REJECTION)
        if not marker:  # no Rejection section, so it's all prompt
            prompt, section = section, ""
        values = fields(section.splitlines())
        if date := values.get("rejected"):
            caption += f" · rejected {escape(date)}"
        rows = "".join(f"<dt>{escape(label)}</dt><dd>{escape(values[key])}</dd>"
                       for key, label in REJECTION_LABELS.items() if key in values)
        details = ((f"<dl>{rows}</dl>" if rows else "")
                   + f'<details class="prompt"><summary>Prompt</summary>'
                     f'<div class="prose">{render_markdown(prompt)}</div></details>')
    return (f'<figure><a href="{link}"><img src="{link}" alt="{escape(name)}" '
            f'loading="lazy"></a><figcaption>{caption}</figcaption>{details}</figure>')


def thumb(root: Path, images: list[Image], name: str, css: str = "thumb",
          view: View = LIVE) -> str:
    """The first image as a thumbnail, or the name's first letter if there is none."""
    if not images:
        return f'<div class="{css} empty" aria-hidden="true">{escape(name[:1])}</div>'
    return (f'<img class="{css}" src="{href(root, view.thumb(images[0].path))}" '
            f'alt="{escape(name)}" loading="lazy">')


def without_title(text: str) -> str:
    """Drop the '# Name' line a description starts with; the page shows it as its title."""
    lines = text.splitlines()
    first = next((i for i, line in enumerate(lines) if line.strip()), None)
    if first is not None and lines[first].startswith("# "):
        del lines[first]
    return "\n".join(lines)


def count(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def url(root: Path, path: Path, directory: bool = False) -> str:
    """The percent-encoded URL of a file or folder of the catalogue."""
    return quote(link_path(root, path, directory))


def href(root: Path, path: Path, directory: bool = False) -> str:
    return escape(url(root, path, directory))

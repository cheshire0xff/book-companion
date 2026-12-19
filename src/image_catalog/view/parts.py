"""What every catalogue's pages share: pictures and their markup, what a sidecar says
(its title, header fields, prompt and sections), version labels, favorite buttons,
rejected images, and Markdown.

Every value from the catalogue is HTML-escaped here, and Markdown is rendered with raw
HTML disabled, so a note can never inject markup or scripts.
"""

from __future__ import annotations

import os
import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from html import escape
from pathlib import Path
from urllib.parse import quote

from markdown_it import MarkdownIt

from image_catalog.catalog import Catalog, Field, Heading
from image_catalog.view.icons import icon
from image_catalog.view.model import Picture, Text, Version
from image_catalog.view.scan import (
    Image,
    fields,
    image_size,
    link_path,
    prepared,
    read_sidecar,
    read_text,
)

_MARKDOWN = MarkdownIt("commonmark", {"html": False}).enable("table")

FAVORITE_PATH = "/favorite"  # the favorite buttons post here (fields: image, favorite)

# What sidecar reject adds to the end of a rejected image's sidecar
REJECTION = "\n## Rejection\n"
REJECTION_LABELS = {  # its fields that the page shows, and what it calls them
    "reason given by the user": "Your reason",
    "noticed by the agent": "Agent's notes",
    "skill version when rejected (the prompt may be older)": "Skill version when rejected",
}
# A sidecar's header fields that only the whole sidecar shows, not the info list
NOT_INFO = frozenset({Field.COST})
# Its sections that the page shows in their own places, or only in the whole sidecar
NOT_SECTIONS = frozenset({Heading.PROMPT, Heading.REFERENCES, Heading.NOTES})
LIST_ITEMS = 5  # how many items of a long list a text shows before "Show more"
LEAD_WORDS = 45  # about how many words of a long paragraph a text shows before "Show more"


def _same(path: Path) -> Path:
    return path


@dataclass(frozen=True)
class View:
    """What differs between the live viewer and a static export of it: whether pages have
    what only the live viewer can use (forms, prompts waiting for an image, rejected
    images), and which file shows an image at full size and as a thumbnail."""

    live: bool = True
    full: Callable[[Path], Path] = _same  # the file shown at full size, in the catalogue
    thumb: Callable[[Path], Path] = _same  # the file shown as a thumbnail
    thumb_width: int | None = None  # how wide thumbnails are at most, if they are copies


LIVE = View()


def render_markdown(text: str) -> str:
    html: str = _MARKDOWN.render(text)  # typed Any: the renderer is pluggable
    return html


# Pictures


def picture(root: Path, image: Image, alt: str, view: View = LIVE,
            favorite: bool = False) -> Picture:
    """An image of the catalogue as a page shows it, with its size if it can be read."""
    size = image_size(image.path)
    width, height = size if size else (None, None)
    full, thumb = url(root, view.full(image.path)), url(root, view.thumb(image.path))
    thumb_width = None
    if thumb != full and view.thumb_width is not None and width is not None:
        thumb_width = min(view.thumb_width, width)
    return Picture(full, thumb, alt, width, height, thumb_width, favorite, image.path.name,
                   file_size(image.path))


def file_size(path: Path) -> int | None:
    try:
        return path.stat().st_size
    except OSError:
        return None


def size_label(size: int) -> str:
    """A file's size as "246 KB" or "2.3 MB"."""
    if size < 1000:
        return f"{size} B"
    if size < 999_500:
        return f"{round(size / 1000)} KB"
    return f"{size / 1_000_000:.1f} MB"


def shape(width: int, height: int, most: int = 16) -> str:
    """A picture's shape as a ratio of small numbers, such as "2:3" or "16:9", if one is
    within 1% of it; or else as a decimal, such as "1.85:1"."""
    ratio = width / height
    best = min(((abs(round(ratio * low) / low - ratio) / ratio, low)
                for low in range(1, most + 1) if 1 <= round(ratio * low) <= most),
               default=None)
    if best is None or best[0] > 0.01:
        return f"{ratio:.2f}:1"
    return f"{round(ratio * best[1])}:{best[1]}"


def chosen(images: Iterable[Image], favorite: str | None) -> bool:
    """Whether the favorite in favorite.txt is one of these images."""
    return favorite is not None and any(image.path.name == favorite for image in images)


def picture_html(shown: Picture, css: str = "", sizes: str = "100vw", small: bool = True,
                 lazy: bool = True) -> str:
    """An <img> of the picture with its size, so the page doesn't jump as it loads. A
    `small` one loads the thumbnail, or the full file on screens that need it."""
    attributes = [f'src="{escape(shown.thumb if small else shown.full)}"',
                  f'alt="{escape(shown.alt)}"']
    if css:
        attributes.insert(0, f'class="{css}"')
    if shown.width and shown.height:
        attributes.append(f'width="{shown.width}" height="{shown.height}"')
    if small and shown.thumb_width is not None and shown.width:
        attributes.append(f'srcset="{escape(shown.thumb)} {shown.thumb_width}w, '
                          f'{escape(shown.full)} {shown.width}w" sizes="{escape(sizes)}"')
    if lazy:
        attributes.append('loading="lazy"')
    return f"<img {' '.join(attributes)}>"


def version_labels(images: Iterable[Image]) -> dict[Path, str]:
    """Each image's label among its subject's or entry's: "Version 2" from a filename's
    -v02 when those numbers tell them apart, or else what differs in their names, such as
    "Realistic portrait v2" beside "Portrait v1"."""
    paths = [image.path for image in images]
    numbers = [_number(path) for path in paths]
    if None not in numbers and len(set(numbers)) == len(numbers):
        return {path: f"Version {number}" for path, number in zip(paths, numbers, strict=True)}
    common = os.path.commonprefix([path.stem for path in paths]) if len(paths) > 1 else ""
    common = common[:common.rfind("-") + 1]  # whole words only
    labels = {}
    for path in paths:
        words = re.sub(r"-v0*(\d+)$", r" v\1", path.stem[len(common):]).replace("-", " ")
        labels[path] = words[:1].upper() + words[1:] if words else path.name
    return labels


def in_order(images: Iterable[Image]) -> list[Image]:
    """The images by their labels' order: by version number, or else by name."""
    listed = list(images)
    labels = version_labels(listed)
    if all(label.startswith("Version ") for label in labels.values()):
        return sorted(listed, key=lambda image: _number(image.path) or 0)
    return sorted(listed, key=lambda image: image.path.name)


def _number(path: Path) -> int | None:
    match = re.search(r"-v(\d+)$", path.stem)
    return int(match.group(1)) if match else None


def versions(root: Path, catalog: Catalog, images: Iterable[Image], name: str,
             favorite: str | None, current: Image | None, link: Callable[[Image], str],
             view: View = LIVE, not_info: frozenset[str] = NOT_INFO) -> tuple[Version, ...]:
    """The images of a subject or entry, in order, each linking to its own page, with its
    sidecar's title as its detail and what the sidecar says; the shown one is current. In
    the live viewer, each has its favorite button."""
    listed = in_order(images)
    labels = version_labels(listed)
    out = []
    for image in listed:
        said = about(image, catalog, not_info)
        out.append(Version(
            labels[image.path], link(image),
            picture(root, image, f"{name}, {labels[image.path].lower()}", view,
                    image.path.name == favorite),
            detail=said.title, current=image is current, chosen=chosen(listed, favorite),
            info=said.info, prompt=said.prompt, sidecar=said.sidecar,
            action=favorite_button(root, favorite, image) if view.live else ""))
    return tuple(out)


def around[T](items: Sequence[T], place: int) -> tuple[T | None, T | None]:
    """The items before and after the one at `place`, the last leading back to the first;
    none when it is the only one."""
    if len(items) < 2:
        return None, None
    return items[place - 1], items[(place + 1) % len(items)]


def backdrop[T](found: Iterable[tuple[T, Image]]) -> tuple[T, Image] | None:
    """The picture to show behind a collection's or series' title, with its subject or
    entry: the newest wide one, by the day its prompt was prepared; None if none is wide,
    since a tall picture cropped to a wide strip shows little."""
    wide = [pair for pair in found
            if (size := image_size(pair[1].path)) is not None and size[0] > size[1]]
    return max(wide, key=lambda pair: prepared(pair[1]) or date.min) if wide else None


def position(images: list[Image], image: Image) -> str:
    """Where the image is among its subject's or entry's, such as "Version 2 of 3"."""
    listed = in_order(images)
    if len(listed) < 2:
        return ""
    label = version_labels(listed)[image.path]
    place = label if label.startswith("Version ") else str(listed.index(image) + 1)
    return f"{place} of {len(listed)}"


# What a sidecar says


@dataclass(frozen=True)
class About:
    """What an image's sidecar tells a page."""

    title: str
    info: tuple[tuple[str, str], ...]
    prompt: Text | None
    sections: tuple[tuple[str, str], ...]  # name, HTML
    sidecar: str  # HTML


def sidecar_title(image: Image, catalog: Catalog) -> str:
    """The title of the image's sidecar, such as "Twilight lake meadow"; "" if none."""
    read = read_sidecar(image.prompt, catalog) if image.prompt is not None else None
    return read.title or "" if read is not None else ""


def about(image: Image, catalog: Catalog, not_info: frozenset[str] = NOT_INFO) -> About:
    """The sidecar's title, its header fields (except `not_info`), its prompt and its
    other sections. A sidecar that can't be read as one is shown only whole."""
    if image.prompt is None:
        return About("", (), None, (), "")
    read = read_sidecar(image.prompt, catalog)
    if read is None:
        return About("", (), None, (), "")
    sidecar = read.sidecar
    info = tuple((name, date_label(value) if name == Field.PREPARED else value)
                 for name, value in sidecar.fields.items() if name not in not_info and value)
    sections = tuple(
        (name, render_markdown("\n".join(line for _, line in lines)))
        for name, lines in sidecar.sections.items()
        if name in catalog.headings and name not in NOT_SECTIONS
        and any(line.strip() for _, line in lines))
    prompt = text(sidecar.prompt, "Show the whole prompt") if sidecar.prompt else None
    return About(read.title or "", info, prompt, sections, render_markdown(read.text))


def text(markdown: str, more: str) -> Text:
    """A text's first paragraph, or the first items of a long list, then the rest. A long
    first paragraph, as a prompt often is, shows only its first sentences."""
    lead, rest = split_markdown(markdown)
    if not re.match(r"\s*(?:#|[-*+]\s|\d+[.)]\s)", lead):
        lead, more_of_it = split_sentences(lead)
        rest = f"{more_of_it}\n\n{rest}" if more_of_it else rest
    return Text(render_markdown(lead), render_markdown(rest) if rest.strip() else "", more)


def split_sentences(paragraph: str, words: int = LEAD_WORDS) -> tuple[str, str]:
    """A paragraph's first sentences, of at least `words` words, and the rest."""
    sentences = re.split(r"(?<=[.!?])\s+", paragraph.strip())
    counted = 0
    for number, sentence in enumerate(sentences[:-1]):
        counted += len(sentence.split())
        if counted >= words:
            return " ".join(sentences[:number + 1]), " ".join(sentences[number + 1:])
    return paragraph, ""


def split_markdown(markdown: str, items: int = LIST_ITEMS) -> tuple[str, str]:
    """Markdown split after its first paragraph or list, or after `items` items of a list;
    a heading stays with what follows it."""
    lines = markdown.strip().splitlines()
    listed, started = 0, False
    for number, line in enumerate(lines):
        if not line.strip():
            if started:
                return "\n".join(lines[:number]), "\n".join(lines[number:])
            continue
        if line.startswith("#"):
            continue
        if re.match(r"(?:[-*+]|\d+[.)])\s", line):
            listed += 1
            if listed > items:
                return "\n".join(lines[:number]), "\n".join(lines[number:])
        started = True
    return "\n".join(lines), ""


def date_label(value: str) -> str:
    """An ISO date as "18 December 2026"; any other value as it is."""
    try:
        return day_label(date.fromisoformat(value))
    except ValueError:
        return value


def day_label(day: date) -> str:
    return f"{day.day} {day:%B %Y}"


# Live parts


def favorite_button(root: Path, favorite: str | None, image: Image) -> str:
    """Makes the image the favorite, or removes it as the favorite if it already is."""
    star = icon("star", 16, filled=image.path.name == favorite)
    if image.path.name == favorite:
        button = (f'<button name="favorite" value="no" title="Remove as favorite">'
                  f"{star}Favorite</button>")
    else:
        button = f'<button name="favorite" value="yes">{star}Make favorite</button>'
    return (f'<form class="favorite" method="post" action="{FAVORITE_PATH}">'
            f'<input type="hidden" name="image" '
            f'value="{escape(link_path(root, image.path))}">{button}</form>')


def waiting_prompts(pending: list[Path]) -> str:
    """The prompts in pics/ still waiting for their image, each behind a disclosure."""
    if not pending:
        return ""
    prompts = "".join(f'<details class="prompt"><summary>{escape(path.name)}</summary>'
                      f'<div class="prose">{render_markdown(read_text(path))}</div></details>'
                      for path in pending)
    return f'<section class="waiting"><h2>Prompts waiting for an image</h2>{prompts}</section>'


def rejected_figure(root: Path, image: Image, name: str) -> str:
    """A rejected image, with when and why it was rejected, and its prompt."""
    link = href(root, image.path)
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


# Text and links


def description(path: Path | None) -> str:
    """A description's Markdown without its title, or "" if there is none."""
    return without_title(read_text(path)) if path is not None else ""


def without_title(markdown: str) -> str:
    """Drop the '# Name' line a description starts with; the page shows it as its title."""
    lines = markdown.splitlines()
    first = next((i for i, line in enumerate(lines) if line.strip()), None)
    if first is not None and lines[first].startswith("# "):
        del lines[first]
    return "\n".join(lines)


def count(n: int, word: str, plural: str | None = None) -> str:
    """Such as "1 image" or "3 images"; `plural` if it isn't the word with an s."""
    return f"{n} {word if n == 1 else plural or word + 's'}"


def url(root: Path, path: Path, directory: bool = False) -> str:
    """The percent-encoded URL of a file or folder of the catalogue."""
    return quote(link_path(root, path, directory))


def href(root: Path, path: Path, directory: bool = False) -> str:
    return escape(url(root, path, directory))


def page_url(root: Path, image: Image) -> str:
    """The percent-encoded URL of an image's own page: <folder>/pics/<stem>/."""
    return quote(link_path(root, image.path.with_suffix(""), directory=True))

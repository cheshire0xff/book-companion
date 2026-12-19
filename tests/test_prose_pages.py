"""Prose pages, the same in every layout but for its frame and fonts: the rejected images'
pages, with every picture whole and the link to them in the footer, the notes and the
errors; and the stylesheet, where each layout's own class names stay in its own section."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from book_companion.view.app import App as BookApp
from gallery.app import App as GalleryApp
from image_catalog.view import assets
from image_catalog.view.app import App
from image_catalog.view.layouts import BUILT, Layout
from image_catalog.view.web import Request

EXAMPLES = Path(__file__).parent.parent / "examples"
REJECTED = "/_rejected/ashen-reach/"
KAELA = REJECTED + "kaela-thorn/"
FOLDER = KAELA + "kaela-thorn-portrait-v02-eb69767d/"
# Classes that only Wall's markup has, which its rules in the stylesheet are scoped to
WALL_OWN = ("about arrow back eyebrow-link film hide-details icon-button info position profile "
            "prompt-text rows stage strip tile tools version versions viewer").split()
GONE = {"card", "series-card", "grid", "thumb", "rejected", "rejected-images"}  # old markup


def page(app: App, url: str, layout: Layout) -> str:
    response = app.handle(Request.parse("GET", url, f"{app.layout_cookie}={layout}"))
    assert response.status == 200, url
    return re.sub(r"<svg.*?</svg>", "<svg/>", response.body.decode("utf-8"), flags=re.S)


def gallery() -> App:
    return GalleryApp(EXAMPLES / "gallery", rejected=True)


def stylesheet() -> str:
    return dict(assets.every())["style.css"].decode("utf-8")


@pytest.mark.parametrize("layout", BUILT)
def test_the_page_of_every_rejected_image_shows_each_picture_whole(layout: Layout) -> None:
    html = page(gallery(), "/_rejected/", layout)
    assert ('<header class="prose-head"><h1>Rejected images</h1>'
            '<p class="byline">1 rejected image · 1 subject</p></header>') in html
    assert (f'<section class="rejected-group"><h2><a href="{REJECTED}">The Ashen Reach</a></h2>'
            '<p class="byline">1 subject · 1 rejected image</p>') in html
    assert (f'<a class="rejected-card" href="{KAELA}"><span class="rejected-mat">'
            f'<img src="{FOLDER}image.jpg" alt="Kaela Thorn" width="480" height="320"') in html
    assert '<span class="detail">1 rejected image</span>' in html
    assert '<a class="rejected-link" href="/_rejected/">Rejected images (1)</a>' in html


@pytest.mark.parametrize("layout", BUILT)
def test_a_rejected_image_is_shown_whole_beside_why(layout: Layout) -> None:
    html = page(gallery(), KAELA, layout)
    assert ('<p class="byline">Rejected images · The Ashen Reach</p><p><a class="pill" '
            'href="/gallery/ashen-reach/kaela-thorn/">View in gallery</a></p>') in html
    assert (f'<article class="rejected-figure"><a class="rejected-picture" '
            f'href="{FOLDER}image.jpg" title="Open full size"><img src="{FOLDER}image.jpg" '
            'alt="Kaela Thorn" width="480" height="320"') in html
    assert ('<p class="rejected-caption">kaela-thorn-portrait-v02-eb69767d · rejected '
            '2026-12-18</p>') in html
    assert ("<dt>Your reason</dt><dd>Her cloak should be dark red, as in her description.</dd>"
            in html)
    assert '<details class="rejected-prompt"><summary><svg/>Prompt</summary>' in html
    collection = page(gallery(), REJECTED, layout)
    assert '<p class="byline">Rejected images · 1 subject · 1 rejected image</p>' in collection
    assert f'<div class="rejected-cards"><a class="rejected-card" href="{KAELA}">' in collection


def test_the_footer_links_to_the_rejected_images_only_when_the_viewer_shows_them() -> None:
    for layout in BUILT:
        assert "rejected-link" not in page(GalleryApp(EXAMPLES / "gallery"), "/", layout)
        library = page(BookApp(EXAMPLES / "library", rejected=True), "/", layout)
        assert '<a class="rejected-link" href="/_rejected/">Rejected images (0)</a>' in library
        assert 'id="rejected"' not in library  # the home page's old section


def test_no_page_has_the_old_cards() -> None:
    for app in (gallery(), BookApp(EXAMPLES / "library", rejected=True)):
        for layout in BUILT:
            for url in app.routes():
                response = app.handle(Request.parse("GET", url,
                                                    f"{app.layout_cookie}={layout}"))
                if not response.content_type.startswith("text/html"):
                    continue
                used = {name for found in re.findall(r'class="([^"]*)"',
                                                     response.body.decode("utf-8"))
                        for name in found.split()}
                assert not used & GONE, (layout, url, used & GONE)


def test_prose_headings_have_each_layouts_display_font() -> None:
    css = stylesheet()
    assert ('[data-layout="exhibition"] .prose-page :is(h1, h2, h3) { font-family: '
            "var(--serif);") in css
    assert ('[data-layout="cinema"] .prose-page :is(h1, h2, h3) { font-family: '
            "var(--display);") in css
    assert '[data-layout="sheet"] .prose-page :is(.prose-head .byline' in css


def test_walls_own_rules_are_scoped_to_wall() -> None:
    """A rule for a class only Wall has applies only in Wall, so another layout can use
    the same name: the old global rules for .about and .versions cut off the Contact
    sheet's list of versions."""
    css = re.sub(r"/\*.*?\*/", "", stylesheet(), flags=re.S)
    selectors = [part.strip() for found in re.findall(r"([^{}]+)\{", css)
                 if not found.strip().startswith("@") for part in found.split(",")]
    first = re.compile(r"^\.(" + "|".join(map(re.escape, WALL_OWN)) + r")(?![\w-])")
    assert not [selector for selector in selectors if first.match(selector)]
    gone = re.compile(r"(^|[\s>+~])\.(" + "|".join(map(re.escape, GONE)) + r")(?![\w-])")
    assert not [selector for selector in selectors if gone.search(selector)]

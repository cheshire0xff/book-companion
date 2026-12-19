"""The Contact sheet layout: the tree of the catalogue beside every page, the live viewer's
Check list and Needs a look bar, frames with each file's details, the toolbar's choices
read by the stylesheet, and a subject's page that lists every version."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest
from PIL import Image as Pillow

from book_companion.view.app import App as BookApp
from gallery import pages
from gallery.app import App as GalleryApp
from gallery.scan import scan
from image_catalog.view import assets
from image_catalog.view.app import App
from image_catalog.view.frame import document
from image_catalog.view.layouts import Layout
from image_catalog.view.parts import View, shape, size_label
from image_catalog.view.themes import palette_or_default
from image_catalog.view.web import Request

EXAMPLES = Path(__file__).parent.parent / "examples"
MEGA = "/gallery/megastructures/"
FOUNDRY = MEGA + "ring-foundry/"
ORBITAL = MEGA + "orbital-elevator/"
KAELA = "/gallery/ashen-reach/kaela-thorn/"
LANTERNS = "/books/odile-fenwright/salt-lanterns/"
NELL = LANTERNS + "characters/nell-harrow/"


def page(app: App, url: str) -> str:
    response = app.handle(Request.parse("GET", url, f"{app.layout_cookie}={Layout.SHEET}"))
    assert response.status == 200, url
    return re.sub(r"<svg.*?</svg>", "<svg/>", response.body.decode("utf-8"), flags=re.S)


def part(html: str, start: str, end: str) -> str:
    """The HTML from `start` to the first `end` after it."""
    assert start in html, start
    rest = html[html.index(start):]
    return rest[:rest.index(end) + len(end)]


def gallery(root: Path = EXAMPLES / "gallery") -> App:
    return GalleryApp(root, rejected=True)


def library() -> App:
    return BookApp(EXAMPLES / "library", rejected=True)


def copied(tmp_path: Path) -> Path:
    return shutil.copytree(EXAMPLES / "gallery", tmp_path / "gallery-root")


def branches(tree: str) -> list[tuple[str, bool]]:
    """Each folded group of the tree, and whether it is open."""
    return [(name, bool(opened)) for opened, name in re.findall(
        r'<details class="branch"( open)?><summary class="row[^"]*"[^>]*><svg/>'
        r'<span class="label">([^<]*)</span>', tree)]


# The tree


def test_the_tree_is_folded_except_where_the_page_is() -> None:
    home = part(page(gallery(), "/"), '<nav class="tree"', "</nav>")
    assert branches(home) == [("Megastructures", False), ("The Ashen Reach", False)]
    assert '<a class="row" href="/" aria-current="page"><span class="label">All images' in home
    image = part(page(gallery(), FOUNDRY + "pics/ring-foundry-v02/"), '<nav class="tree"',
                 "</nav>")
    assert branches(image) == [("Megastructures", True), ("The Ashen Reach", False)]
    assert re.findall(r'href="([^"]*)"[^>]*aria-current="page"', image) == [FOUNDRY]
    listing = part(page(gallery(), MEGA), '<nav class="tree"', "</nav>")
    assert re.findall(r'href="([^"]*)"[^>]*aria-current="page"><span class="label">([^<]*)',
                      listing) == [(MEGA, "Overview")]


def test_a_series_opens_on_its_categories_and_an_entry_on_its_own() -> None:
    tree = part(page(library(), NELL), '<nav class="tree"', "</nav>")
    assert branches(tree) == [("The Salt Lanterns", True), ("Characters", True),
                              ("Locations", False)]
    assert re.findall(r'href="([^"]*)"[^>]*aria-current="page"', tree) == [NELL]
    assert f'<a class="row" href="{LANTERNS}#characters" style="--depth: 2">' in tree
    # a series without entries is a plain link, quiet with its count of 0
    assert ('<a class="row quiet" href="/books/hesper-quayle/standalone/map-of-small-rains/"'
            in tree)


# What needs a look


def checks(html: str) -> list[tuple[str, str]]:
    found = part(html, '<section class="checks"', "</section>")
    return re.findall(r'<span class="label">([^<]*)</span><span class="badge[^"]*">(\d+)', found)


def needs(html: str) -> list[tuple[str, str]]:
    return re.findall(r'<a class="flag" href="([^"]*)">([^<]*)</a>',
                      part(html, '<section class="needs"', "</section>"))


def test_the_check_list_counts_what_needs_a_look(tmp_path: Path) -> None:
    root = copied(tmp_path)
    (root / "gallery" / "megastructures" / "ring-foundry" / "favorite.txt").unlink()
    html = page(gallery(root), "/")
    assert checks(html) == [("No favorite", "1"), ("No images", "1"),
                            ("Waiting for an image", "1"), ("Rejected images", "1")]
    found = part(html, '<section class="checks"', "</section>")
    assert (f'<a class="row" href="{FOUNDRY}" style="--depth: 1"><span class="label">'
            'Ring Foundry<span class="said">2 versions, no favorite</span>') in found
    assert [label for label, _ in checks(page(GalleryApp(root), "/"))] == [
        "No favorite", "No images", "Waiting for an image"]  # rejected only when shown


def test_the_bar_lists_each_subject_once_and_rejected_images_only_add(tmp_path: Path) -> None:
    root = copied(tmp_path)
    (root / "gallery" / "megastructures" / "ring-foundry" / "favorite.txt").unlink()
    rejected = root / "_rejected"
    shutil.copytree(rejected / "ashen-reach" / "kaela-thorn" / "kaela-thorn-portrait-v02-eb69767d",
                    rejected / "megastructures" / "ring-foundry" / "ring-foundry-v03-0a1b2c3d")
    assert needs(page(gallery(root), "/")) == [
        (FOUNDRY, "Ring Foundry: 2 versions, no favorite, 1 rejected"),
        (ORBITAL, "Orbital Elevator: no images, 1 prompt waiting")]  # Kaela Thorn: rejected only
    assert '<section class="needs"' not in page(gallery(root), MEGA)  # the home's alone


def test_the_library_home_is_a_table_of_its_series() -> None:
    html = page(library(), "/")
    table = part(html, '<table class="list">', "</table>")
    assert re.findall(r'<th scope="col"[^>]*>([^<]*)</th>', table) == [
        "Series", "Reading progress", "Books", "Entries", "Pictures", "No favorite", "Rejected"]
    assert (f'<th scope="row"><a href="{LANTERNS}">The Salt Lanterns</a><span class="byline">'
            "Odile Fenwright</span></th><td>Volume 2 · read through chapter 3 · updated "
            '2026-11-10</td><td class="num">2</td><td class="num">3</td><td class="num">1</td>'
            '<td class="num">0</td><td class="num">0</td>') in table
    assert checks(html) == [("No favorite", "0"), ("No pictures", "2"),
                            ("Waiting for a picture", "1"), ("Rejected images", "0")]


# Frames, tables and the toolbar's choices


def test_a_frame_shows_its_files_details() -> None:
    html = page(gallery(), "/")
    frame = part(html, f'<a class="frame" href="{FOUNDRY}pics/ring-foundry-v02/">', "</a>")
    path = EXAMPLES / "gallery" / "gallery" / "megastructures" / "ring-foundry" / "pics" / \
        "ring-foundry-v02.jpg"
    with Pillow.open(path) as opened:
        width, height = opened.size
    said = f"{shape(width, height)} · {width}×{height} · {size_label(path.stat().st_size)}"
    assert ('<span class="line"><span class="no">01</span>'
            f'<span class="file">ring-foundry-v02.jpg</span></span>'
            f'<span class="line quiet">{said}</span>') in frame
    kaela = part(html, f'<a class="frame has-rejected" href="{KAELA}', "</a>")
    assert '<span class="lack">1 rejected</span>' in kaela


def test_a_subject_frame_counts_its_images_and_marks_its_favorite(tmp_path: Path) -> None:
    root = copied(tmp_path)
    html = page(gallery(root), MEGA)
    chosen = part(html, f'<a class="frame" href="{FOUNDRY}">', "</a>")
    assert "2<span class=\"sr-only\"> versions</span>" in chosen
    assert 'aria-label="Favorite chosen"' in re.sub(r"<svg/>", "", page_svgs(root, MEGA))
    (root / "gallery" / "megastructures" / "ring-foundry" / "favorite.txt").unlink()
    assert f'<a class="frame unchosen" href="{FOUNDRY}">' in page(gallery(root), MEGA)


def page_svgs(root: Path, url: str) -> str:
    """The page with its icons, which carry the favorite's label."""
    app = gallery(root)
    return app.handle(Request.parse("GET", url, f"{app.layout_cookie}={Layout.SHEET}")) \
        .body.decode("utf-8")


def test_the_toolbars_choices_are_radio_buttons_the_stylesheet_reads() -> None:
    home = page(gallery(), "/")
    assert 'id="view-frames" value="frames" checked>' in home
    assert 'id="size-m" value="m" checked>' in home
    assert 'id="view-table" value="table" checked>' in page(library(), "/")
    listing = page(gallery(), MEGA)
    shown = part(listing, '<legend class="sr-only">Show</legend>', "</fieldset>")
    assert re.findall(r'<label for="show-(\w+)">([^<]*)<span class="n">(\d+)', shown) == [
        ("all", "All ", "2"), ("unchosen", "No favorite ", "0"),
        ("rejected", "With rejected ", "0")]
    css = dict(assets.every())["style.css"].decode("utf-8")
    for choice in ("view-table", "view-frames", "size-s", "size-l", "show-unchosen",
                   "show-rejected"):
        assert f":has(#{choice}:checked)" in css, choice
    assert ':is(.frame, tr.item):not(.unchosen)' in css


def test_the_table_has_the_same_items_as_the_frames() -> None:
    html = page(gallery(), "/")
    frames = re.findall(r'<a class="frame[^"]*" href="([^"]*)"',
                        part(html, '<div class="frames">', "</div>"))
    table = part(html, '<table class="list">', "</table>")
    assert re.findall(r'<th scope="row"><a href="([^"]*)"', table) == frames
    assert '<td class="file">ring-foundry-v02.jpg</td>' in table


@pytest.mark.parametrize(("width", "height", "said"), [
    (1024, 1536, "2:3"), (1536, 1024, "3:2"), (1672, 941, "16:9"), (1199, 1312, "11:12"),
    (1000, 1000, "1:1"), (4000, 200, "20.00:1")])
def test_a_shape_is_a_ratio_of_small_numbers_if_one_is_close(width: int, height: int,
                                                              said: str) -> None:
    assert shape(width, height) == said


@pytest.mark.parametrize(("size", "said"), [
    (999, "999 B"), (246_000, "246 KB"), (999_400, "999 KB"), (999_600, "1.0 MB"),
    (2_345_678, "2.3 MB")])
def test_a_file_size_is_in_kb_or_mb(size: int, said: str) -> None:
    assert size_label(size) == said


# A subject's page: every version


def cards(html: str) -> list[str]:
    return re.findall(r'<article class="version-card.*?</article>', html, flags=re.S)


def test_a_subjects_page_lists_every_version_with_the_shown_one_marked() -> None:
    first, second = cards(page(gallery(), FOUNDRY))
    assert first.startswith('<article class="version-card current favorite" aria-current="true"'
                            ' aria-label="Version 1">')
    assert 'name="favorite" value="no"' in first and "Make favorite" in second
    assert "<dt>File</dt><dd>ring-foundry-v01.jpg</dd>" in first
    assert "<dt>Prepared</dt>" in first and "Prompt</summary>" in first
    marked = cards(page(gallery(), FOUNDRY + "pics/ring-foundry-v02/"))
    assert ['aria-current="true"' in card for card in marked] == [False, True]
    side = part(page(gallery(), FOUNDRY), '<aside class="beside"', "</aside>")
    assert '<p class="file">Version 1 · ring-foundry-v01.jpg</p>' in side


def test_only_the_live_viewer_asks_for_a_favorite(tmp_path: Path) -> None:
    root = copied(tmp_path)
    assert '<p class="notice">' not in page(gallery(root), FOUNDRY)
    (root / "gallery" / "megastructures" / "ring-foundry" / "favorite.txt").unlink()
    assert ("No favorite yet, so the newest image is shown first."
            in page(gallery(root), FOUNDRY))
    found = scan(root)
    collection = next(each for each in found.collections if each.path.name == "megastructures")
    subject = next(each for each in collection.subjects if each.path.name == "ring-foundry")
    exported = document(pages.subject_page(found, collection, subject, View(live=False)),
                        palette_or_default(None), FOUNDRY, Layout.SHEET, live=False)
    for live in ('<p class="notice">', "<form", "Make favorite", 'class="checks"',
                 'class="needs"'):
        assert live not in exported, live
    listing = document(pages.collection_page(found, collection, View(live=False)),
                       palette_or_default(None), MEGA, Layout.SHEET, live=False)
    assert '<p class="key">' in listing and "rejected" not in listing  # none are shown
    assert "<svg/>rejected</span>" in page(gallery(root), MEGA)  # the live viewer's key
    assert len(cards(exported)) == 2

"""The Exhibition layout: a featured work, rooms per group, and a work page with its label,
its essay and a walk to the next work."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest

from book_companion.view.app import App as BookApp
from gallery.app import App as GalleryApp
from helpers import gallery_sidecar, write
from image_catalog.view.app import App
from image_catalog.view.layouts import Layout
from image_catalog.view.layouts.exhibition import ROOM
from image_catalog.view.parts import around
from image_catalog.view.web import Request

EXAMPLES = Path(__file__).parent.parent / "examples"
MEGA = "/gallery/megastructures/"
FOUNDRY = MEGA + "ring-foundry/pics/ring-foundry-v01/"
KAELA = "/gallery/ashen-reach/kaela-thorn/pics/kaela-thorn-portrait-v01/"
LANTERNS = "/books/odile-fenwright/salt-lanterns/"
NELL = LANTERNS + "characters/nell-harrow/pics/nell-portrait-v01/"


def page(app: App, url: str) -> str:
    request = Request.parse("GET", url, f"{app.layout_cookie}={Layout.EXHIBITION}")
    response = app.handle(request)
    assert response.status == 200, url
    return response.body.decode("utf-8")


def part(html: str, start: str, end: str) -> str:
    """The HTML from `start` to the first `end` after it."""
    assert start in html, start
    rest = html[html.index(start):]
    return rest[:rest.index(end) + len(end)]


def facts(html: str) -> dict[str, str]:
    """A wall label's facts, as plain text."""
    listed = part(html, '<dl class="facts">', "</dl>")
    pairs = re.findall(r"<dt>(.*?)</dt><dd>(.*?)</dd>", listed)
    return {name: re.sub(r"<[^>]+>", "", value) for name, value in pairs}


def gallery() -> App:
    return GalleryApp(EXAMPLES / "gallery")


def walk(html: str) -> list[tuple[str, str]]:
    """The walk's links: where each goes and the name it shows."""
    found = part(html, '<nav class="walk"', "</nav>")
    return re.findall(r'<a class="\w+" href="([^"]+)">.*?<span class="display">(.*?)</span>',
                      found)


# The home page


def test_the_gallery_home_features_the_newest_work() -> None:
    featured = part(page(gallery(), "/"), '<section class="featured"', "</section>")
    assert 'aria-label="Newest work"' in featured
    assert '<h2 class="display">Ring Foundry</h2>' in featured
    assert '<p class="essay-line">The ring foundry, seen from below</p>' in featured
    assert facts(featured) == {"Collection": "Megastructures", "Prepared": "10 December 2026",
                               "Versions": "2"}
    assert (f'<a class="go" href="{MEGA}ring-foundry/pics/ring-foundry-v02/">View the work'
            in featured)


def test_the_gallery_home_has_a_room_per_collection() -> None:
    html = page(gallery(), "/")
    for name, url in (("megastructures", MEGA), ("ashen-reach", "/gallery/ashen-reach/")):
        room = part(html, f'<section class="room" id="{name}"', "</section>")
        assert f'<a class="go" href="{url}">See the collection</a>' in room
    room = part(html, '<section class="room" id="megastructures"', "</section>")
    assert '<p class="fact">2 subjects</p><p class="fact">2 images</p>' in room
    assert '<span class="detail">No images yet.</span>' in room
    assert '<span class="detail">The ring foundry at night</span>' in room
    assert '<span class="version-count">2 versions</span>' in room


def test_a_room_shows_only_its_first_works(tmp_path: Path) -> None:
    root = shutil.copytree(EXAMPLES / "gallery", tmp_path / "gallery-root")
    for number in range(ROOM + 2):
        name = f"tower-{number}"
        write(root / "gallery" / "megastructures" / name / "pics" / f"{name}-v01.prompt.md",
              gallery_sidecar(f"Tower {number}"))
    app = GalleryApp(root)
    room = part(page(app, "/"), '<section class="room" id="megastructures"', "</section>")
    assert room.count('<figure class="work"') == ROOM
    listing = page(app, MEGA)
    assert listing.count('<figure class="work"') == ROOM + 4


def test_the_library_home_features_the_series_read_last(tmp_path: Path) -> None:
    root = shutil.copytree(EXAMPLES / "library", tmp_path / "library")
    notes = root / "books" / "odile-fenwright" / "salt-lanterns" / "reading-progress.md"
    notes.write_text(notes.read_text(encoding="utf-8").replace("2026-11-10", "2026-11-12"),
                     encoding="utf-8")
    featured = part(page(BookApp(root), "/"), '<section class="featured"', "</section>")
    assert 'aria-label="Now reading"' in featured
    assert '<h2 class="display">The Salt Lanterns</h2>' in featured
    assert "nell-portrait-v01.jpg" in featured
    assert "<figcaption>Nell Harrow</figcaption>" in featured
    assert facts(featured) == {"Reading": "Volume 2, read through chapter 3",
                               "Updated": "12 November 2026", "Books": "2",
                               "Pictures": "1, of 3 entries"}
    assert f'<a class="go" href="{LANTERNS}">Visit the series' in featured


def test_a_series_without_entries_shows_no_picture_count(tmp_path: Path) -> None:
    root = shutil.copytree(EXAMPLES / "library", tmp_path / "library")
    notes = (root / "books" / "hesper-quayle" / "standalone" / "map-of-small-rains"
             / "reading-progress.md")
    notes.write_text(notes.read_text(encoding="utf-8").replace("2026-11-10", "2026-11-12"),
                     encoding="utf-8")
    featured = part(page(BookApp(root), "/"), '<section class="featured"', "</section>")
    assert '<h2 class="display">A Map of Small Rains</h2>' in featured
    assert '<span class="no-picture" aria-hidden="true">A</span>' in featured
    assert facts(featured) == {"Reading": "read through chapter 2",
                               "Updated": "12 November 2026", "Books": "1"}


# Listings


def test_a_series_page_has_a_room_per_kind_with_a_way_to_each() -> None:
    html = page(BookApp(EXAMPLES / "library"), LANTERNS)
    assert '<p class="kicker">Series · 2 books</p>' in html
    rooms = part(html, '<nav class="rooms"', "</nav>")
    assert '<a href="#characters">Characters <span>2</span></a>' in rooms
    assert '<a href="#locations">Locations <span>1</span></a>' in rooms
    characters = part(html, '<section class="room listed" id="characters"', "</section>")
    assert '<span>2 entries</span>' in characters and 'style="--h: 180px"' in characters


def test_a_collection_page_shows_its_subjects_without_a_heading() -> None:
    html = page(gallery(), MEGA)
    assert '<p class="kicker">Collection</p>' in html
    assert '<nav class="rooms"' not in html
    room = part(html, '<section class="room listed"', "</section>")
    assert "room-head" not in room and 'style="--h: 240px"' in room
    assert room.count('<figure class="work"') == 2


# The work page


def test_a_work_page_has_its_wall_label() -> None:
    label = part(page(gallery(), FOUNDRY), '<div class="label">', '<div class="essay">')
    assert '<p class="kicker">Version 1 of 2' in label
    assert '<span class="favorite-mark">Favorite</span>' in label
    assert '<h1 class="display">Ring Foundry</h1>' in label
    assert '<p class="essay-line">The ring foundry at night</p>' in label
    assert f'<dt>Collection</dt><dd><a href="{MEGA}">Megastructures</a></dd>' in label
    assert facts(label)["Prepared"] == "1 December 2026"
    assert f'<a class="go" href="{MEGA}ring-foundry/pics/ring-foundry-v01.jpg">Full size' in label


def test_a_work_page_shows_its_prompt_and_its_other_versions() -> None:
    html = page(gallery(), FOUNDRY)
    essay = part(html, '<div class="essay">', '<section class="others"')
    assert '<h2 class="kicker">The prompt</h2>' in essay
    assert '<h2 class="kicker">Idea</h2>' in essay
    assert "<summary>The whole sidecar" in essay
    others = part(html, '<section class="others"', "</section>")
    assert '<h2 class="kicker">Other versions <span>· 1</span></h2>' in others
    assert f'<a href="{MEGA}ring-foundry/pics/ring-foundry-v02/">' in others
    assert "ring-foundry-v01/" not in others


def test_the_walk_goes_through_every_subject_and_back_to_the_first() -> None:
    app = gallery()
    assert walk(page(app, FOUNDRY)) == [
        (MEGA + "orbital-elevator/", "Orbital Elevator"), (MEGA, "Megastructures"),
        ("/gallery/ashen-reach/kaela-thorn/", "Kaela Thorn")]
    assert walk(page(app, KAELA)) == [
        (MEGA + "ring-foundry/", "Ring Foundry"), ("/gallery/ashen-reach/", "The Ashen Reach"),
        (MEGA + "orbital-elevator/", "Orbital Elevator")]
    assert "<span class=\"kicker\">Next work</span>" in page(app, KAELA)


def test_an_entry_with_a_profile_keeps_its_prompt_behind_a_disclosure() -> None:
    html = page(BookApp(EXAMPLES / "library"), NELL)
    essay = part(html, '<div class="essay">', '<nav class="walk"')
    assert essay.index("Established details") < essay.index("<summary>The prompt")
    assert '<h2 class="kicker">The prompt</h2>' not in essay
    assert "<summary>Creative choices" in essay
    assert walk(html) == [
        (LANTERNS + "locations/tidewatch/", "The Tidewatch"), (LANTERNS, "The Salt Lanterns"),
        (LANTERNS + "characters/tamsin-reed/", "Tamsin Reed")]
    assert '<span class="kicker">Back to the series</span>' in html


# Walking


@pytest.mark.parametrize(("items", "place", "expected"), [
    ([], 0, (None, None)), (["a"], 0, (None, None)), (["a", "b"], 0, ("b", "b")),
    (["a", "b", "c"], 0, ("c", "b")), (["a", "b", "c"], 1, ("a", "c")),
    (["a", "b", "c"], 2, ("b", "a"))])
def test_around_wraps_at_both_ends(items: list[str], place: int,
                                   expected: tuple[str | None, str | None]) -> None:
    assert around(items, place) == expected

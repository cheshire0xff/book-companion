"""The Cinema layout: dark until the viewer chooses, a hero with its picture large,
shelves of cards
that keep their pictures' shapes, and a work page with its versions, prompt and the works
near it."""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pytest
from PIL import Image as Picture

from book_companion.view.app import App as BookApp
from gallery.app import App as GalleryApp
from helpers import gallery_sidecar, write
from image_catalog.view import assets
from image_catalog.view.app import App
from image_catalog.view.layouts import Layout
from image_catalog.view.layouts.cinema import POSTER, SHELF, _poster
from image_catalog.view.layouts.wall import ROW
from image_catalog.view.model import Picture as Shown
from image_catalog.view.parts import backdrop
from image_catalog.view.scan import Image
from image_catalog.view.themes import PALETTES, Mode, palette_or_default
from image_catalog.view.web import Request

EXAMPLES = Path(__file__).parent.parent / "examples"
MEGA = "/gallery/megastructures/"
FOUNDRY = MEGA + "ring-foundry/pics/ring-foundry-v01/"
LANTERNS = "/books/odile-fenwright/salt-lanterns/"
NELL = LANTERNS + "characters/nell-harrow/pics/nell-portrait-v01/"


def page(app: App, url: str, layout: Layout = Layout.CINEMA, mode: Mode | None = None) -> str:
    chosen = f"; {app.mode_cookie}={mode}" if mode is not None else ""
    request = Request.parse("GET", url, f"{app.layout_cookie}={layout}{chosen}")
    response = app.handle(request)
    assert response.status == 200, url
    return re.sub(r"<svg.*?</svg>", "<svg/>", response.body.decode("utf-8"), flags=re.S)


def part(html: str, start: str, end: str) -> str:
    """The HTML from `start` to the first `end` after it."""
    assert start in html, start
    rest = html[html.index(start):]
    return rest[:rest.index(end) + len(end)]


def gallery() -> App:
    return GalleryApp(EXAMPLES / "gallery")


def library() -> App:
    return BookApp(EXAMPLES / "library")


def drawn(path: Path, size: tuple[int, int]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Picture.new("RGB", size).save(path)
    return path


# Dark until the viewer chooses


def test_cinema_is_dark_until_the_viewer_chooses_light_or_auto() -> None:
    palette = palette_or_default(None)
    html = page(gallery(), "/")
    assert f":root {{ color-scheme: dark; {palette.dark.declarations()} }}" in html
    assert "prefers-color-scheme" not in html.split("</style>")[0]
    light = page(gallery(), "/", mode=Mode.LIGHT)
    assert f":root {{ color-scheme: light; {palette.light.declarations()} }}" in light
    assert "@media (prefers-color-scheme: dark)" in page(gallery(), "/", mode=Mode.AUTO)
    wall = page(gallery(), "/", Layout.WALL)
    assert "@media (prefers-color-scheme: dark)" in wall and "color-scheme: dark;" not in wall


def luminance(red: float, green: float, blue: float) -> float:
    def channel(value: float) -> float:
        s = value / 255
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4
    return 0.2126 * channel(red) + 0.7152 * channel(green) + 0.0722 * channel(blue)


def rgb(color: str) -> tuple[int, int, int]:
    return int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16)


def test_hero_text_is_readable_over_any_picture() -> None:
    """A listing's words, and the pills and buttons under them, sit on its backdrop under a
    scrim of the page's background. Over the picture least like the text (white in dark
    mode, black in light mode), it must still give every palette's text 4.5:1."""
    css = dict(assets.every())["style.css"].decode("utf-8")
    cinema = css[css.index("/* ===== Cinema"):]
    mix = r"color-mix\(in srgb, var\(--bg\) (\d+)%, transparent\)"
    ghost = float(re.findall(r"--ghost: color-mix\(in srgb, var\(--text\) (\d+)%", cinema)[0])
    behind = [found for found in re.findall(r"\.backdrop::after\s*\{([^}]*)\}", cinema)
              if "var(--reach)" in found][0]
    narrow = re.findall(r"@media \(max-width: 1200px\)\s*\{[^{]*\{([^}]*)\}", cinema)[0]
    words = float(re.findall(mix + r" 55%", behind)[0])  # where the text is
    band = float(re.findall(mix + r" var\(--reach\)", behind)[0])
    edge = float(re.findall(mix + r" 100%", behind)[0])
    scrims = {"backdrop": words, "header": 100 - (100 - band) * (100 - edge) / 100,
              "narrow backdrop": float(re.findall(mix, narrow)[0])}
    for palette in PALETTES:
        for mode, colors, picture in (("dark", palette.dark, 255), ("light", palette.light, 0)):
            text, bg = rgb(colors.text), rgb(colors.bg)
            for name, percent in scrims.items():
                under = tuple(percent / 100 * value + (1 - percent / 100) * picture
                              for value in bg)
                pill = tuple(ghost / 100 * value + (1 - ghost / 100) * shade
                             for value, shade in zip(text, under, strict=True))
                for behind_text in (under, pill):
                    high, low = sorted((luminance(*text), luminance(*behind_text)))[::-1]
                    ratio = (high + 0.05) / (low + 0.05)
                    assert ratio >= 4.5, (palette.key, mode, name, round(ratio, 2))


# Home pages


def test_the_gallery_home_opens_on_the_newest_work() -> None:
    hero = part(page(gallery(), "/"), '<section class="hero home"', "</section>")
    assert 'aria-label="Newest work"' in hero
    assert 'class="backdrop"' not in hero  # its picture is beside its words, not behind
    assert '<h2 class="display">Ring Foundry</h2>' in hero
    assert ('<dl class="meta"><div><dt>Collection</dt><dd>Megastructures</dd></div>'
            "<div><dt>Prepared</dt><dd>10 December 2026</dd></div>"
            "<div><dt>Versions</dt><dd>2</dd></div></dl>") in hero
    assert (f'<a class="button primary" href="{MEGA}ring-foundry/pics/ring-foundry-v02/">'
            "View the work") in hero
    assert '<figure class="poster" style="--ar: 1.5000">' in hero


def cinema_css() -> str:
    css = dict(assets.every())["style.css"].decode("utf-8")
    return css[css.index("/* ===== Cinema"):]


@pytest.mark.parametrize(("size", "drawn"), [((960, 640), POSTER), ((640, 960), 373)])
def test_the_featured_picture_asks_for_the_width_it_is_drawn_at(
        size: tuple[int, int], drawn: int) -> None:
    """In an export, where a thumbnail is a file of its own, the browser picks the
    thumbnail or the full file by `sizes`: it must be the width the stylesheet draws."""
    shown = Shown("full.webp", "thumb.webp", "", *size, thumb_width=480)
    assert f'sizes="(max-width: 700px) 100vw, {drawn}px"' in _poster(shown, "A work")
    poster = re.findall(r'\[data-layout="cinema"\] \.poster \{([^}]*)\}', cinema_css())[0]
    assert f"width: min(100%, calc(var(--ar) * {POSTER}px), {POSTER}px)" in poster


def test_the_header_menus_may_reach_past_a_short_page() -> None:
    """Cinema keeps anything from widening the page, but must not cut off the header's
    menus at the end of a page shorter than they are, such as an error page."""
    site = re.findall(r'\[data-layout="cinema"\] \.site \{([^}]*)\}', cinema_css())[0]
    assert site.strip() == "overflow-x: clip;"
    assert not re.search(r"\.site\s*\{[^}]*overflow(-y)?:\s*(clip|hidden)", cinema_css())


def test_a_shelf_shows_its_first_cards_in_their_own_shapes() -> None:
    shelf = part(page(gallery(), "/"), '<section class="shelf" id="megastructures"',
                 "</section>")
    assert f'<a class="see-all" href="{MEGA}">See all<svg/></a>' in shelf
    assert '<p class="facts">2 subjects · 2 images</p>' in shelf
    assert '<div class="reel" style="--h: 260px">' in shelf
    assert (f'<a class="still" href="{MEGA}orbital-elevator/" style="--ar: 0.8000" '
            'aria-label="Orbital Elevator">') in shelf
    assert f'<a class="still" href="{MEGA}ring-foundry/" style="--ar: 1.5000">' in shelf
    assert '<span class="version-count">2 versions</span>' in shelf


def test_a_shelf_holds_at_most_a_shelf_of_cards(tmp_path: Path) -> None:
    root = shutil.copytree(EXAMPLES / "gallery", tmp_path / "gallery-root")
    for number in range(SHELF + 2):
        name = f"tower-{number}"
        write(root / "gallery" / "megastructures" / name / "pics" / f"{name}-v01.prompt.md",
              gallery_sidecar(f"Tower {number}"))
    app = GalleryApp(root)
    shelf = part(page(app, "/"), '<section class="shelf" id="megastructures"', "</section>")
    assert shelf.count('<a class="still"') == SHELF
    assert page(app, MEGA).count('<a class="still"') == SHELF + 4


def test_the_library_home_has_a_shelf_of_pictured_entries_per_series() -> None:
    html = page(library(), "/")
    assert 'aria-label="Now reading"' in part(html, '<section class="hero home"', "</section>")
    lanterns = part(html, '<section class="shelf" aria-label="The Salt Lanterns"', "</section>")
    assert f'<a class="see-all" href="{LANTERNS}">See all 3 entries<svg/></a>' in lanterns
    assert lanterns.count('<a class="still"') == 1
    assert 'style="--ar: 0.9139"' in lanterns  # Nell's portrait is 1199 by 1312
    rains = part(html, '<section class="shelf" aria-label="A Map of Small Rains"', "</section>")
    assert "Open the series" in rains and '<p class="empty-note">' in rains


def test_a_wall_row_holds_at_most_a_row_of_entries(tmp_path: Path) -> None:
    root = shutil.copytree(EXAMPLES / "library", tmp_path / "library")
    characters = root / "books" / "odile-fenwright" / "salt-lanterns" / "characters"
    for number in range(ROW + 1):
        drawn(characters / f"extra-{number}" / "pics" / f"extra-{number}-v01.png", (40, 60))
    app = BookApp(root)
    row = part(page(app, "/", Layout.WALL), '<section class="group" aria-label="The Salt Lanterns"',
               "</section>")
    assert row.count(f'href="{LANTERNS}characters/') == ROW
    assert page(app, "/").count(f'<a class="still" href="{LANTERNS}characters/') == ROW + 2


# Collections and series


def test_a_collection_opens_over_its_newest_wide_picture() -> None:
    html = page(gallery(), MEGA)
    hero = part(html, '<section class="hero listing pictured"', "</section>")
    assert (f'<div class="backdrop" aria-hidden="true"><img src="{MEGA}ring-foundry/pics/'
            'ring-foundry-v02.jpg" alt=""></div>') in hero
    assert '<p class="kicker">Collection</p><h1 class="display">Megastructures</h1>' in hero
    assert (f'<p class="backdrop-of">Backdrop: <a href="{MEGA}ring-foundry/">Ring Foundry</a>'
            "</p>") in hero
    assert '<nav class="jump"' not in hero  # one section: the hero names it
    listed = part(html, '<section class="shelf listed"', "</section>")
    assert '<div class="reel wrap" style="--h: 220px">' in listed and "shelf-head" not in listed


def test_a_series_with_only_tall_pictures_has_no_backdrop() -> None:
    html = page(library(), LANTERNS)
    hero = part(html, '<section class="hero listing"', "</section>")
    assert "backdrop" not in hero  # Nell's portrait is tall
    assert '<p class="kicker">Series · 2 books</p>' in hero
    assert '<a class="button" href="#characters">Characters <span>2</span></a>' in hero
    characters = part(html, '<section class="shelf listed" id="characters"', "</section>")
    assert '<p class="facts">2 entries</p>' in characters


def test_the_backdrop_is_the_newest_wide_picture(tmp_path: Path) -> None:
    def image(name: str, size: tuple[int, int], day: str) -> Image:
        prompt = write(tmp_path / f"{name}.prompt.md", gallery_sidecar(name, prepared=day))
        return Image(drawn(tmp_path / f"{name}.png", size), prompt)

    old_wide = image("old-wide", (60, 40), "2026-12-01")
    new_wide = image("new-wide", (60, 40), "2026-12-05")
    newest_tall = image("newest-tall", (40, 60), "2026-12-10")
    tall = image("tall", (40, 60), "2026-12-02")
    assert backdrop([("a", old_wide), ("b", newest_tall), ("c", new_wide)]) == ("c", new_wide)
    assert backdrop([("a", tall), ("b", newest_tall)]) is None
    assert backdrop([]) is None


# A work's page


def test_a_work_page_shows_its_picture_title_and_ways_on() -> None:
    hero = part(page(gallery(), FOUNDRY), '<section class="hero work wide"', "</section>")
    assert f'<a class="kicker" href="{MEGA}">Megastructures</a>' in hero
    assert '<h1 class="display">Ring Foundry</h1>' in hero
    assert '<p class="version-pill favorite"><svg/>Version 1 of 2 · favorite</p>' in hero
    assert (f'<a class="round previous" href="{MEGA}orbital-elevator/" '
            'aria-label="Previous: Orbital Elevator">') in hero
    assert ('<a class="round next" href="/gallery/ashen-reach/kaela-thorn/" '
            'aria-label="Next: Kaela Thorn">') in hero
    assert f'<a class="button primary" href="{MEGA}ring-foundry/pics/ring-foundry-v01.jpg">' in hero


def test_a_work_page_shows_its_versions_in_boxes_of_its_shape() -> None:
    takes = part(page(gallery(), FOUNDRY), '<section class="takes"', "</section>")
    assert 'style="--ar: 1.5000"><h2 class="display">2 versions</h2>' in takes
    assert f'<a class="take" href="{FOUNDRY}" aria-current="page">' in takes
    assert ('<span class="name">Version 1<span class="favorite-mark"><svg/>Favorite</span>'
            "</span>") in takes
    assert takes.count('<img class="fill"') == 2


def test_a_work_page_shows_its_prompt_its_sections_and_the_works_near_it() -> None:
    html = page(gallery(), FOUNDRY)
    prompt = part(html, '<section class="panel-text" aria-label="Prompt">', "</section>")
    assert '<h2 class="display">Prompt</h2><div class="prose lead-text">' in prompt
    sections = part(prompt, '<div class="sections">', "</div></div></div>")
    assert sections.index("Idea") < sections.index("Creative choices")
    assert "<summary>The whole sidecar" in prompt
    nearby = part(html, '<section class="shelf nearby" aria-label="Nearby images">', "</section>")
    assert FOUNDRY not in nearby and f'{MEGA}ring-foundry/pics/ring-foundry-v02/' in nearby
    assert '<div class="reel" style="--h: 180px">' in nearby


def test_an_entry_with_a_profile_keeps_its_prompts_sections_closed() -> None:
    html = page(library(), NELL)
    assert '<section class="hero work tall"' in html
    profile = html.index('<section class="panel-text" aria-label="Profile">')
    prompt = html.index('<section class="panel-text" aria-label="Prompt">')
    assert profile < prompt
    assert '<div class="sections">' not in html and "<summary>Creative choices" in html
    assert '<section class="shelf nearby" aria-label="Nearby entries">' in html

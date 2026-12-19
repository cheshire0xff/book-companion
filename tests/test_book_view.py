"""book-view: the pages and files it serves from a small library."""

from __future__ import annotations

import http.client
import os
import re
import threading
import urllib.request
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from html import escape
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, urlencode

import pytest

from book_companion.core.sidecar import LIBRARY
from book_companion.view.app import PALETTE_COOKIE, App
from book_companion.view.cli import main
from image_catalog import rejects
from image_catalog.rejects import Rejection
from image_catalog.view import server as view_server
from image_catalog.view.frame import PALETTE_PATH
from image_catalog.view.parts import FAVORITE_PATH
from image_catalog.view.server import _origins, make_server
from image_catalog.view.themes import DEFAULT_PALETTE, PALETTES
from image_catalog.view.web import Request, Response

PNG = b"\x89PNG\r\n\x1a\nfake png"
SERIES = "/books/jane-doe/night-saga/"
MIRA = SERIES + "characters/mira-vale/"
REJECTED = "/_rejected/jane-doe/night-saga/"
REJECTED_MIRA = REJECTED + "characters/mira-vale/"
REJECTED_PNG = PNG + b" rejected"
FAVORITE_FORM = {"image": f"{MIRA}pics/mira-portrait-v01.png", "favorite": "yes"}
OLD_DATE = (1_000_000_000, 1_000_000_000)  # for os.utime: a file date in 2001
MADE_FAVORITE = 'name="favorite" value="no"'  # the button that removes the favorite


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


@pytest.fixture
def library(tmp_path: Path) -> Path:
    root = tmp_path / "library"
    series = root / "books" / "jane-doe" / "night-saga"
    write(series / "reading-progress.md",
          "---\nvolume: 1\nstatus: reading\nchapter: 12\nupdated: 2026-11-07\n---\n\n"
          "# Reading progress\n\n- Current: chapter 13\n")

    first = series / "volumes" / "01-first-night"
    write(first / "metadata.md", "# Book metadata\n\n- Title: First Night\n"
                                 "- Author(s): Jane Doe\n- Series: The Night Saga\n\n"
                                 "## Metadata notes\n\n- Title: not this one\n")
    write(first / "chapters.md", "# First Night — Chapter Notes\n")
    write(first / "book.txt", "SECRET TEXT")
    write(first / "book-html" / "OEBPS" / "c1.xhtml", "<p>SECRET</p>")
    (first / "source.epub").write_bytes(b"PK")
    second = series / "volumes" / "02-second-night"
    write(second / "metadata.md", "- Title: Second Night\n")
    write(second / "reference.md", "# Second Night — Reference\n\n"
                                   "| Name | Fate |\n|---|---|\n| Mira | lives |\n")

    mira = series / "characters" / "mira-vale"
    write(mira / "description.md",
          "# Mira Vale\n\n## Established details\n- Grey eyes <script>alert(1)</script>\n")
    (mira / "pics").mkdir()
    (mira / "pics" / "mira-portrait-v01.png").write_bytes(PNG)
    write(mira / "pics" / "mira-portrait-v01.prompt.md",
          "# Image prompt: Mira\n\n## Prompt\n> A woman with grey eyes.\n")
    write(mira / "pics" / "mira-portrait-v02.prompt.md", "# Image prompt: Mira, armored\n")
    tower = series / "locations" / "black-tower" / "pics"
    tower.mkdir(parents=True)
    (tower / "black-tower-v01.jpg").write_bytes(b"JPEG")

    standalone = root / "books" / "jane-doe" / "standalone" / "lone-star"
    write(standalone / "reading-progress.md", "---\nstatus: finished\n---\n")
    write(standalone / "metadata.md", "- Title: Lone Star\n- Author(s): Jane Doe\n")
    write(standalone / "chapters.md", "# Lone Star — Chapter Notes\n")
    write(standalone / "entities" / "characters" / "ash" / "description.md", "# Ash\n")
    return root


def respond(root: Path, url: str, cookie: str | None = None) -> Response:
    return App(root).handle(Request.parse("GET", url, cookie))


def post(root: Path, url: str, form: dict[str, str]) -> Response:
    return App(root).handle(Request.parse("POST", url, body=urlencode(form).encode()))


def get(root: Path, url: str, cookie: str | None = None) -> Response:
    response = respond(root, url, cookie)
    assert response.status == 200, url
    return response


def page(root: Path, url: str, cookie: str | None = None) -> str:
    response = get(root, url, cookie)
    assert response.content_type == "text/html; charset=utf-8"
    return response.body.decode("utf-8")


# Library pages


def test_index_lists_series_and_standalone_books(library: Path) -> None:
    html = page(library, "/")
    assert "The Night Saga" in html and "Jane Doe" in html
    assert "Volume 1 · read through chapter 12 · updated 2026-11-07" in html
    assert "Lone Star" in html and "finished" in html
    assert f'href="{SERIES}"' in html


def test_series_page_links_books_entities_and_marks_spoilers(library: Path) -> None:
    html = page(library, SERIES)
    assert "Volume 1: First Night" in html and "Volume 2: Second Night" in html
    assert f'href="{MIRA}"' in html and "Mira Vale" in html
    assert "Black Tower" in html and "no description" in html  # pics only, name from slug
    assert "Current: chapter 13" in html  # the notes below the front matter
    # Book 1 is still being read, so its chapter notes are a spoiler; so is book 2's reference.
    assert html.count('class="pill past"') == 2
    assert f'<a class="pill" href="{SERIES}volumes/01-first-night/metadata.md">' in html


def test_entity_page_shows_images_prompts_and_description(library: Path) -> None:
    html = page(library, MIRA)
    assert html.count("Mira Vale</h1>") == 1  # the description's own title is dropped
    assert f'<img src="{MIRA}pics/mira-portrait-v01.png"' in html
    assert "A woman with grey eyes." in html  # the image's prompt sidecar
    assert "Prompts waiting for an image" in html and "Mira, armored" in html
    assert "&lt;script&gt;" in html and "<script>" not in html


def test_newest_image_comes_first_unless_there_is_a_favorite(library: Path) -> None:
    mira = library / "books" / "jane-doe" / "night-saga" / "characters" / "mira-vale"
    v01, v03 = (mira / "pics" / f"mira-portrait-{version}.png" for version in ("v01", "v03"))
    v03.write_bytes(PNG)
    os.utime(v03, OLD_DATE)  # older than v01, even though its name sorts after it
    old, new = (f'src="{MIRA}pics/{path.name}"' for path in (v03, v01))

    def check_order(first: str, second: str) -> None:
        for url in ("/", SERIES):
            html = page(library, url)
            assert first in html and second not in html
        html = page(library, MIRA)
        assert html.index(first) < html.index(second)

    check_order(new, old)
    write(mira / "favorite.txt", "mira-portrait-v03.png\n")
    check_order(old, new)
    write(mira / "favorite.txt", "not-there.png\n")
    check_order(new, old)
    os.utime(v01, OLD_DATE)  # with the same date, the last filename comes first
    check_order(old, new)


def test_favorite_button_sets_and_removes_the_favorite(library: Path) -> None:
    mira = library / "books" / "jane-doe" / "night-saga" / "characters" / "mira-vale"
    favorite = mira / "favorite.txt"
    (mira / "pics" / "zoë & co.png").write_bytes(PNG)
    v01, zoe = f"{MIRA}pics/mira-portrait-v01.png", f"{MIRA}pics/zoë & co.png"
    pages = {v01: f"{MIRA}pics/mira-portrait-v01/", zoe: f"{MIRA}pics/zoë & co/"}
    for image, url in pages.items():  # each picture's page has the button for that picture
        html = page(library, url)
        assert f'value="{escape(image)}"><button name="favorite" value="yes">' in html
        assert MADE_FAVORITE not in html

    def choose(image: str, choice: str) -> None:
        response = post(library, FAVORITE_PATH, {"image": image, "favorite": choice})
        assert (response.status, response.header("Location")) == (303, MIRA)

    for image, name in ((v01, "mira-portrait-v01.png"), (zoe, "zoë & co.png")):
        for _ in range(2):  # a double click changes nothing more
            choose(image, "yes")
            assert favorite.read_text(encoding="utf-8") == f"{name}\n"
        html = page(library, pages[image])
        assert (f'value="{escape(image)}"><button name="favorite" value="no"') in html
        assert f'class="shown" src="{quote(image)}"' in page(library, MIRA)  # shown first
    choose(v01, "no")  # from an old tab, where v01 is still the favorite
    assert favorite.is_file()
    for _ in range(2):
        choose(zoe, "no")
        assert not favorite.exists()


@pytest.mark.parametrize("content", [
    "mira-portrait-v01.png".encode("utf-16"), "zoë.png".encode("cp1252")])
def test_unreadable_favorite_is_ignored_and_can_be_replaced(library: Path,
                                                            content: bytes) -> None:
    favorite = library / "books/jane-doe/night-saga/characters/mira-vale/favorite.txt"
    favorite.write_bytes(content)
    for url in ("/", SERIES, MIRA, f"{MIRA}pics/mira-portrait-v01.png"):
        get(library, url)
    assert MADE_FAVORITE not in page(library, MIRA)
    assert post(library, FAVORITE_PATH, FAVORITE_FORM).status == 303
    assert favorite.read_text(encoding="utf-8") == "mira-portrait-v01.png\n"
    assert MADE_FAVORITE in page(library, MIRA)


def test_favorite_can_change_while_other_requests_run(library: Path) -> None:
    app = App(library)  # shared, like on the server
    add, remove = (
        Request.parse("POST", FAVORITE_PATH,
                      body=urlencode({**FAVORITE_FORM, "favorite": choice}).encode())
        for choice in ("yes", "no"))
    view = Request.parse("GET", MIRA)
    with ThreadPoolExecutor(max_workers=8) as pool:
        for _ in range(25):
            assert app.handle(add).status == 303
            requests = [view, remove, view, remove, view, view]  # a double click, and images
            statuses = [response.status for response in pool.map(app.handle, requests)]
            assert statuses == [200, 303, 200, 303, 200, 200]
            assert not list(library.rglob("favorite.txt"))


@pytest.mark.parametrize("form", [
    {},
    {"image": f"{MIRA}pics/mira-portrait-v01.png"},
    {"image": f"{MIRA}pics/mira-portrait-v01.png", "favorite": "maybe"},
    {"image": f"{MIRA}pics/not-there.png", "favorite": "yes"},
    {"image": f"{MIRA}pics/mira-portrait-v01.prompt.md", "favorite": "yes"},
    {"image": f"{MIRA}pics/../pics/mira-portrait-v01.png", "favorite": "yes"},
])
def test_only_images_the_scan_found_can_be_favorites(library: Path, form: dict[str, str]) -> None:
    assert post(library, FAVORITE_PATH, form).status == 400
    assert not list(library.rglob("favorite.txt"))


def test_images_are_served_with_their_type(library: Path) -> None:
    png = get(library, MIRA + "pics/mira-portrait-v01.png")
    assert (png.content_type, png.body) == ("image/png", PNG)
    jpeg = get(library, SERIES + "locations/black-tower/pics/black-tower-v01.jpg")
    assert jpeg.content_type == "image/jpeg"


def test_notes_past_progress_are_behind_a_warning(library: Path) -> None:
    reference = page(library, SERIES + "volumes/02-second-night/reference.md")
    assert '<details class="spoiler">' in reference and "Volume 2 is past" in reference
    assert "<table>" in reference
    chapters = page(library, SERIES + "volumes/01-first-night/chapters.md")
    assert '<details class="spoiler">' in chapters
    metadata = page(library, SERIES + "volumes/01-first-night/metadata.md")
    assert '<details class="spoiler">' not in metadata and "First Night" in metadata
    finished = page(library, "/books/jane-doe/standalone/lone-star/chapters.md")
    assert '<details class="spoiler">' not in finished and "Lone Star — Chapter Notes" in finished


def test_review_is_listed_and_hidden_like_the_memory(library: Path) -> None:
    series = library / "books" / "jane-doe" / "night-saga"
    write(series / "volumes" / "02-second-night" / "review.md", "# Review: Second Night\n")
    write(library / "books" / "jane-doe" / "standalone" / "lone-star" / "review.md",
          "# Review: Lone Star\n\n- Rating: 4.5/5 ★★★★½\n")
    html = page(library, SERIES)
    review = f'href="{SERIES}volumes/02-second-night/review.md"'
    assert re.search(rf'{re.escape(review)} title="Past your reading progress">'
                     r"<svg[^>]*>.*?</svg>Review</a>", html)
    unread = page(library, SERIES + "volumes/02-second-night/review.md")
    assert '<details class="spoiler">' in unread and "Volume 2 is past" in unread
    finished = page(library, "/books/jane-doe/standalone/lone-star/review.md")
    assert '<details class="spoiler">' not in finished and "★★★★½" in finished


def test_broken_progress_shows_an_error_and_hides_every_memory_note(library: Path) -> None:
    write(library / "books" / "jane-doe" / "night-saga" / "reading-progress.md",
          "---\nvolume: one\nstatus: reading\n---\n")
    html = page(library, SERIES)
    assert "Could not read the reading progress" in html
    assert html.count('class="pill past"') == 2
    chapters = page(library, SERIES + "volumes/01-first-night/chapters.md")
    assert '<details class="spoiler">' in chapters


@pytest.mark.parametrize("url", [
    SERIES + "volumes/01-first-night/book.txt",
    SERIES + "volumes/01-first-night/source.epub",
    SERIES + "volumes/01-first-night/book-html/OEBPS/c1.xhtml",
    SERIES + "reading-progress.md",
    MIRA + "description.md",
    MIRA + "pics/mira-portrait-v01.prompt.md",
    "/../library/books/",
    "/books/jane-doe/night-saga/%2e%2e/%2e%2e/%2e%2e/",
    "/C:/Windows/win.ini",
    "/static/../app.py",
    "/static/%2e%2e/app.py",
    "/static/missing.css",
    "/nope",
])
def test_only_discovered_pages_and_files_are_served(library: Path, url: str) -> None:
    assert respond(library, url).status == 404


def test_folder_without_trailing_slash_redirects(library: Path) -> None:
    response = respond(library, SERIES.rstrip("/"))
    assert (response.status, response.header("Location")) == (301, SERIES)


def test_non_ascii_names_round_trip(library: Path) -> None:
    write(library / "books" / "jane-doe" / "night-saga" / "characters" / "zoë" / "description.md",
          "# Zoë\n")
    link = quote(SERIES + "characters/zoë/")
    assert f'href="{link}"' in page(library, SERIES)
    assert "<h1>Zoë</h1>" in page(library, link)


def test_other_methods_are_refused(library: Path) -> None:
    assert post(library, SERIES, {}).status == 405


# Rejected images


def reject(library: Path, monkeypatch: pytest.MonkeyPatch, rejection: Rejection) -> str:
    """Reject an image of Mira with book-library sidecar reject; return its folder's URL."""
    monkeypatch.chdir(library)
    monkeypatch.setattr(rejects, "skill_version", lambda: "abc1234")
    image = Path("_incoming", "images", "mira-portrait-v02.png")
    image.parent.mkdir(parents=True)
    image.write_bytes(REJECTED_PNG)
    pics = Path("books", "jane-doe", "night-saga", "characters", "mira-vale", "pics")
    folder = rejects.reject(pics / "mira-portrait-v02.prompt.md", image, rejection,
                            LIBRARY).folder
    return f"/{folder.relative_to(library).as_posix()}/"


def respond_with_rejected(root: Path, url: str) -> Response:
    return App(root, rejected=True).handle(Request.parse("GET", url))


def page_with_rejected(root: Path, url: str) -> str:
    response = respond_with_rejected(root, url)
    assert response.status == 200, url
    return response.body.decode("utf-8")


def test_rejected_images_are_hidden_by_default(
    library: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = reject(library, monkeypatch, Rejection())
    for url in ("/", SERIES, MIRA):
        assert "rejected" not in page(library, url).lower()
    for url in ("/_rejected/", REJECTED, REJECTED_MIRA, folder + "image.png",
                folder + "prompt.md"):
        assert respond(library, url).status == 404


def test_rejected_images_have_a_page_of_their_own_that_every_footer_links_to(
    library: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = reject(library, monkeypatch, Rejection())
    link = '<a class="rejected-link" href="/_rejected/">Rejected images (1)</a>'
    for url in ("/", SERIES):  # Wall's picture pages have no footer, as on its board
        html = page_with_rejected(library, url)
        assert link in html and html.count("/_rejected/\"") == 1, url  # in the footer only
    every = page_with_rejected(library, "/_rejected/")
    assert "<h1>Rejected images</h1>" in every and "1 rejected image · 1 entry" in every
    assert "Lone Star" not in every.split("<main>")[1]  # it has no rejected images
    assert f'<a href="{REJECTED}">The Night Saga</a>' in every
    assert "Jane Doe · 1 rejected image · 1 character<" in every
    assert f'<a class="rejected-card" href="{REJECTED_MIRA}">' in every
    assert "Character · 1 rejected image<" in every and f'src="{folder}image.png"' in every


def test_rejected_images_are_organized_like_the_library(
    library: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = reject(library, monkeypatch, Rejection())
    tower = library / "_rejected/jane-doe/night-saga/locations/black-tower"
    for name in ("tower-v01-12345678", "tower-v02-12345678"):
        (tower / name).mkdir(parents=True)
        (tower / name / "image.png").write_bytes(PNG)
    os.utime(tower / "tower-v02-12345678" / "image.png", OLD_DATE)

    html = page_with_rejected(library, REJECTED)
    assert "<h1>The Night Saga</h1>" in html
    characters, locations = html.split('<h2 id="characters">')[1].split('<h2 id="locations">')
    assert f'<a class="rejected-card" href="{REJECTED_MIRA}">' in characters
    assert "Mira Vale" in characters and "1 rejected image<" in characters
    assert f'<a class="rejected-card" href="{REJECTED}locations/black-tower/">' in locations
    assert "Black Tower" in locations and "2 rejected images<" in locations
    assert "tower-v01-" in locations and "tower-v02-" not in locations  # the newest image
    assert Path(folder).name + " ·" not in html  # the details are on the entities' own pages

    entity = page_with_rejected(library, REJECTED_MIRA)
    assert "<h1>Mira Vale</h1>" in entity and "tower" not in entity
    for link in ('"/"', '"/_rejected/"', f'"{REJECTED}"', f'"{REJECTED}#characters"'):
        assert f"<a href={link}>" in entity  # the breadcrumbs
    assert f'<a class="pill" href="{SERIES}">' in html  # the links back to the normal pages
    assert f'<a class="pill" href="{MIRA}">' in entity


def test_rejected_entity_page_shows_why_and_the_prompt(
    library: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rejection = Rejection(reason="Hand: looks <b>wrong</b>", note="Six fingers")
    folder = reject(library, monkeypatch, rejection)
    html = page_with_rejected(library, REJECTED_MIRA)
    assert f'<img src="{folder}image.png"' in html
    assert f"{Path(folder).name} · rejected 20" in html
    assert "<dt>Your reason</dt><dd>Hand: looks &lt;b&gt;wrong&lt;/b&gt;</dd>" in html
    assert "<dt>Agent&#x27;s notes</dt><dd>Six fingers</dd>" in html
    assert "<dt>Skill version when rejected</dt><dd>abc1234</dd>" in html
    assert "Mira, armored" in html
    assert "<h2>Rejection</h2>" not in html  # shown above the prompt instead

    image = respond_with_rejected(library, folder + "image.png")
    assert (image.status, image.content_type, image.body) == (200, "image/png", REJECTED_PNG)
    for url in (folder, folder + "prompt.md", "/_rejected/.gitignore"):
        assert respond_with_rejected(library, url).status == 404


def test_entity_page_links_to_its_rejected_images(
    library: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = reject(library, monkeypatch, Rejection())
    html = page_with_rejected(library, MIRA)
    assert f'href="{REJECTED_MIRA}">1 rejected image</a>' in html
    assert folder not in html  # the images themselves are only on the other page
    tower = page_with_rejected(library, SERIES + "locations/black-tower/")
    assert "rejected image" not in tower


def test_rejected_images_of_renamed_or_removed_books_are_still_shown(library: Path) -> None:
    book = library / "_rejected" / "john-roe" / "standalone" / "old-book"
    folder = book / "entities" / "characters" / "zoë" / "zoë-v01-12345678"
    folder.mkdir(parents=True)
    (folder / "image.webp").write_bytes(b"WEBP")
    write(folder / "prompt.md", "# Image prompt: no rejection details\n")
    url = quote("/_rejected/john-roe/standalone/old-book/")
    every = page_with_rejected(library, "/_rejected/")
    assert f'href="{url}"' in every and "Old Book" in every and "John Roe" in every
    entity_url = url + quote("entities/characters/zoë/")
    html = page_with_rejected(library, url)
    assert f'href="{entity_url}"' in html and "Zoë" in html
    entity = page_with_rejected(library, entity_url)
    assert "<h1>Zoë</h1>" in entity
    assert "no rejection details" in entity and "<dl>" not in entity
    assert 'class="pill"' not in html + entity  # no links to normal pages, as there are none
    image = respond_with_rejected(library, quote(f"/{folder.relative_to(library).as_posix()}"
                                                 "/image.webp"))
    assert (image.status, image.body) == (200, b"WEBP")


def test_no_rejected_images(library: Path) -> None:
    assert ">Rejected images (0)</a>" in page_with_rejected(library, "/")
    assert "No rejected images." in page_with_rejected(library, "/_rejected/")
    # If book-library sidecar reject is stopped partway, it can leave a temporary folder behind.
    unfinished = library / "_rejected" / "tmp-12345678"
    unfinished.mkdir(parents=True)
    (unfinished / "image.png").write_bytes(PNG)
    assert "No rejected images." in page_with_rejected(library, "/_rejected/")


def test_rejected_images_are_shown_even_without_books(tmp_path: Path) -> None:
    (tmp_path / "books").mkdir()
    folder = tmp_path / "_rejected" / "jane-doe" / "night-saga" / "objects" / "ring" / "ring-v01-1"
    folder.mkdir(parents=True)
    (folder / "image.png").write_bytes(PNG)
    assert "No books yet" in page_with_rejected(tmp_path, "/")
    assert f'href="{REJECTED}"' in page_with_rejected(tmp_path, "/_rejected/")
    entity = page_with_rejected(tmp_path, REJECTED + "objects/ring/")
    assert "ring-v01-1" in entity and "Prompt" not in entity  # it has no prompt.md


@pytest.mark.parametrize("options, expected", [([], False), (["--rejected"], True)])
def test_the_command_shows_rejected_images_only_when_asked(
    library: Path, monkeypatch: pytest.MonkeyPatch, options: list[str], expected: bool
) -> None:
    apps: list[App] = []

    def stop(app: App, port: int) -> ThreadingHTTPServer:
        apps.append(app)
        raise OSError("not starting a server in this test")

    monkeypatch.setattr(view_server, "make_server", stop)
    assert main([str(library), "--no-browser", *options]) == 2
    assert [app.rejected for app in apps] == [expected]


# Static files and palettes


def test_stylesheet_and_icon_are_served(library: Path) -> None:
    css = get(library, "/static/style.css")
    assert css.content_type == "text/css; charset=utf-8" and b"var(--bg)" in css.body
    assert get(library, "/static/icon.svg").content_type == "image/svg+xml"
    html = page(library, "/")
    assert '<link rel="stylesheet" href="/static/style.css">' in html


def test_pages_use_the_default_palette_without_a_cookie(library: Path) -> None:
    html = page(library, SERIES).replace("&amp;", "&")
    default = next(p for p in PALETTES if p.key == DEFAULT_PALETTE)
    assert f'data-palette="{DEFAULT_PALETTE}"' in html
    assert f"<summary>Palette: {default.name} · Auto</summary>" in html
    for palette in PALETTES:  # the menu offers every palette, marking the current one
        pressed = "true" if palette is default else "false"
        assert (f'value="{palette.key}" aria-pressed="{pressed}">{palette.name}</button>'
                in html)
    assert f'<input type="hidden" name="next" value="{SERIES}">' in html


def test_choosing_a_palette_sets_a_cookie_and_returns_to_the_page(library: Path) -> None:
    response = post(library, PALETTE_PATH, {"palette": "midnight", "next": MIRA})
    assert (response.status, response.header("Location")) == (303, MIRA)
    cookie = response.header("Set-Cookie") or ""
    assert cookie.startswith(f"{PALETTE_COOKIE}=midnight;") and "Path=/" in cookie
    midnight = next(p for p in PALETTES if p.key == "midnight")
    html = page(library, MIRA, cookie=f"{PALETTE_COOKIE}=midnight")
    assert 'data-palette="midnight"' in html and midnight.dark.accent in html


@pytest.mark.parametrize("target", ["//evil.example/", "https://evil.example/", "\\\\evil", ""])
def test_the_palette_picker_only_returns_to_this_site(library: Path, target: str) -> None:
    response = post(library, PALETTE_PATH, {"palette": "velvet", "next": target})
    assert response.header("Location") == "/"


def test_unknown_palettes_are_refused_or_ignored(library: Path) -> None:
    assert post(library, PALETTE_PATH, {"palette": "neon"}).status == 400
    html = page(library, "/", cookie=f"{PALETTE_COOKIE}=neon")
    assert f'data-palette="{DEFAULT_PALETTE}"' in html


# The server and the command


@pytest.fixture
def server(library: Path) -> Iterator[ThreadingHTTPServer]:
    server = make_server(App(library), 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield server
    server.shutdown()
    server.server_close()
    thread.join()


def test_server_serves_pages(server: ThreadingHTTPServer) -> None:
    with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}/", timeout=10) as reply:
        assert reply.status == 200
        assert "The Night Saga" in reply.read().decode("utf-8")


def send_form(server: ThreadingHTTPServer, path: str, form: dict[str, str],
              origin: str | None) -> http.client.HTTPResponse:
    headers = {"Content-Type": "application/x-www-form-urlencoded"}
    if origin is not None:
        headers["Origin"] = origin.replace("PORT", str(server.server_port))
    connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
    try:
        connection.request("POST", path, urlencode(form), headers)
        reply = connection.getresponse()
        reply.read()
        return reply
    finally:
        connection.close()


@pytest.mark.parametrize("origin", ["http://127.0.0.1:PORT", "http://localhost:PORT"])
def test_server_accepts_its_own_forms(server: ThreadingHTTPServer, library: Path,
                                      origin: str) -> None:
    reply = send_form(server, PALETTE_PATH, {"palette": "graphite", "next": "/"}, origin)
    assert reply.status == 303
    assert (reply.getheader("Set-Cookie") or "").startswith(f"{PALETTE_COOKIE}=graphite;")
    assert send_form(server, FAVORITE_PATH, FAVORITE_FORM, origin).status == 303
    assert len(list(library.rglob("favorite.txt"))) == 1


@pytest.mark.parametrize("origin", [
    None, "null", "https://evil.example", "http://evil.example:PORT", "http://127.0.0.1:1",
    "http://127.0.0.1", "https://127.0.0.1:PORT"])
def test_server_refuses_forms_from_other_sites(server: ThreadingHTTPServer, library: Path,
                                               origin: str | None) -> None:
    assert send_form(server, FAVORITE_PATH, FAVORITE_FORM, origin).status == 403
    assert not list(library.rglob("favorite.txt"))


@pytest.mark.parametrize("host, status", [
    ("127.0.0.1:PORT", 200), ("localhost:PORT", 200),
    ("evil.example:PORT", 403), ("evil.example", 403), ("127.0.0.1:1", 403), ("", 403)])
def test_server_answers_only_at_its_own_address(server: ThreadingHTTPServer, host: str,
                                                status: int) -> None:
    connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
    try:
        for url in ("/", f"{MIRA}pics/mira-portrait-v01.png"):
            connection.request("GET", url,
                               headers={"Host": host.replace("PORT", str(server.server_port))})
            reply = connection.getresponse()
            body = reply.read()
            assert reply.status == status
            assert status == 200 or body == b"Open book-view at the address it printed"
    finally:
        connection.close()


def test_own_site_has_no_port_on_the_default_one() -> None:
    assert _origins(80) == {"http://127.0.0.1", "http://localhost"}


def test_main_rejects_a_folder_without_books(tmp_path: Path,
                                             capsys: pytest.CaptureFixture[str]) -> None:
    assert main([str(tmp_path), "--no-browser"]) == 2
    assert "has no books/ folder" in capsys.readouterr().err

"""The frame, the layouts and the static files both viewers share: every page in every
layout, the layout cookie, escaping, no script, fonts and image sizes."""

from __future__ import annotations

import os
import re
import shutil
from pathlib import Path
from urllib.parse import urlencode

import pytest
from PIL import Image, features

from book_companion.view.app import App as BookApp
from gallery.app import App as GalleryApp
from helpers import gallery_sidecar, write
from image_catalog.view import assets
from image_catalog.view.app import App
from image_catalog.view.frame import LAYOUT_PATH
from image_catalog.view.layouts import BUILT, DEFAULT, Layout, find_layout
from image_catalog.view.scan import ORIENTATION, image_size
from image_catalog.view.web import Request, Response

EXAMPLES = Path(__file__).parent.parent / "examples"
SCRIPT = re.compile(r"<script|\son\w+\s*=|javascript:", re.IGNORECASE)
HTML = "text/html; charset=utf-8"
DRAGONS = "/gallery/dragons/"


def apps() -> list[App]:
    return [GalleryApp(EXAMPLES / "gallery", rejected=True),
            BookApp(EXAMPLES / "library", rejected=True)]


def get(app: App, url: str, cookie: str | None = None) -> Response:
    return app.handle(Request.parse("GET", url, cookie))


def post(app: App, form: dict[str, str]) -> Response:
    return app.handle(Request.parse("POST", LAYOUT_PATH, body=urlencode(form).encode()))


@pytest.mark.parametrize("app", apps(), ids=["gallery", "library"])
@pytest.mark.parametrize("layout", BUILT)
def test_every_page_is_served_in_every_layout_without_a_script(app: App,
                                                               layout: Layout) -> None:
    for url in app.routes():
        response = get(app, url, f"{app.layout_cookie}={layout}")
        assert response.status == 200, url
        if response.content_type == HTML:
            html = response.body.decode("utf-8")
            assert f'data-layout="{layout}"' in html, url
            assert not SCRIPT.search(html), url


def test_no_static_file_has_a_script() -> None:
    for name, body in assets.every():
        if name.endswith((".css", ".svg")):
            assert not SCRIPT.search(body.decode("utf-8")), name


# The layout cookie, like the palette's


def test_the_layout_cookie_is_each_viewers_own() -> None:
    assert [app.layout_cookie for app in apps()] == ["gallery-view-layout", "book-view-layout"]


@pytest.mark.parametrize("app", apps(), ids=["gallery", "library"])
def test_pages_offer_the_built_layouts_and_mark_the_current_one(app: App) -> None:
    html = get(app, "/").body.decode("utf-8")
    switch = html.split('<form class="layout-switch"')[1].split("</form>")[0]
    assert 'action="/layout"' in switch and '<input type="hidden" name="next" value="/">' in switch
    for layout in BUILT:
        pressed = "true" if layout is DEFAULT else "false"
        assert (f'name="layout" value="{layout}" aria-pressed="{pressed}">{layout.label}</button>'
                in switch)
    assert not [layout for layout in Layout if layout not in BUILT
                and f'value="{layout}"' in switch]


@pytest.mark.parametrize("app", apps(), ids=["gallery", "library"])
def test_choosing_a_layout_sets_a_cookie_and_returns_to_the_page(app: App) -> None:
    response = post(app, {"layout": "wall", "next": "/all/"})
    assert (response.status, response.header("Location")) == (303, "/all/")
    cookie = response.header("Set-Cookie") or ""
    assert cookie.startswith(f"{app.layout_cookie}=wall;") and "Path=/" in cookie


@pytest.mark.parametrize("target", ["//evil.example/", "https://evil.example/", "\\\\evil", ""])
def test_the_layout_switch_only_returns_to_this_site(target: str) -> None:
    response = post(apps()[0], {"layout": "wall", "next": target})
    assert response.header("Location") == "/"


@pytest.mark.parametrize("layout", ["neon", "", *[layout for layout in Layout
                                                  if layout not in BUILT]])
def test_unknown_or_unbuilt_layouts_are_refused_or_ignored(layout: str) -> None:
    app = apps()[0]
    assert post(app, {"layout": layout, "next": "/"}).status == 400
    assert find_layout(layout) is None
    html = get(app, "/", f"{app.layout_cookie}={layout}").body.decode("utf-8")
    assert f'data-layout="{DEFAULT}"' in html


# Escaping


@pytest.mark.parametrize("layout", BUILT)
def test_names_and_sidecar_titles_are_only_text(tmp_path: Path, layout: Layout) -> None:
    root = shutil.copytree(EXAMPLES / "gallery", tmp_path / "gallery-root")
    write(root / "gallery" / "dragons" / "description.md", '# Fire & "Ash" <b>\n')
    pics = root / "gallery" / "dragons" / "ember-wyrm" / "pics"
    write(pics / "ember-wyrm-v01.prompt.md", gallery_sidecar('Wyrm "hot" <i>'))
    (pics / "ember-wyrm-v01.png").write_bytes(b"\x89PNG\r\n\x1a\nfake png")
    app = GalleryApp(root)
    pages = [get(app, url, f"{app.layout_cookie}={layout}").body.decode("utf-8") for url in
             ("/", "/all/", DRAGONS, DRAGONS + "ember-wyrm/",
              DRAGONS + "ember-wyrm/pics/ember-wyrm-v01/")]
    every = "".join(pages)
    assert "<b>" not in every and "<i>" not in every
    assert "Fire &amp; &quot;Ash&quot; &lt;b&gt;" in pages[2]
    assert 'alt="Ember Wyrm: Wyrm &quot;hot&quot; &lt;i&gt;"' in pages[4]


# Fonts


FONT_FACE = re.compile(r"@font-face\s*{[^}]*}")
FONT_URL = re.compile(r"url\(([^)]+)\)")


def test_every_font_is_served_as_woff2_with_its_license() -> None:
    css = dict(assets.every())["style.css"].decode("utf-8")
    faces = FONT_FACE.findall(css)
    assert faces and not re.search(r"https?:", css)  # never asks another site
    files = {url.strip("'\"") for face in faces for url in FONT_URL.findall(face)}
    assert files and all(name.startswith("fonts/") for name in files)
    for name in files:
        loaded = assets.load(assets.url(name))
        assert loaded is not None, name
        body, content_type = loaded
        assert content_type == "font/woff2" and body.startswith(b"wOF2"), name
    for family in {name.split("/")[1] for name in files}:
        license_file = assets.load(assets.url(f"fonts/{family}/OFL.txt"))
        assert license_file is not None and b"SIL OPEN FONT LICENSE" in license_file[0].upper()


@pytest.mark.parametrize("path", ["/static/fonts/../style.css", "/static/fonts/",
                                  "/static/fonts/inter", "/static/../pyproject.toml"])
def test_only_static_files_are_served(path: str) -> None:
    assert assets.load(path) is None


# Image sizes


FORMATS = ["PNG", "JPEG", "WEBP"] + (["AVIF"] if features.check("avif") else [])


@pytest.mark.parametrize("kind", FORMATS)
def test_image_sizes_come_from_the_header(tmp_path: Path, kind: str) -> None:
    path = tmp_path / f"picture.{kind.lower()}"
    Image.new("RGB", (64, 40)).save(path, kind)
    assert image_size(path) == (64, 40)


def turned(path: Path, kind: str, orientation: int | bytes) -> Path:
    """A 64 by 40 picture whose EXIF orientation is `orientation`, or a damaged EXIF."""
    exif = Image.Exif()
    exif[ORIENTATION] = orientation
    data = orientation if isinstance(orientation, bytes) else exif.tobytes()
    Image.new("RGB", (64, 40)).save(path, kind, exif=data)
    return path


@pytest.mark.parametrize("kind", [kind for kind in FORMATS if kind != "WEBP"])
@pytest.mark.parametrize(("orientation", "size"), [(3, (64, 40)), (6, (40, 64)),
                                                    (8, (40, 64))])
def test_an_image_turned_by_its_exif_has_the_size_it_is_shown_at(
        tmp_path: Path, kind: str, orientation: int, size: tuple[int, int]) -> None:
    path = turned(tmp_path / f"picture.{kind.lower()}", kind, orientation)
    assert image_size(path) == size


def test_browsers_show_a_webp_as_stored_whatever_its_exif_says(tmp_path: Path) -> None:
    path = turned(tmp_path / "picture.webp", "WEBP", 6)
    with Image.open(path) as opened:
        assert opened.getexif().get(ORIENTATION) == 6
    assert image_size(path) == (64, 40)


@pytest.mark.parametrize("kind", ["PNG", "JPEG"])  # Pillow writes no damaged EXIF to AVIF
def test_a_damaged_exif_shows_the_image_as_stored(tmp_path: Path, kind: str) -> None:
    path = turned(tmp_path / f"picture.{kind.lower()}", kind, b"Exif\x00\x00not a TIFF")
    assert image_size(path) == (64, 40)


def test_an_image_size_is_read_again_only_when_the_file_changes(tmp_path: Path) -> None:
    path = tmp_path / "picture.png"
    Image.new("RGB", (64, 40)).save(path)
    status = path.stat()
    assert image_size(path) == (64, 40)
    Image.new("RGB", (30, 20)).save(path)
    os.utime(path, ns=(status.st_atime_ns, status.st_mtime_ns))  # a same-looking change ...
    if path.stat().st_size == status.st_size:
        assert image_size(path) == (64, 40)  # ... is not read again
    os.utime(path, ns=(status.st_atime_ns, status.st_mtime_ns + 1_000_000_000))
    assert image_size(path) == (30, 20)


def test_an_unreadable_image_has_no_size(tmp_path: Path) -> None:
    assert image_size(write(tmp_path / "broken.png", "not a picture")) is None
    assert image_size(tmp_path / "missing.png") is None


# The palette over images


def luminance(red: float, green: float, blue: float) -> float:
    def channel(value: float) -> float:
        s = value / 255
        return s / 12.92 if s <= 0.04045 else ((s + 0.055) / 1.055) ** 2.4
    return 0.2126 * channel(red) + 0.7152 * channel(green) + 0.0722 * channel(blue)


def test_text_over_images_is_readable_even_over_white() -> None:
    """A tile's caption and badge sit on black scrims; over a white image, the scrim where
    the text is must still give 4.5:1."""
    css = dict(assets.every())["style.css"].decode("utf-8")
    caption = css.split(".tile .caption {")[1].split("}")[0]
    badge = css.split(".tile .badge {")[1].split("}")[0]
    held = float(re.findall(r"rgb\(0 0 0 / ([.\d]+)\) 60%", caption)[0])
    darkest_text = float(re.findall(r"rgb\(0 0 0 / ([.\d]+)\);", badge)[0])
    for alpha, text in ((held, (0xE4, 0xE4, 0xE7)), (darkest_text, (255, 255, 255))):
        grey = 255 * (1 - alpha)
        ratio = (luminance(*text) + 0.05) / (luminance(grey, grey, grey) + 0.05)
        assert ratio >= 4.5, (alpha, text, ratio)

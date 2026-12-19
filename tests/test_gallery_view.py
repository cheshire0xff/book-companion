"""gallery view: the pages and files it serves from a small gallery."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from urllib.parse import urlencode

import pytest

from gallery.app import App
from gallery.catalog import GALLERY
from gallery.cli import main
from helpers import gallery_sidecar, write
from image_catalog import rejects
from image_catalog.rejects import Rejection
from image_catalog.view import server as view_server
from image_catalog.view.parts import FAVORITE_PATH
from image_catalog.view.web import Request, Response

PNG = b"\x89PNG\r\n\x1a\nfake png"
DRAGONS = "/gallery/dragons/"
WYRM = DRAGONS + "ember-wyrm/"
REACH = "/gallery/ashen-reach/"
KAELA = REACH + "kaela-thorn/"
ALL = "/all/"
NEW_DATE = (2_000_000_000, 2_000_000_000)  # for os.utime: a file date in 2033


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """A theme without a description and a world with one. The ember wyrm's v01 has the
    newest file date but the oldest Prepared date."""
    root = tmp_path / "gallery-root"
    pics = root / "gallery" / "dragons" / "ember-wyrm" / "pics"
    for version, prepared in (("v01", "2026-11-01"), ("v02", "2026-12-01"),
                              ("v03", "unknown")):
        write(pics / f"ember-wyrm-{version}.prompt.md",
              gallery_sidecar(f"Ember wyrm {version}", prepared=prepared))
        (pics / f"ember-wyrm-{version}.png").write_bytes(PNG)
    os.utime(pics / "ember-wyrm-v01.png", NEW_DATE)
    write(pics / "ember-wyrm-v04.prompt.md", gallery_sidecar("Ember wyrm, waiting"))

    reach = root / "gallery" / "ashen-reach"
    write(reach / "description.md", "# The Ashen Reach\n\nGrey plains <script>x</script>.\n")
    kaela = reach / "kaela-thorn"
    write(kaela / "description.md", "# Kaela Thorn\n\n- A dark-red cloak.\n")
    write(kaela / "pics" / "kaela-v01.prompt.md", gallery_sidecar("Kaela", prepared="2026-11-15"))
    (kaela / "pics" / "kaela-v01.jpg").write_bytes(b"JPEG")
    write(reach / "empty-idea" / "notes.txt", "a folder with neither pics/ nor a description")
    write(root / "_incoming" / "images" / "ember-wyrm-v04.png", "waiting")
    write(root / "_originals" / "gallery" / "dragons" / "ember-wyrm" / "pics" / "x.png", "o")
    write(root / "gallery.toml", "[images]\n")
    return root


def get(root: Path, url: str, rejected: bool = False) -> Response:
    return App(root, rejected).handle(Request.parse("GET", url))


def page(root: Path, url: str, rejected: bool = False) -> str:
    response = get(root, url, rejected)
    assert response.status == 200, url
    return response.body.decode()


def post(root: Path, url: str, form: dict[str, str]) -> Response:
    return App(root).handle(Request.parse("POST", url, body=urlencode(form).encode()))


def newest_names(root: Path, url: str = "/") -> list[str]:
    """The filenames of the images a page's main part shows, in order."""
    main = page(root, url).split("<main>")[1]
    sources = [part.split('"')[0] for part in main.split('src="')[1:]]
    return list(dict.fromkeys(source.rsplit("/", 1)[1] for source in sources))


def test_home_shows_the_newest_images_by_their_prepared_dates(root: Path) -> None:
    assert newest_names(root) == ["ember-wyrm-v02.png", "kaela-v01.jpg", "ember-wyrm-v01.png",
                                  "ember-wyrm-v03.png"]  # Prepared unknown: last
    html = page(root, "/")
    days = [html.index(f'<h2 class="eyebrow">{day} <span>· 1 image</span>')
            for day in ("1 December 2026", "15 November 2026", "1 November 2026", "Undated")]
    assert days == sorted(days)
    assert f'href="{WYRM}pics/ember-wyrm-v02/"' in html  # each leads to its own page
    assert "<h1>All images</h1>" in html and "See all" not in html


def test_home_shows_the_newest_60_and_links_to_all(root: Path) -> None:
    pics = root / "gallery" / "dragons" / "hoard" / "pics"
    for number in range(1, 61):
        write(pics / f"hoard-v{number:02}.prompt.md", gallery_sidecar(f"Hoard {number}"))
        (pics / f"hoard-v{number:02}.png").write_bytes(PNG)
    assert len(newest_names(root)) == 60
    html = page(root, "/")
    assert "<h1>Newest images</h1>" in html and f'href="{ALL}">See all 64 images' in html
    assert len(newest_names(root, ALL)) == 64


def test_images_prepared_the_same_day_come_newest_file_first(root: Path) -> None:
    kaela = root / "gallery" / "ashen-reach" / "kaela-thorn" / "pics"
    write(kaela / "kaela-v02.prompt.md", gallery_sidecar("Kaela", prepared="2026-12-01"))
    (kaela / "kaela-v02.jpg").write_bytes(b"JPEG")
    os.utime(kaela / "kaela-v02.jpg", NEW_DATE)
    assert newest_names(root)[:2] == ["kaela-v02.jpg", "ember-wyrm-v02.png"]


def test_a_changed_sidecar_date_is_read_again(root: Path) -> None:
    assert newest_names(root)[0] == "ember-wyrm-v02.png"
    write(root / "gallery/dragons/ember-wyrm/pics/ember-wyrm-v03.prompt.md",
          gallery_sidecar("Ember wyrm v03, now dated", prepared="2026-12-12"))
    assert newest_names(root)[0] == "ember-wyrm-v03.png"


def test_every_listing_page_lists_the_collections(root: Path) -> None:
    for url, current in (("/", "/"), (ALL, "/"), (REACH, REACH), (DRAGONS, DRAGONS)):
        html = page(root, url)
        chips = html.split('<nav class="chips"')[1].split("</nav>")[0]
        assert chips.index("Dragons") < chips.index("The Ashen Reach")  # by name
        assert 'All <span class="n">4</span>' in chips
        assert 'Dragons <span class="n">3</span>' in chips
        assert 'The Ashen Reach <span class="n">1</span>' in chips
        assert f'href="{current}" aria-current="page"' in chips
        assert "4 images · 2 subjects · 2 collections" in html
        assert "<script" not in html


def test_an_empty_gallery_says_so(tmp_path: Path) -> None:
    (tmp_path / "gallery").mkdir()
    assert "Nothing here yet." in page(tmp_path, "/")


def test_a_collection_shows_its_description_and_subjects(root: Path) -> None:
    html = page(root, REACH)
    assert "<h1>The Ashen Reach</h1>" in html and "Grey plains" in html
    assert "&lt;script&gt;" in html and "<script>" not in html  # raw HTML is only text
    assert f'href="{KAELA}"' in html and "1 image" in html
    assert "Empty Idea" not in html  # neither pics/ nor a description: not a subject
    write(root / "gallery/ashen-reach/stormwall/description.md", "# The Stormwall\n")
    assert "no images" in page(root, REACH)
    assert "No images yet." in page(root, REACH + "stormwall/")
    assert "No images yet." not in page(root, KAELA)


def test_a_theme_needs_no_description(root: Path) -> None:
    html = page(root, DRAGONS)
    assert "<h1>Dragons</h1>" in html and "1 subject · 3 images" in html
    assert "No description" not in html


def shown(html: str) -> str:
    """The filename of the image a viewer page shows."""
    return html.split('class="shown" src="')[1].split('"')[0].rsplit("/", 1)[1]


def test_a_subject_shows_its_favorite_its_versions_and_its_waiting_prompts(root: Path) -> None:
    html = page(root, WYRM)
    assert "<h1>Ember Wyrm</h1>" in html and "No description" not in html
    assert shown(html) == "ember-wyrm-v02.png"  # the newest, without a favorite
    versions = html.split('<div class="versions">')[1].split("</div>")[0]
    links = [versions.index(f'href="{WYRM}pics/ember-wyrm-{version}/"')
             for version in ("v01", "v02", "v03")]
    assert links == sorted(links)
    assert "Prompts waiting for an image" in html and "ember-wyrm-v04.prompt.md" in html
    write(root / "gallery/dragons/ember-wyrm/favorite.txt", "ember-wyrm-v03.png\n")
    assert shown(page(root, WYRM)) == "ember-wyrm-v03.png"


def test_an_image_page_shows_its_sidecar_and_its_neighbours(root: Path) -> None:
    html = page(root, f"{WYRM}pics/ember-wyrm-v01/")
    assert shown(html) == "ember-wyrm-v01.png"
    assert '<span class="position">3 of 4</span>' in html
    assert f'href="{KAELA}pics/kaela-v01/" aria-label="Previous: Kaela Thorn"' in html
    assert f'href="{WYRM}pics/ember-wyrm-v03/" aria-label="Next: Ember Wyrm, version 3"' in html
    assert "<dt>Prepared</dt><dd>1 November 2026</dd>" in html and "<dt>Cost</dt>" not in html
    assert f'href="{WYRM}pics/ember-wyrm-v01/" aria-current="page"' in html
    assert get(root, f"{WYRM}pics/ember-wyrm-v04/").status == 404  # only a prompt so far
    kaela = page(root, f"{KAELA}pics/kaela-v01/")
    assert "A dark-red cloak." in kaela and '<h2 class="eyebrow">Description</h2>' in kaela


def test_the_favorite_button_writes_favorite_txt(root: Path) -> None:
    image = f"{WYRM}pics/ember-wyrm-v01.png"
    response = post(root, FAVORITE_PATH, {"image": image, "favorite": "yes"})
    assert response.status == 303 and response.header("Location") == WYRM
    favorite = root / "gallery" / "dragons" / "ember-wyrm" / "favorite.txt"
    assert favorite.read_text(encoding="utf-8") == "ember-wyrm-v01.png\n"
    assert post(root, FAVORITE_PATH, {"image": image, "favorite": "no"}).status == 303
    assert not favorite.exists()


@pytest.mark.parametrize("url", [
    f"{WYRM}pics/ember-wyrm-v01.prompt.md",
    f"{WYRM}pics/ember-wyrm-v04.prompt.md",
    "/_incoming/images/ember-wyrm-v04.png",
    "/_originals/gallery/dragons/ember-wyrm/pics/x.png",
    "/gallery.toml",
    f"{REACH}description.md",
    f"{REACH}empty-idea/notes.txt",
])
def test_only_what_the_scan_found_is_served(root: Path, url: str) -> None:
    assert get(root, url).status == 404


def test_images_are_served_with_their_type(root: Path) -> None:
    response = get(root, f"{KAELA}pics/kaela-v01.jpg")
    assert (response.status, response.content_type, response.body) == (200, "image/jpeg",
                                                                        b"JPEG")


def test_the_palette_cookie_is_the_gallerys_own(root: Path) -> None:
    assert App(root).cookie == "gallery-view-palette"


# Rejected images


def reject(root: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """Reject the waiting ember wyrm; return its folder's URL."""
    monkeypatch.setattr(rejects, "skill_version", lambda: "abc1234")
    rejected = rejects.reject(root / "gallery/dragons/ember-wyrm/pics/ember-wyrm-v04.prompt.md",
                              None, Rejection("Too <b>dark</b>"), GALLERY)
    return "/" + rejected.folder.relative_to(root).as_posix() + "/"


def test_rejected_images_are_hidden_by_default(root: Path,
                                               monkeypatch: pytest.MonkeyPatch) -> None:
    folder = reject(root, monkeypatch)
    for url in ("/", DRAGONS, WYRM):
        assert "rejected" not in page(root, url).lower()
    for url in ("/_rejected/", "/_rejected/dragons/", "/_rejected/dragons/ember-wyrm/",
                folder + "image.png"):
        assert get(root, url).status == 404


def test_rejected_images_are_organized_like_the_gallery(root: Path,
                                                        monkeypatch: pytest.MonkeyPatch) -> None:
    folder = reject(root, monkeypatch)
    home = page(root, "/", rejected=True)
    assert '<a class="rejected-link" href="/_rejected/">Rejected images (1)</a>' in home
    every = page(root, "/_rejected/", rejected=True)
    assert "1 rejected image · 1 subject" in every and 'href="/_rejected/dragons/"' in every
    collection = page(root, "/_rejected/dragons/", rejected=True)
    assert 'href="/_rejected/dragons/ember-wyrm/"' in collection
    assert f'href="{DRAGONS}">View in gallery' in collection
    subject = page(root, "/_rejected/dragons/ember-wyrm/", rejected=True)
    assert f'<img src="{folder}image.png"' in subject
    assert "Too &lt;b&gt;dark&lt;/b&gt;" in subject and f'href="{WYRM}">View in gallery' in subject
    assert get(root, folder + "image.png", rejected=True).body == b"waiting"
    assert 'href="/_rejected/dragons/ember-wyrm/">1 rejected image</a>' in \
        page(root, WYRM, rejected=True)


def test_rejected_images_of_a_removed_subject_are_still_shown(
    root: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    reject(root, monkeypatch)
    shutil.rmtree(root / "gallery" / "dragons")
    html = page(root, "/_rejected/dragons/ember-wyrm/", rejected=True)
    assert "<h1>Ember Wyrm</h1>" in html and "View in gallery" not in html


# The command


def test_the_command_needs_a_gallery(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["view", str(tmp_path), "--no-browser"]) == 2
    assert "has no gallery/ folder" in capsys.readouterr().err


@pytest.mark.parametrize(("options", "expected"), [([], False), (["--rejected"], True)])
def test_the_command_shows_rejected_images_only_when_asked(
    root: Path, monkeypatch: pytest.MonkeyPatch, options: list[str], expected: bool
) -> None:
    apps: list[App] = []

    def stop(app: App, port: int) -> None:
        apps.append(app)
        assert port == 8766
        raise OSError("not starting a server in this test")

    monkeypatch.setattr(view_server, "make_server", stop)
    assert main(["view", str(root), "--no-browser", *options]) == 2
    assert [app.rejected for app in apps] == [expected]

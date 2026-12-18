"""gallery export: the static site, written from a copy of the example gallery with a PNG,
an AVIF and a 16-bit greyscale PNG added."""

from __future__ import annotations

import hashlib
import re
import shutil
from pathlib import Path

import pytest
from PIL import Image, features

import image_catalog.view.export as static_export
from gallery.cli import main
from gallery.export import export
from helpers import gallery_sidecar, write
from image_catalog.errors import CatalogError
from image_catalog.view.export import MANIFEST, THUMB_QUALITY, THUMB_WIDTH, relative_url
from image_catalog.view.layouts import BUILT, Layout
from image_catalog.view.parts import count
from image_catalog.view.scan import ORIENTATION
from image_catalog.view.themes import find_palette, palette_or_default

EXAMPLE = Path(__file__).parent.parent / "examples" / "gallery"
WYRM = "gallery/dragons/ember-wyrm"
PALETTE = palette_or_default(None)
LINK = re.compile(r'\b(?:href|src)="([^"]*)"')
SRCSET = re.compile(r'\bsrcset="([^"]*)"')
PAGES = {  # the catalogue's pages, each in every layout's folder
    "", "all/", "gallery/megastructures/", "gallery/megastructures/ring-foundry/",
    "gallery/megastructures/ring-foundry/pics/ring-foundry-v01/",
    "gallery/megastructures/ring-foundry/pics/ring-foundry-v02/", "gallery/ashen-reach/",
    "gallery/ashen-reach/kaela-thorn/",
    "gallery/ashen-reach/kaela-thorn/pics/kaela-thorn-portrait-v01/", "gallery/dragons/",
    f"{WYRM}/", f"{WYRM}/pics/ember-wyrm-v01/", f"{WYRM}/pics/ember-wyrm-v02/",
    f"{WYRM}/pics/ember-wyrm-v03/"}

pytestmark = pytest.mark.skipif(not features.check("avif"), reason="Pillow without AVIF")

Capture = pytest.CaptureFixture[str]


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """The example gallery, plus a subject with a PNG, an AVIF and a 16-bit greyscale PNG."""
    root = shutil.copytree(EXAMPLE, tmp_path / "gallery-root")
    pics = root / WYRM / "pics"
    pics.mkdir(parents=True)
    picture = Image.new("RGB", (960, 640))
    picture.putdata([((x * 3) % 256, (y * 5) % 256, 128) for y in range(640) for x in range(960)])
    picture.save(pics / "ember-wyrm-v01.png")
    picture.save(pics / "ember-wyrm-v02.avif", quality=80)
    grey = Image.new("I;16", (64, 32))
    grey.putdata([x * 1000 for _ in range(32) for x in range(64)])
    grey.save(pics / "ember-wyrm-v03.png")
    for version in ("v01", "v02", "v03"):
        write(pics / f"ember-wyrm-{version}.prompt.md",
              gallery_sidecar(f"Ember wyrm {version}", prepared="2026-12-14"))
    return root


@pytest.fixture
def out(tmp_path: Path) -> Path:
    return tmp_path / "site"


def exported(out: Path) -> set[str]:
    return {path.relative_to(out).as_posix() for path in out.rglob("*") if path.is_file()}


def pages(out: Path) -> dict[str, str]:
    return {path.relative_to(out).as_posix(): path.read_text(encoding="utf-8")
            for path in out.rglob("index.html")}


def test_every_page_is_written_and_every_link_leads_to_a_file(root: Path, out: Path) -> None:
    summary = export(root, out, PALETTE)
    assert set(pages(out)) == {"index.html"} | {f"{layout}/{page}index.html"
                                                for layout in BUILT for page in PAGES}
    assert summary.pages == len(PAGES) and summary.layouts == len(BUILT)
    assert summary.images == 6
    for page, html in pages(out).items():
        folder = (out / page).parent
        sources = [source.split()[0] for srcset in SRCSET.findall(html)
                   for source in srcset.split(", ")]
        for link in LINK.findall(html) + sources:
            if link.startswith("#"):
                assert f'id="{link[1:]}"' in html, (page, link)
                continue
            assert not link.startswith(("/", "http")), (page, link)
            target = (folder / link.partition("#")[0]).resolve()
            assert target.is_relative_to(out.resolve()), (page, link)
            assert (target / "index.html" if link.endswith("/") else target).is_file(), \
                (page, link)


def test_nothing_private_or_live_is_published(root: Path, out: Path) -> None:
    export(root, out, PALETTE)
    files = exported(out)
    assert not [path for path in files
                if path.startswith(("_", "gallery/megastructures/orbital-elevator"))
                or path.endswith(".prompt.md")]
    every_page = "".join(pages(out).values())
    assert "<form" not in every_page and "Palette:" not in every_page
    assert "Prompts waiting" not in every_page and "Orbital" not in every_page
    assert "kaela-thorn-portrait-v02" not in every_page  # the rejected one
    assert "Image prompt: Ember wyrm v01" in every_page  # a kept image's prompt is shown
    assert f'data-palette="{PALETTE.key}"' in every_page
    assert ".nojekyll" in files and MANIFEST in files


def test_a_png_gets_a_web_copy_and_other_images_stay_as_they_are(root: Path,
                                                                 out: Path) -> None:
    export(root, out, PALETTE)
    pics = out / WYRM / "pics"
    html = "".join((out / "wall" / WYRM / "pics" / f"ember-wyrm-{version}" / "index.html")
                   .read_text(encoding="utf-8") for version in ("v01", "v02"))
    up = "../" * 6  # from wall/gallery/dragons/ember-wyrm/pics/ember-wyrm-v01/
    assert f'href="{up}{WYRM}/pics/ember-wyrm-v01.web.webp"' in html
    assert not (pics / "ember-wyrm-v01.png").exists()
    with Image.open(pics / "ember-wyrm-v01.web.webp") as web:
        assert web.format == "WEBP" and web.size == (960, 640)
    assert f'href="{up}{WYRM}/pics/ember-wyrm-v02.avif"' in html
    assert (pics / "ember-wyrm-v02.avif").read_bytes() == \
        (root / WYRM / "pics" / "ember-wyrm-v02.avif").read_bytes()
    jpeg = "gallery/megastructures/ring-foundry/pics/ring-foundry-v01.jpg"
    assert (out / jpeg).read_bytes() == (root / jpeg).read_bytes()
    for version in ("v01", "v02"):
        with Image.open(pics / f"ember-wyrm-{version}.thumb.webp") as thumb:
            assert thumb.size == (THUMB_WIDTH, 320)


def test_an_image_turned_by_its_exif_is_published_turned(root: Path, out: Path) -> None:
    """Browsers show it as its EXIF orientation says, so its copies are turned the same."""
    png = root / WYRM / "pics" / "ember-wyrm-v01.png"
    picture = Image.new("RGB", (960, 640), (0, 0, 255))
    picture.paste((255, 0, 0), (0, 0, 480, 320))  # its top left quarter
    exif = Image.Exif()
    exif[ORIENTATION] = 6  # shown turned a quarter clockwise
    picture.save(png, exif=exif.tobytes())
    digest = hashlib.sha256(png.read_bytes()).hexdigest()
    stale = root / "_cache" / f"{digest}-thumb{THUMB_WIDTH}-q{THUMB_QUALITY}.webp"
    stale.parent.mkdir()
    Image.new("RGB", (THUMB_WIDTH, 320)).save(stale)  # made before copies were turned
    export(root, out, PALETTE)
    pics = out / WYRM / "pics"
    with Image.open(pics / "ember-wyrm-v01.web.webp") as web:
        assert web.size == (640, 960)
    with Image.open(pics / "ember-wyrm-v01.thumb.webp") as thumb:
        assert thumb.size == (THUMB_WIDTH, 720)
        rgb = thumb.convert("RGB")
        top_left, top_right = rgb.getpixel((10, 10)), rgb.getpixel((THUMB_WIDTH - 10, 10))
    assert isinstance(top_left, tuple) and isinstance(top_right, tuple)
    assert top_left[2] > 200 > top_left[0] and top_right[0] > 200 > top_right[2]
    html = (out / "wall" / WYRM / "pics" / "ember-wyrm-v01" / "index.html").read_text(
        encoding="utf-8")
    assert 'width="640" height="960"' in html


def test_a_16_bit_greyscale_png_is_published_as_it_is(root: Path, out: Path) -> None:
    """Converting it would clip it to white, so it gets neither a web copy nor a thumbnail."""
    export(root, out, PALETTE)
    pics = out / WYRM / "pics"
    assert (pics / "ember-wyrm-v03.png").read_bytes() == \
        (root / WYRM / "pics" / "ember-wyrm-v03.png").read_bytes()
    assert not list(pics.glob("ember-wyrm-v03.*.webp"))


def test_a_second_export_encodes_and_writes_nothing(root: Path, out: Path) -> None:
    first = export(root, out, PALETTE)
    assert first.encoded == 6 and first.written == len(exported(out)) - 1  # not the manifest
    second = export(root, out, PALETTE)
    assert second.encoded == 0 and second.written == 0 and second.removed == 0
    assert (root / "_cache" / ".gitignore").is_file()


def test_exporting_again_removes_only_what_it_no_longer_produces(root: Path,
                                                                 out: Path) -> None:
    export(root, out, PALETTE)
    write(out / "CNAME", "gallery.example.org\n")
    write(out / ".git" / "config", "[core]\n")
    foundry = root / "gallery/megastructures/ring-foundry/pics"
    for name in ("ring-foundry-v02.jpg", "ring-foundry-v02.prompt.md"):
        (foundry / name).unlink()
    summary = export(root, out, PALETTE)
    assert summary.removed == 2 + len(BUILT)  # the image, its thumbnail and its pages
    files = exported(out)
    assert not [path for path in files if "ring-foundry-v02" in path]
    assert "gallery/megastructures/ring-foundry/pics/ring-foundry-v01.jpg" in files
    assert "CNAME" in files and ".git/config" in files


def test_a_subject_left_without_images_disappears_with_its_folder(root: Path,
                                                                  out: Path) -> None:
    export(root, out, PALETTE)
    shutil.rmtree(root / WYRM / "pics")
    export(root, out, PALETTE)
    assert not (out / "gallery/dragons").exists()
    assert not (out / "wall/gallery/dragons").exists()
    assert "Dragons" not in (out / "index.html").read_text(encoding="utf-8")


def test_a_file_the_export_didnt_write_is_never_overwritten(root: Path, out: Path) -> None:
    write(out / "index.html", "someone else's page")
    with pytest.raises(CatalogError, match="no export wrote it"):
        export(root, out, PALETTE)
    assert exported(out) == {"index.html"}
    assert (out / "index.html").read_text(encoding="utf-8") == "someone else's page"


def test_a_manifest_never_reaches_outside_the_folder(root: Path, out: Path,
                                                     tmp_path: Path) -> None:
    victims = [write(tmp_path / f"{name}.txt", "keep")
               for name in ("parent", "absolute", "backslash")]
    write(out / ".git" / "config", "[core]\n")
    lines = ["../parent.txt", "wall/../../parent.txt", victims[1].as_posix(),
             "..\\backslash.txt", ".git/config", ".GIT/config", "./.git/config",
             "wall/\0/index.html"]
    write(out / MANIFEST, "".join(f"{line}\n" for line in lines))
    export(root, out, PALETTE)
    assert all(victim.is_file() for victim in victims)
    assert (out / ".git" / "config").is_file()


def test_an_export_that_fails_partway_says_so_and_the_next_one_finishes_it(
        root: Path, out: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    put = static_export._put
    written: list[Path] = []

    def full_disk_on_the_fifth(target: Path, source: bytes | Path) -> None:
        written.append(target)
        if len(written) == 5:
            raise OSError("No space left on device")
        put(target, source)

    monkeypatch.setattr(static_export, "_put", full_disk_on_the_fifth)
    with pytest.raises(CatalogError, match="No space left on device"):
        export(root, out, PALETTE)
    assert exported(out)  # some of it was written
    monkeypatch.undo()
    export(root, out, PALETTE)
    assert set(pages(out)) == {"index.html"} | {f"{layout}/{page}index.html"
                                                for layout in BUILT for page in PAGES}


@pytest.mark.parametrize("inside", [".", "gallery", "gallery/dragons", "_rejected/x",
                                    "_incoming", "_originals", "_cache", ".."])
def test_the_export_stays_out_of_the_gallerys_own_folders(root: Path, inside: str) -> None:
    with pytest.raises(CatalogError):
        export(root, root / inside, PALETTE)


def test_a_folder_of_its_own_inside_the_gallery_is_fine(root: Path) -> None:
    export(root, root / "_site", PALETTE)
    assert (root / "_site" / "index.html").is_file()


@pytest.mark.parametrize(("target", "page", "expected"), [
    ("/", "/", "./"),
    ("/static/style.css", "/", "static/style.css"),
    ("/", "/gallery/dragons/", "../../"),
    ("/gallery/dragons/", "/gallery/dragons/ember-wyrm/", "../"),
    ("/gallery/dragons/ember-wyrm/pics/a%20b.png", "/gallery/dragons/ember-wyrm/",
     "pics/a%20b.png"),
    ("/#rejected", "/gallery/x/", "../../#rejected"),
])
def test_relative_urls(target: str, page: str, expected: str) -> None:
    assert relative_url(target, page) == expected


def test_the_command_writes_the_site_with_the_chosen_palette(root: Path, out: Path,
                                                             capsys: Capture) -> None:
    assert main(["export", str(out), "--gallery", str(root), "--palette", "graphite"]) == 0
    printed = capsys.readouterr().out
    layouts = count(len(BUILT), "layout")
    assert printed.startswith(f"Exported {len(PAGES)} pages in {layouts} and 6 images to ")
    assert "6 web copies and thumbnails encoded" in printed
    graphite = find_palette("graphite")
    assert graphite is not None
    assert f'data-palette="{graphite.key}"' in (out / "index.html").read_text(encoding="utf-8")


def test_the_layout_switch_leads_to_the_same_page_in_every_layout(root: Path,
                                                                  out: Path) -> None:
    export(root, out, PALETTE)
    for layout in BUILT:
        for page in PAGES:
            html = (out / layout / page / "index.html").read_text(encoding="utf-8")
            switch = html.split('<nav class="layout-switch"')[1].split("</nav>")[0]
            folder = out / layout / page
            targets = {link: (folder / link).resolve() for link in LINK.findall(switch)}
            assert {target.relative_to(out.resolve()).as_posix() + "/"
                    for target in targets.values()} == {f"{other}/{page}".replace("//", "/")
                                                        for other in BUILT}
            assert f'data-layout="{layout}"' in html and "<form" not in html


def test_the_root_page_is_the_home_page_of_the_chosen_layout(root: Path, out: Path) -> None:
    export(root, out, PALETTE)
    home = (out / "index.html").read_text(encoding="utf-8")
    assert f'data-layout="{BUILT[0]}"' in home and "<h1>All images</h1>" in home
    assert f'href="{BUILT[0]}/gallery/dragons/"' in home
    unbuilt = [layout for layout in Layout if layout not in BUILT]
    assert unbuilt  # not built yet, so --layout refuses it
    with pytest.raises(SystemExit):
        main(["export", str(out), "--gallery", str(root), "--layout", unbuilt[0]])


def test_no_page_or_static_file_has_a_script(root: Path, out: Path) -> None:
    export(root, out, PALETTE)
    for path in exported(out):
        if path.endswith((".html", ".css", ".svg")):
            text = (out / path).read_text(encoding="utf-8").lower()
            assert "<script" not in text and not re.search(r"\son\w+=", text), path


def test_the_command_needs_a_gallery(tmp_path: Path, capsys: Capture) -> None:
    assert main(["export", str(tmp_path / "site"), "--gallery", str(tmp_path)]) == 2
    assert "has no gallery/ folder" in capsys.readouterr().err


def test_the_help_says_what_is_never_published(capsys: Capture) -> None:
    with pytest.raises(SystemExit):
        main(["export", "--help"])
    text = " ".join(capsys.readouterr().out.split())
    assert "never published: rejected images" in text and MANIFEST in text

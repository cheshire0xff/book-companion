"""A catalogue's settings file, and storing images as it says: sidecar import and reject
with format = "avif", and the viewer serving what they store."""

from __future__ import annotations

import filecmp
import hashlib
import math
import subprocess
from pathlib import Path

import pytest
from PIL import Image, features

from book_companion.core.errors import BookError
from book_companion.core.sidecar import LIBRARY
from book_companion.library.check import check_library
from book_companion.library.cli import main
from book_companion.library.findings import Code
from book_companion.view.app import App
from helpers import Capture, make_library, write
from image_catalog import rejects, settings, sidecars, store
from image_catalog.rejects import Rejection
from image_catalog.settings import ImageFormat, Images, Settings
from image_catalog.view.web import Request

MIRA = "books/jane-doe/night-saga/characters/mira-vale"
ARMORED = Path(f"{MIRA}/pics/mira-armored-v01.prompt.md")
AVIF_SETTINGS = '[images]\nformat = "avif"\nquality = 80\n'

pytestmark = pytest.mark.skipif(not features.check("avif"), reason="Pillow without AVIF")


@pytest.fixture
def library(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The synthetic library, which is the current folder."""
    root = make_library(tmp_path / "library")
    monkeypatch.chdir(root)
    monkeypatch.setattr(rejects, "skill_version", lambda: "abc1234")
    return root


@pytest.fixture
def avif_library(library: Path) -> Path:
    write(library / "library.toml", AVIF_SETTINGS)
    return library


def png(size: tuple[int, int] = (64, 48), mode: str = "RGB") -> bytes:
    """A real PNG with some detail, so a broken encode would show."""
    image = Image.new(mode, size)
    image.putdata([((x * 7) % 256, (y * 11) % 256, ((x + y) * 5) % 256, 128 + x)[:len(mode)]
                   for y in range(size[1]) for x in range(size[0])])
    path = Path("_incoming", "probe.png")
    image.save(path)
    content = path.read_bytes()
    path.unlink()
    return content


def staged(library: Path, name: str, content: bytes) -> Path:
    path = library / "_incoming" / "images" / name
    path.write_bytes(content)
    return path


def all_files(root: Path) -> dict[Path, bytes]:
    return {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}


# -- the settings file ------------------------------------------------------------

def test_without_a_settings_file_images_are_stored_as_made(library: Path) -> None:
    assert settings.load(library, LIBRARY) == Settings()
    assert Settings().images == Images(format=ImageFormat.ORIGINAL, quality=80)


def test_the_settings_file_is_named_after_the_catalogue(library: Path) -> None:
    write(library / "library.toml", '[images]\nformat = "avif"\nquality = 70\n')
    assert settings.load(library, LIBRARY).images == Images(format=ImageFormat.AVIF, quality=70)
    write(library / "library.toml", '[images]\nformat = "avif"\n')
    assert settings.load(library, LIBRARY).images.quality == 80


def test_a_byte_order_mark_is_allowed(library: Path) -> None:
    (library / "library.toml").write_bytes(b"\xef\xbb\xbf" + AVIF_SETTINGS.encode())
    assert settings.load(library, LIBRARY).images.format is ImageFormat.AVIF


@pytest.mark.parametrize(("text", "error"), [
    ('[images]\nformat = "jxl"\n', r"images\.format: Input should be 'original' or 'avif'"),
    ("[images]\nquality = 0\n", r"images\.quality: Input should be greater than or equal"),
    ("[images]\nquality = 101\n", r"images\.quality: Input should be less than or equal"),
    ('[images]\nformt = "avif"\n', r"images\.formt: Extra inputs are not permitted"),
    ("[publish]\nbranch = 'gh-pages'\n", r"publish: Extra inputs are not permitted"),
    ("[images\n", "isn't valid TOML"),
])
def test_a_bad_settings_file_is_refused_naming_the_file_and_the_key(
        library: Path, text: str, error: str) -> None:
    write(library / "library.toml", text)
    with pytest.raises(BookError, match=r"library\.toml .*" + error):
        settings.load(library, LIBRARY)


def test_a_bad_settings_file_stops_an_import_before_anything_moves(library: Path) -> None:
    write(library / "library.toml", '[images]\nformat = "jxl"\n')
    staged(library, "mira-armored-v01.png", png())
    before = all_files(library)
    with pytest.raises(BookError, match="library.toml has a setting the tools can't use"):
        sidecars.import_image(ARMORED, LIBRARY)
    assert all_files(library) == before


# -- importing --------------------------------------------------------------------

def test_without_settings_an_import_is_an_exact_copy_and_makes_no_originals(
        library: Path) -> None:
    content = png()
    staged(library, "mira-armored-v01.png", content)
    imported = sidecars.import_image(ARMORED, LIBRARY)
    assert imported.image.name == "mira-armored-v01.png" and imported.original is None
    assert imported.image.read_bytes() == content
    assert not (library / "_originals").exists()


def test_with_avif_a_png_is_stored_as_avif_and_kept_in_originals(avif_library: Path) -> None:
    content = png()
    image = staged(avif_library, "mira-armored-v01.png", content)
    sidecar_before = (avif_library / ARMORED).read_bytes()
    imported = sidecars.import_image(ARMORED, LIBRARY)

    stored = avif_library / MIRA / "pics" / "mira-armored-v01.avif"
    original = avif_library / "_originals" / MIRA / "pics" / "mira-armored-v01.png"
    assert (imported.image, imported.original) == (stored, original)
    assert original.read_bytes() == content and not image.exists()
    assert not (avif_library / MIRA / "pics" / "mira-armored-v01.png").exists()
    with Image.open(stored) as avif:
        assert avif.format == "AVIF" and avif.size == (64, 48)
    assert (avif_library / ARMORED).read_bytes() == sidecar_before  # the sidecar is the same
    ignore = avif_library / "_originals" / ".gitignore"
    assert ignore.read_text(encoding="utf-8") == store.ORIGINALS_IGNORE


def test_the_originals_stay_out_of_git_and_their_own_rule_is_kept(avif_library: Path) -> None:
    subprocess.run(["git", "init", "-q"], check=True)
    staged(avif_library, "mira-armored-v01.png", png())
    sidecars.import_image(ARMORED, LIBRARY)
    status = ["git", "status", "--porcelain", "--untracked-files=all"]
    assert "_originals" not in subprocess.run(status, capture_output=True, text=True).stdout

    ignore = avif_library / "_originals" / ".gitignore"
    ignore.write_text("*.tmp\n", encoding="utf-8")
    staged(avif_library, "mira-armored-v01-take2.png", png((32, 32)))
    rejects.reject(ARMORED, None, Rejection(), LIBRARY)
    assert ignore.read_text(encoding="utf-8") == "*.tmp\n"


@pytest.mark.parametrize("name", ["mira-armored-v01.jpg", "mira-armored-v01.webp",
                                  "mira-armored-v01.avif", "mira-armored-v01.gif"])
def test_with_avif_other_images_are_stored_as_they_are(avif_library: Path, name: str) -> None:
    staged(avif_library, name, b"not converted")
    imported = sidecars.import_image(ARMORED, LIBRARY)
    assert imported.image.name == name and imported.original is None
    assert imported.image.read_bytes() == b"not converted"
    assert not (avif_library / "_originals").exists()


def test_a_png_with_transparency_keeps_it(avif_library: Path) -> None:
    staged(avif_library, "mira-armored-v01.png", png(mode="RGBA"))
    with Image.open(sidecars.import_image(ARMORED, LIBRARY).image) as avif:
        assert avif.mode == "RGBA"


def test_a_conversion_that_fails_its_check_moves_nothing(
        avif_library: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    staged(avif_library, "mira-armored-v01.png", png())
    before = all_files(avif_library)
    monkeypatch.setattr(store, "MIN_PSNR", 1000.0)
    with pytest.raises(BookError, match="differs too much from it .* nothing was stored"):
        sidecars.import_image(ARMORED, LIBRARY)
    assert all_files(avif_library) == before


def test_an_image_that_cant_be_read_moves_nothing(avif_library: Path) -> None:
    staged(avif_library, "mira-armored-v01.png", b"\x89PNG broken")
    before = all_files(avif_library)
    with pytest.raises(BookError, match="can't be read as an image"):
        sidecars.import_image(ARMORED, LIBRARY)
    assert all_files(avif_library) == before


def test_a_failed_copy_of_the_original_removes_the_avif(
        avif_library: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    staged(avif_library, "mira-armored-v01.png", png())
    monkeypatch.setattr(filecmp, "cmp", lambda *arguments, **options: False)
    with pytest.raises(BookError, match="isn't an exact copy"):
        sidecars.import_image(ARMORED, LIBRARY)
    assert not (avif_library / MIRA / "pics" / "mira-armored-v01.avif").exists()
    assert not list((avif_library / "_originals").rglob("*.png"))
    assert (avif_library / "_incoming" / "images" / "mira-armored-v01.png").exists()


def test_an_original_is_never_overwritten(avif_library: Path) -> None:
    staged(avif_library, "mira-armored-v01.png", png())
    write(avif_library / "_originals" / MIRA / "pics" / "mira-armored-v01.png", "older")
    before = all_files(avif_library)
    with pytest.raises(BookError, match="mira-armored-v01.png already exists; check it first"):
        sidecars.import_image(ARMORED, LIBRARY)
    assert all_files(avif_library) == before


def test_without_an_avif_encoder_it_says_so(
        avif_library: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    staged(avif_library, "mira-armored-v01.png", png())
    monkeypatch.setattr(features, "check", lambda feature: False)
    with pytest.raises(BookError, match="this Pillow can't write AVIF"):
        sidecars.import_image(ARMORED, LIBRARY)


def test_an_imported_avif_leaves_the_library_check_clean(avif_library: Path) -> None:
    staged(avif_library, "mira-armored-v01.png", png())
    sidecars.import_image(ARMORED, LIBRARY)
    findings = check_library(avif_library).findings
    assert not [f for f in findings if f.code in (Code.PENDING_PROMPT, Code.BAD_SIDECAR)]


def test_the_psnr_of_identical_pictures_is_infinite() -> None:
    picture = Image.new("RGB", (4, 4), (1, 2, 3))
    assert store.psnr(picture, picture.copy()) == float("inf")
    other = Image.new("RGB", (4, 4), (11, 2, 3))  # 10 off in one of three channels
    assert store.psnr(picture, other) == pytest.approx(10 * math.log10(255**2 / (100 / 3)))


# -- rejecting --------------------------------------------------------------------

def test_with_avif_a_rejected_png_is_stored_as_avif(avif_library: Path) -> None:
    content = png()
    staged(avif_library, "mira-armored-v01.png", content)
    rejected = rejects.reject(ARMORED, None, Rejection(reason="flat"), LIBRARY)

    code = hashlib.sha256(content).hexdigest()[:8]  # from the original, as before
    entity = "jane-doe/night-saga/characters/mira-vale"
    folder = avif_library / "_rejected" / entity / f"mira-armored-v01-{code}"
    original = avif_library / "_originals" / "_rejected" / entity / folder.name / "image.png"
    assert (rejected.folder, rejected.original) == (folder, original)
    assert sorted(path.name for path in folder.iterdir()) == ["image.avif", "prompt.md"]
    assert "- Image: mira-armored-v01.png\n" in (folder / "prompt.md").read_text(
        encoding="utf-8")
    assert original.read_bytes() == content
    assert not list((avif_library / "_rejected").glob("tmp-*"))


def test_a_failed_reject_leaves_no_original_behind(
        avif_library: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    image = staged(avif_library, "mira-armored-v01.png", png())

    def fail(self: Path, target: Path) -> None:
        raise OSError("locked")

    monkeypatch.setattr(Path, "rename", fail)
    with pytest.raises(OSError, match="locked"):
        rejects.reject(ARMORED, None, Rejection(), LIBRARY)
    assert image.exists() and (avif_library / ARMORED).exists()
    assert not list((avif_library / "_originals").rglob("*.png"))
    assert not list((avif_library / "_rejected").glob("**/image.*"))


def test_without_settings_a_rejected_image_is_stored_as_it_was(library: Path) -> None:
    staged(library, "mira-armored-v01.png", b"\x89PNG fake")
    rejected = rejects.reject(ARMORED, None, Rejection(), LIBRARY)
    assert rejected.original is None
    assert (rejected.folder / "image.png").read_bytes() == b"\x89PNG fake"


# -- the command and the viewer ---------------------------------------------------

def test_cli_says_where_the_original_went(avif_library: Path, capsys: Capture) -> None:
    staged(avif_library, "mira-armored-v01.png", png())
    assert main(["sidecar", "import", ARMORED.as_posix()]) == 0
    assert capsys.readouterr().out == (
        f"Imported: {MIRA}/pics/mira-armored-v01.avif\n"
        f"Original: _originals/{MIRA}/pics/mira-armored-v01.png\n")


def test_the_viewer_serves_an_avif_as_image_avif(avif_library: Path) -> None:
    staged(avif_library, "mira-armored-v01.png", png())
    stored = sidecars.import_image(ARMORED, LIBRARY).image
    response = App(avif_library).handle(Request.parse("GET", f"/{MIRA}/pics/{stored.name}"))
    assert (response.status, response.content_type) == (200, "image/avif")
    assert response.body == stored.read_bytes()


def test_a_16_bit_greyscale_png_is_stored_as_it_is(avif_library: Path) -> None:
    """Converting it would clip every value above 255 to white."""
    grey = Image.new("I;16", (32, 8))
    grey.putdata([x * 2000 for _ in range(8) for x in range(32)])
    path = staged(avif_library, "mira-armored-v01.png", b"")
    grey.save(path)
    content = path.read_bytes()
    imported = sidecars.import_image(ARMORED, LIBRARY)
    assert imported.image.suffix == ".png" and imported.original is None
    assert imported.image.read_bytes() == content


def test_an_animated_png_is_stored_as_it_is(avif_library: Path) -> None:
    """An AVIF would keep only its first frame."""
    frames = [Image.new("RGB", (16, 16), color) for color in ("red", "blue")]
    path = staged(avif_library, "mira-armored-v01.png", b"")
    frames[0].save(path, save_all=True, append_images=frames[1:])
    content = path.read_bytes()
    imported = sidecars.import_image(ARMORED, LIBRARY)
    assert imported.image.suffix == ".png" and imported.original is None
    assert imported.image.read_bytes() == content


@pytest.mark.parametrize("mode", ["1", "L", "LA", "P"])
def test_other_8_bit_pngs_are_converted(avif_library: Path, mode: str) -> None:
    Image.new(mode, (16, 16)).save(staged(avif_library, "mira-armored-v01.png", b""))
    imported = sidecars.import_image(ARMORED, LIBRARY)
    assert imported.image.suffix == ".avif" and imported.original is not None

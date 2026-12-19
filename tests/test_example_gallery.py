"""The example gallery in examples/gallery/ stays as its README describes it."""

from __future__ import annotations

from pathlib import Path

from gallery.app import App, routes
from gallery.check import Code, check_gallery
from gallery.scan import scan
from image_catalog.check import relative
from image_catalog.view.web import Request

GALLERY_ROOT = Path(__file__).parent.parent / "examples" / "gallery"


def test_the_check_finds_only_the_prompt_waiting_for_its_image() -> None:
    report = check_gallery(GALLERY_ROOT)
    assert {(finding.code, relative(GALLERY_ROOT, finding.path))
            for finding in report.findings} == {
        (Code.PENDING_PROMPT,
         "gallery/megastructures/orbital-elevator/pics/orbital-elevator-v01.prompt.md"),
    }


def test_every_page_and_image_is_served() -> None:
    app = App(GALLERY_ROOT, rejected=True)
    table = routes(scan(GALLERY_ROOT, rejected=True))
    assert len(table) == 17  # 12, /all/, the page of every rejected image and one per image
    for path in table:
        assert app.handle(Request.parse("GET", path)).status == 200, path


def test_the_newest_images_go_by_their_prepared_dates() -> None:
    newest = [image.path.name for _, _, image in scan(GALLERY_ROOT).newest(3)]
    assert newest == ["ring-foundry-v02.jpg", "kaela-thorn-portrait-v01.jpg",
                      "ring-foundry-v01.jpg"]


def test_favorites_and_the_rejected_image() -> None:
    gallery = scan(GALLERY_ROOT, rejected=True)
    favorites = {subject.name: subject.images[0].path.name
                 for _, subject in gallery.subjects() if subject.images}
    assert favorites == {"Ring Foundry": "ring-foundry-v01.jpg",
                         "Kaela Thorn": "kaela-thorn-portrait-v01.jpg"}
    assert gallery.rejected is not None
    [collection] = gallery.rejected
    [subject] = collection.subjects
    assert subject.subject is not None and subject.subject.name == "Kaela Thorn"
    assert [image.path.name for image in subject.images] == ["image.jpg"]

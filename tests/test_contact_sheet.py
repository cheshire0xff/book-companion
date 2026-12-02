"""The generate-image skill's numbered overview."""

from pathlib import Path

import pytest
from PIL import Image

import contact_sheet

COLORS = ["red", "lime", "blue", "yellow", "magenta"]


@pytest.fixture
def images(tmp_path: Path) -> list[Path]:
    """Five tall images, each in its own plain color."""
    paths = [tmp_path / f"{color}.png" for color in COLORS]
    for path, color in zip(paths, COLORS, strict=True):
        Image.new("RGB", (800, 1200), color).save(path)
    return paths


def test_make_sheet_shows_every_image_in_order(images: list[Path]) -> None:
    sheet = contact_sheet.make_sheet(images)
    colors = []
    for index in range(len(images)):
        row, column = divmod(index, 3)
        x = contact_sheet.GAP + column * (467 + contact_sheet.GAP)
        y = contact_sheet.GAP + row * (
            contact_sheet.IMAGE_SIZE + contact_sheet.LABEL_HEIGHT + contact_sheet.GAP
        )
        colors.append(sheet.getpixel((x + 200, y + contact_sheet.LABEL_HEIGHT + 300)))
    assert colors == [Image.new("RGB", (1, 1), color).getpixel((0, 0)) for color in COLORS]


def test_main_lists_the_numbers_and_never_overwrites(
    images: list[Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    output = tmp_path / "overview.jpg"
    before = [path.read_bytes() for path in images]
    arguments = [*map(str, images[:2]), "--output", str(output)]
    monkeypatch.setattr("sys.argv", ["contact_sheet.py", *arguments])

    assert contact_sheet.main() == 0
    assert capsys.readouterr().out.splitlines() == [
        f"Saved: {output}",
        f"1: {images[0]}",
        f"2: {images[1]}",
    ]
    with Image.open(output) as sheet:
        assert sheet.format == "JPEG"
    assert [path.read_bytes() for path in images] == before

    saved = output.read_bytes()
    assert contact_sheet.main() == 1
    assert output.read_bytes() == saved

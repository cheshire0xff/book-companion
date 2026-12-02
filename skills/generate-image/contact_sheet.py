# /// script
# requires-python = ">=3.12"
# dependencies = ["pillow>=11.0"]
# ///
"""Show several images in one numbered picture, to make choosing between them easier.

The numbers follow the order the images are given in. The images aren't changed.
"""

import argparse
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

IMAGE_SIZE = 700
LABEL_HEIGHT = 56
FONT_SIZE = 44
GAP = 20
BACKGROUND = (32, 32, 36)
JPEG_QUALITY = 90


def shrink(path: Path) -> Image.Image:
    with Image.open(path) as image:
        small = ImageOps.exif_transpose(image).convert("RGB")
    small.thumbnail((IMAGE_SIZE, IMAGE_SIZE), Image.Resampling.LANCZOS)
    return small


def make_sheet(paths: list[Path]) -> Image.Image:
    """Return the images in rows, each with its number above it."""
    images = [shrink(path) for path in paths]
    columns = math.ceil(math.sqrt(len(images)))
    rows = math.ceil(len(images) / columns)
    cell_width = max(image.width for image in images) + GAP
    cell_height = max(image.height for image in images) + LABEL_HEIGHT + GAP

    size = (columns * cell_width + GAP, rows * cell_height + GAP)
    sheet = Image.new("RGB", size, BACKGROUND)
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(FONT_SIZE)
    for index, image in enumerate(images):
        row, column = divmod(index, columns)
        x, y = GAP + column * cell_width, GAP + row * cell_height
        draw.text((x, y), str(index + 1), fill="white", font=font)
        sheet.paste(image, (x, y + LABEL_HEIGHT))
    return sheet


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("images", nargs="+", type=Path, help="the images, in order")
    parser.add_argument(
        "--output", required=True, type=Path, help="a new .jpg file to save the picture to"
    )
    args = parser.parse_args()
    images: list[Path] = args.images
    output: Path = args.output

    try:
        if output.suffix != ".jpg":
            raise ValueError("the output file must end in .jpg")
        sheet = make_sheet(images)
        with output.open("xb") as file:
            sheet.save(file, "JPEG", quality=JPEG_QUALITY)
    except (OSError, ValueError) as error:
        print(f"No picture saved: {error}", file=sys.stderr)
        return 1
    print(f"Saved: {output}")
    for number, path in enumerate(images, start=1):
        print(f"{number}: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

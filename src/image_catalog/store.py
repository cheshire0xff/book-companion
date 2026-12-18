"""Storing an image in a catalogue, as its settings say (settings.py).

sidecar import stores an image in its sidecar's pics/, and sidecar reject in _rejected/,
both through `store`. By default an image is stored exactly as it was made. With
`format = "avif"`, a PNG is stored as AVIF instead, and the PNG is kept in _originals/,
under the stored image's path from the root. Other images are always stored as they are,
so nothing is compressed twice, and so are PNGs that would lose more than detail: an
animated PNG, which would keep only its first frame, and a 16-bit greyscale one, which
converting would clip to white.

A conversion is checked before anything is written: the AVIF must decode, have the
PNG's size and look like it (a PSNR of at least MIN_PSNR, which catches a broken encode).
No file is ever overwritten, and the image itself is left for the caller to remove once
everything else is done.
"""

from __future__ import annotations

import filecmp
import io
import math
import shutil
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops, ImageStat, features

from image_catalog.errors import CatalogError
from image_catalog.layout import ORIGINALS
from image_catalog.settings import ImageFormat, Images

CONVERTED = frozenset({".png"})  # what format = "avif" converts; the rest is kept as it is
# The modes Pillow reads PNGs into that convert to RGB or RGBA without loss (it reads
# 16-bit colour as RGB, scaled). Others, such as I;16 for 16-bit greyscale, would be
# clipped, so those PNGs are stored as they are.
EIGHT_BIT = frozenset({"1", "L", "LA", "P", "PA", "RGB", "RGBA"})
AVIF = ".avif"
MIN_PSNR = 30.0  # dB; quality 80 scored 35.4 at worst on 45 of the owner's images
ORIGINALS_IGNORE = "# Originals of images stored in another format stay out of Git.\n*\n"


@dataclass(frozen=True)
class Stored:
    path: Path  # the stored image
    original: Path | None  # where the original was kept, if the image was converted


def store(image: Path, destination: Path, root: Path, images: Images,
          moved_to: Path | None = None) -> Stored:
    """Store `image` at `destination`, or at it with .avif if the settings convert it, and
    keep a converted image's original in _originals/. `moved_to` is where the caller will
    then move destination's folder, which decides the original's path."""
    converted = _converted(image, images)
    if converted is None:
        _copy(image, destination)
        return Stored(destination, None)

    destination = destination.with_suffix(AVIF)
    final = (moved_to / destination.name) if moved_to is not None else destination
    original = root / ORIGINALS / final.relative_to(root).with_suffix(image.suffix)
    if original.exists():
        raise CatalogError(f"{original} already exists; check it first.")
    _write(destination, converted)
    try:
        _keep_original(image, original, root)
    except BaseException:
        destination.unlink(missing_ok=True)
        raise
    return Stored(destination, original)


def _converted(image: Path, images: Images) -> bytes | None:
    """The image as the settings store it, checked; None if it is stored as it is."""
    if images.format is ImageFormat.ORIGINAL or image.suffix.lower() not in CONVERTED:
        return None
    if not features.check("avif"):
        raise CatalogError("the settings store images as AVIF, but this Pillow can't write "
                           "AVIF; install a Pillow whose wheels include it (11.3 or later).")
    with _opened(image) as source:
        if source.mode not in EIGHT_BIT or getattr(source, "is_animated", False):
            return None
        picture = source if source.mode in ("RGB", "RGBA") else source.convert(
            "RGBA" if source.has_transparency_data else "RGB")
        buffer = io.BytesIO()
        try:
            picture.save(buffer, "AVIF", quality=images.quality, subsampling="4:4:4")
        except (OSError, ValueError) as error:
            raise CatalogError(f"{image} couldn't be converted to AVIF: {error}") from error
        content = buffer.getvalue()
        _check(image, picture, content)
    return content


def _opened(image: Path) -> Image.Image:
    """The image, read into memory; close it with `with`."""
    try:
        opened = Image.open(image)
    except OSError as error:
        raise CatalogError(f"{image} can't be read as an image: {error}") from error
    try:
        opened.load()
    except OSError as error:
        opened.close()
        raise CatalogError(f"{image} can't be read as an image: {error}") from error
    return opened


def _check(image: Path, picture: Image.Image, content: bytes) -> None:
    """Refuse an AVIF that doesn't decode, or doesn't look like the picture."""
    try:
        with Image.open(io.BytesIO(content)) as decoded:
            decoded.load()
            if decoded.size != picture.size:
                raise CatalogError(f"the AVIF of {image} is {decoded.size}, not "
                                   f"{picture.size}; nothing was stored.")
            score = psnr(picture, decoded.convert(picture.mode))
    except OSError as error:
        raise CatalogError(f"the AVIF of {image} can't be read back: {error}") from error
    if score < MIN_PSNR:
        raise CatalogError(f"the AVIF of {image} differs too much from it ({score:.1f} dB, "
                           f"below {MIN_PSNR:g}); nothing was stored.")


def psnr(first: Image.Image, second: Image.Image) -> float:
    """The peak signal-to-noise ratio of two 8-bit pictures of the same size and mode, in
    dB; infinite if they are the same."""
    stat = ImageStat.Stat(ImageChops.difference(first, second))
    pixels = first.width * first.height
    mse = sum(stat.sum2) / (pixels * len(stat.sum2))
    return math.inf if mse == 0 else 10 * math.log10(255**2 / mse)


def _write(destination: Path, content: bytes) -> None:
    with destination.open("xb") as file:  # never overwrites
        file.write(content)
    if destination.read_bytes() != content:
        destination.unlink()
        raise CatalogError(f"the copy in {destination} isn't the same.")


def _copy(image: Path, destination: Path) -> None:
    """An exact copy of the image, checked."""
    copy = destination.open("xb")  # never overwrites
    try:
        with copy, image.open("rb") as source:
            shutil.copyfileobj(source, copy)
        if not filecmp.cmp(image, destination, shallow=False):
            raise CatalogError(f"{destination} isn't an exact copy of {image}.")
    except BaseException:
        destination.unlink(missing_ok=True)
        raise


def _keep_original(image: Path, original: Path, root: Path) -> None:
    """Copy the original into _originals/, which gets a .gitignore the first time."""
    originals = root / ORIGINALS
    originals.mkdir(exist_ok=True)
    ignore = originals / ".gitignore"
    if not ignore.exists():
        ignore.write_text(ORIGINALS_IGNORE, encoding="utf-8")
    original.parent.mkdir(parents=True, exist_ok=True)
    _copy(image, original)

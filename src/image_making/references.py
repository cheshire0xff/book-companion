"""Reference pictures as image generators take them.

Not every generator takes AVIF, so an AVIF reference is given to them as a PNG copy with
the same pixels. Other images are given as they are.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

AS_PNG = frozenset({".avif"})  # references given as a PNG copy


def needs_png(reference: Path) -> bool:
    return reference.suffix.lower() in AS_PNG


def png_copy(source: Path, destination: Path) -> None:
    """Write a PNG copy of an image, never overwriting a file."""
    with Image.open(source) as image:
        image.load()
        with destination.open("xb") as file:
            try:
                image.save(file, "PNG")
            except BaseException:
                file.close()
                destination.unlink(missing_ok=True)
                raise


def given_as(references: list[Path], folder: Path) -> list[Path]:
    """The references as they are given: each AVIF one as a PNG copy in `folder`, named
    after it, and the others unchanged."""
    given: list[Path] = []
    for number, reference in enumerate(references, start=1):
        if needs_png(reference):
            copy = folder / f"{reference.stem}.png"
            if copy.exists():  # two references with the same name
                copy = folder / f"{reference.stem}-{number}.png"
            png_copy(reference, copy)
            given.append(copy)
        else:
            given.append(reference)
    return given

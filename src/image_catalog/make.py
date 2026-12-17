"""sidecar make: make a sidecar's image with the image-making tools.

With codex (the default), Codex makes the image. With manual, the user makes it with any
tool, through a page this opens in their browser; it waits until they finish there.

The sidecar must pass `check` with that tool. Its prompt is passed on word for word, with
its reference pictures, in order. The image is saved unchanged in _incoming/images/, named
after the sidecar, ready for `import`. The sidecar isn't changed.
"""

from __future__ import annotations

import sys
from itertools import count
from pathlib import Path

from image_catalog.catalog import Catalog
from image_catalog.errors import CatalogError
from image_catalog.layout import IMAGE_SUFFIXES, INCOMING, INCOMING_IMAGES, PROMPT_SUFFIX
from image_catalog.sidecars import SIDECAR_NAMED, Tool, check, located
from image_making import codex, manual


def choose_output(root: Path, path: Path, catalog: Catalog) -> Path:
    """An unused path in _incoming/images/, named after the sidecar: NAME.png, or
    NAME-take2.png and so on. A name is used if an image with any extension has it, since
    the manual page keeps the extension of the image the user brings."""
    incoming = root / INCOMING / INCOMING_IMAGES
    if not incoming.is_dir():
        raise CatalogError(f"the {catalog.name} has no {INCOMING}/{INCOMING_IMAGES}/ folder: "
                           f"{incoming}")
    base = path.name.removesuffix(PROMPT_SUFFIX)
    names = (base if take == 1 else f"{base}-take{take}" for take in count(1))
    return next(
        incoming / f"{name}.png"
        for name in names
        if not any((incoming / f"{name}{suffix}").exists() for suffix in IMAGE_SUFFIXES)
    )


def make(path: Path, catalog: Catalog, tool: Tool = Tool.CODEX) -> int:
    """Make the sidecar's image with `tool`, print what happened, and return the exit
    status: 0 if the image was saved, 1 if not."""
    try:
        path, root = located(path, catalog)
        checked = check(path, catalog, tool)
        if checked.problems or checked.read is None or not checked.read.prompt:
            problems = [problem.text for problem in checked.problems] or ["it has no prompt."]
            listed = "\n".join(f"  - {problem}" for problem in problems)
            raise CatalogError(f"{path} can't be used yet:\n{listed}")
        output = choose_output(root, path, catalog)
    except (CatalogError, OSError) as error:
        print(f"No image saved: {error}", file=sys.stderr)
        return 1
    prompt = checked.read.prompt
    references = [root / reference.path for reference in checked.read.references]
    if tool == Tool.MANUAL:
        # Images named after another sidecar, such as one Codex saves while the page is
        # open, belong to that sidecar, so the page doesn't offer them.
        return manual.make(prompt, output, references, skip=SIDECAR_NAMED)
    return codex.make(prompt, output, references)

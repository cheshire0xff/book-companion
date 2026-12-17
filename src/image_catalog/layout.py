"""The folder and file names every catalogue's tools and skills agree on.

A catalogue's root holds its content folder (catalog.py), _incoming/ and _rejected/,
and may hold its settings file (settings.py) and _originals/.
In the content folder, each folder with images keeps them, with their prompt sidecars,
in its own pics/.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from image_making import IMAGE_SUFFIXES as IMAGE_SUFFIXES  # images in pics/ and _incoming/

INCOMING = "_incoming"  # in the root: files waiting to be imported
INCOMING_IMAGES = "images"
REJECTED = "_rejected"  # in the root: rejected images, in the same folders as in the content
REJECTED_PROMPT = "prompt.md"  # a rejected image's sidecar, in the image's own folder
# In the root: the originals of images stored in another format (settings.py), under the
# stored image's path from the root.
ORIGINALS = "_originals"
PICS = "pics"  # in a folder with images: the images and their prompt sidecars
DESCRIPTION_FILE = "description.md"
FAVORITE_FILE = "favorite.txt"  # beside pics/, optional: the filename of the favorite image
PROMPT_SUFFIX = ".prompt.md"

SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")  # readable, lowercase, hyphen-separated


def slugify(name: str) -> str:
    """A slug for a name: "Anaïs Mataro" becomes anais-mataro."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    return "-".join(re.findall(r"[a-z0-9]+", plain.lower()))


def subdirs(directory: Path) -> list[Path]:
    """The folders in a directory, sorted, leaving out hidden (.) and private (_) ones."""
    if not directory.is_dir():
        return []
    return sorted(path for path in directory.iterdir()
                  if path.is_dir() and not path.name.startswith((".", "_")))

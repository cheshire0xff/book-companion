"""The gallery's layout and its prompt sidecars' template, for image_catalog.

The gallery skill (section 2 of its SKILL.md) describes the template for agents. Besides
the fields and sections every catalogue's sidecar has (image_catalog.catalog), a gallery
image's sidecar records the idea it was made from, close to the user's words, apart from
the creative choices the agent added.

Both a collection and a subject may have a description.md: for a world, what it is and
how it looks; for a recurring character or place, how it looks, so later images match.
"""

from __future__ import annotations

from enum import StrEnum

from image_catalog.catalog import Catalog, Field

CONTENT = "gallery"  # in the root: gallery/<collection>/<subject>/pics/


class Heading(StrEnum):
    """The "## " sections, in the template's order."""

    IDEA = "Idea"
    CREATIVE = "Creative choices"
    PROMPT = "Prompt"
    REFERENCES = "Reference pictures"
    NOTES = "Notes"


class Keyword(StrEnum):
    """The keywords a request can use, which change what its images show."""

    SKIMPY = "skimpy"  # a revealing outfit, for adult women only


GALLERY = Catalog(name="gallery", content=CONTENT, item="subject", fields=tuple(Field),
                  headings=tuple(Heading), keywords=tuple(Keyword))

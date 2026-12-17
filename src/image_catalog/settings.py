"""A catalogue's own settings: an optional TOML file in its root, named after it, such as
library.toml.

Without the file, everything works as it always has. The file holds what differs from
one catalogue to the next, so the skills don't need to know it. For now that is only how
images are stored:

    [images]
    format = "avif"   # or "original", the default: stored exactly as made
    quality = 80      # AVIF's quality, 1 to 100
"""

from __future__ import annotations

import tomllib
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from image_catalog.catalog import Catalog
from image_catalog.errors import CatalogError


class ImageFormat(StrEnum):
    ORIGINAL = "original"  # stored exactly as made
    AVIF = "avif"  # a PNG is stored as AVIF, and the PNG kept in _originals/


class Images(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    format: ImageFormat = ImageFormat.ORIGINAL
    quality: int = Field(default=80, ge=1, le=100)


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    images: Images = Images()


def settings_file(root: Path, catalog: Catalog) -> Path:
    return root / f"{catalog.name}.toml"


def load(root: Path, catalog: Catalog) -> Settings:
    """The catalogue's settings, or the defaults if it has no settings file."""
    path = settings_file(root, catalog)
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return Settings()
    except OSError as error:
        raise CatalogError(f"{path} can't be read: {error}") from error
    try:
        return Settings.model_validate(tomllib.loads(text))
    except tomllib.TOMLDecodeError as error:
        raise CatalogError(f"{path} isn't valid TOML: {error}") from error
    except ValidationError as error:
        problems = "; ".join(f"{'.'.join(str(part) for part in problem['loc'])}: "
                             f"{problem['msg']}" for problem in error.errors())
        raise CatalogError(f"{path} has a setting the tools can't use: {problems}") from error

"""The package's import rule: image_making imports none of the package's other modules, so
it can move to a package of its own; image_catalog imports only image_making; and a
catalogue imports those two, never another catalogue."""

import subprocess
import sys

import pytest

CATALOGUES = ("book_companion", "gallery")
MODULES = ("image_making", "image_catalog", *CATALOGUES)

CHECK = """
import pkgutil, sys
import {module}
for found in pkgutil.walk_packages({module}.__path__, "{module}."):
    __import__(found.name)
print(sorted({{name.split(".")[0] for name in sys.modules}} & {modules}))
"""


@pytest.mark.parametrize(("module", "allowed"), [
    ("image_making", {"image_making"}),
    ("image_catalog", {"image_making", "image_catalog"}),
    *((catalogue, {"image_making", "image_catalog", catalogue}) for catalogue in CATALOGUES),
])
def test_imports(module: str, allowed: set[str]) -> None:
    """Importing every submodule of `module` imports only the allowed modules of ours."""
    code = CHECK.format(module=module, modules=set(MODULES))
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                            check=True)
    assert result.stdout.strip() == str(sorted(allowed))


def test_everyone_uses_image_makings_image_suffixes() -> None:
    import image_making
    from book_companion.core import layout
    from image_catalog import layout as shared_layout

    assert layout.IMAGE_SUFFIXES is shared_layout.IMAGE_SUFFIXES is image_making.IMAGE_SUFFIXES

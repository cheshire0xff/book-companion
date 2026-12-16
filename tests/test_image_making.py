"""The image-making package stands alone: other plugins' packages may import it, but it
never imports them, so it can move to a package of its own."""

import subprocess
import sys

CHECK = """
import pkgutil, sys
import image_making
for module in pkgutil.walk_packages(image_making.__path__, "image_making."):
    __import__(module.name)
print(sorted(name for name in sys.modules if name.split(".")[0] == "book_companion"))
"""


def test_image_making_imports_no_other_plugin() -> None:
    result = subprocess.run([sys.executable, "-c", CHECK], capture_output=True, text=True,
                            check=True)
    assert result.stdout.strip() == "[]"


def test_book_companion_uses_image_makings_image_suffixes() -> None:
    import image_making
    from book_companion.core import layout

    assert layout.IMAGE_SUFFIXES is image_making.IMAGE_SUFFIXES

"""The base of every catalogue's viewer application: which request gets which page, file
or redirect.

A catalogue's application says which URL paths it answers (`routes`), scanning the
catalogue afresh for every request, so only what its scan found can be served, plus the
viewer's own static files. The chosen palette, layout and mode live in cookies, so they
apply on every page and survive restarts. A favorite.txt is the only file the viewer ever changes.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator
from pathlib import Path
from threading import Lock

from image_catalog.catalog import Catalog
from image_catalog.layout import FAVORITE_FILE
from image_catalog.view import assets
from image_catalog.view.frame import LAYOUT_PATH, MODE_PATH, PALETTE_PATH, document
from image_catalog.view.layouts import DEFAULT, find_layout
from image_catalog.view.model import Page
from image_catalog.view.parts import FAVORITE_PATH
from image_catalog.view.scan import Image, link_path
from image_catalog.view.themes import find_mode, find_palette, palette_or_default
from image_catalog.view.web import (
    Request,
    Response,
    html_response,
    local_path,
    redirect,
    set_cookie,
)
from image_making import IMAGE_TYPES

COOKIE_MAX_AGE = 10 * 365 * 24 * 3600

Route = Callable[[], Page | Response]


class App(ABC):
    def __init__(self, root: Path, catalog: Catalog, program: str,
                 rejected: bool = False) -> None:
        self.root = root
        self.catalog = catalog
        self.program = program  # the command that serves it, such as book-view
        name = program.replace(" ", "-")  # a cookie's name has no spaces
        self.cookie = f"{name}-palette"
        self.layout_cookie = f"{name}-layout"
        self.mode_cookie = f"{name}-mode"
        self.rejected = rejected  # whether to show the rejected images too
        self._lock = Lock()  # requests run in parallel; scans and favorite changes must not

    @abstractmethod
    def routes(self) -> dict[str, Route]:
        """Scan the catalogue, and return every URL path it answers, each with what
        renders it."""

    @abstractmethod
    def kept_images(self) -> Iterator[tuple[Path, str | None, Image]]:
        """Each image a favorite can be chosen from: its folder (the one with pics/ and
        favorite.txt), that folder's favorite, and the image."""

    @abstractmethod
    def error_page(self, status: int, message: str) -> Page:
        """The page that says what went wrong."""

    def handle(self, request: Request) -> Response:
        if request.method == "POST" and request.path == PALETTE_PATH:
            return self._choose_palette(request)
        if request.method == "POST" and request.path == LAYOUT_PATH:
            return self._choose_layout(request)
        if request.method == "POST" and request.path == MODE_PATH:
            return self._choose_mode(request)
        if request.method == "POST" and request.path == FAVORITE_PATH:
            return self._choose_favorite(request)
        if request.method != "GET":
            return self._error(request, 405, "This address only supports viewing.")
        if (asset := assets.load(request.path)) is not None:
            body, content_type = asset
            return Response(200, body, content_type)

        with self._lock:
            table = self.routes()
        if (route := table.get(request.path)) is not None:
            result = route()
            return result if isinstance(result, Response) else self._render(request, result)
        if not request.path.endswith("/") and request.path + "/" in table:
            return redirect(request.path + "/", status=301)
        return self._error(request, 404,
                           f"Nothing in the {self.catalog.name} matches this address.")

    def internal_error(self, request: Request, error: Exception) -> Response:
        """The page for a request that failed; the server keeps running."""
        return self._error(request, 500, f"{type(error).__name__}: {error}")

    def _choose_palette(self, request: Request) -> Response:
        palette = find_palette(request.form.get("palette"))
        if palette is None:
            return self._error(request, 400, "Unknown palette.")
        return redirect(local_path(request.form.get("next")),
                        headers=(set_cookie(self.cookie, palette.key, COOKIE_MAX_AGE),))

    def _choose_layout(self, request: Request) -> Response:
        layout = find_layout(request.form.get("layout"))
        if layout is None:
            return self._error(request, 400, "Unknown layout.")
        return redirect(local_path(request.form.get("next")),
                        headers=(set_cookie(self.layout_cookie, layout.value, COOKIE_MAX_AGE),))

    def _choose_mode(self, request: Request) -> Response:
        mode = find_mode(request.form.get("mode"))
        if mode is None:
            return self._error(request, 400, "Unknown mode.")
        return redirect(local_path(request.form.get("next")),
                        headers=(set_cookie(self.mode_cookie, mode.value, COOKIE_MAX_AGE),))

    def _choose_favorite(self, request: Request) -> Response:
        """Set or remove a folder's favorite image, if the scan finds that image."""
        url, choice = request.form.get("image"), request.form.get("favorite")
        with self._lock:
            found = next(((folder, favorite, image.path.name)
                          for folder, favorite, image in self.kept_images()
                          if link_path(self.root, image.path) == url), None)
            if found is None or choice not in ("yes", "no"):
                return self._error(request, 400, "Unknown image or choice.")
            folder, favorite, name = found
            if choice == "yes":
                (folder / FAVORITE_FILE).write_text(name + "\n", encoding="utf-8")
            elif name == favorite:  # another tab may have chosen a different one since
                (folder / FAVORITE_FILE).unlink()
        return redirect(link_path(self.root, folder, directory=True))

    def _render(self, request: Request, page: Page, status: int = 200) -> Response:
        palette = palette_or_default(request.cookies.get(self.cookie))
        layout = find_layout(request.cookies.get(self.layout_cookie)) or DEFAULT
        mode = find_mode(request.cookies.get(self.mode_cookie))
        # After a POST, the forms return to the home page rather than to the form's URL.
        path = request.path if request.method == "GET" else "/"
        return html_response(document(page, palette, path, layout, mode=mode), status)

    def _error(self, request: Request, status: int, message: str) -> Response:
        return self._render(request, self.error_page(status, message), status)


def bind[**P](render: Callable[P, Page | Response], *args: P.args,
              **kwargs: P.kwargs) -> Route:
    """A route that calls `render` with these arguments, bound now (not when called)."""
    return lambda: render(*args, **kwargs)


def file_response(path: Path) -> Response:
    """An image, with an explicit type: on Windows, mimetypes reads the registry, which
    can be wrong."""
    content_type = IMAGE_TYPES.get(path.suffix.lower(), "application/octet-stream")
    return Response(200, path.read_bytes(), content_type)

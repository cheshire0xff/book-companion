"""The local HTTP server: adapts http.server requests to the application, and runs it
for a catalogue's view command."""

from __future__ import annotations

import argparse
import socketserver
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Protocol

from image_catalog.errors import CatalogError
from image_catalog.view.web import Request, Response

HOST = "127.0.0.1"  # this computer only
MAX_BODY = 16 * 1024  # forms are tiny; refuse anything larger


class Application(Protocol):
    program: str  # the command that serves it, such as book-view, for messages

    def handle(self, request: Request) -> Response: ...

    def internal_error(self, request: Request, error: Exception) -> Response: ...


class _Server(ThreadingHTTPServer):
    # On Windows, SO_REUSEADDR would let a second server take a port already in use.
    allow_reuse_address = sys.platform != "win32"

    def server_bind(self) -> None:
        # HTTPServer.server_bind looks up the host's FQDN, which can stall for seconds.
        socketserver.TCPServer.server_bind(self)
        self.server_name = HOST
        self.server_port = self.server_address[1]


def make_server(app: Application, port: int) -> ThreadingHTTPServer:
    """A server for the application on 127.0.0.1 (port 0 picks a free port)."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # noqa: N802 (the name http.server calls)
            self._dispatch()

        def do_POST(self) -> None:  # noqa: N802
            self._dispatch()

        def _dispatch(self) -> None:
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                self._send(Response(400, b"Bad Content-Length"))
                return
            if not 0 <= length <= MAX_BODY:
                self._send(Response(413, b"Request body too large"))
                return
            body = self.rfile.read(length) if length else b""
            # Other websites must not be able to read pages here, by pointing their own
            # hostname at this server, or to send forms. Browsers report both in headers.
            origins = _origins(server.server_port)
            if f"http://{self.headers.get('Host')}" not in origins:
                self._send(Response(403, f"Open {app.program} at the address it printed"
                                             .encode()))
                return
            if self.command == "POST" and self.headers.get("Origin") not in origins:
                self._send(Response(403, f"Forms work only on {app.program}'s own pages"
                                             .encode()))
                return
            request = Request.parse(self.command, self.path, self.headers.get("Cookie"), body)
            try:
                response = app.handle(request)
            except Exception as exc:  # show the problem in the browser, keep serving
                response = app.internal_error(request, exc)
            self._send(response)

        def _send(self, response: Response) -> None:
            self.send_response(response.status)
            self.send_header("Content-Type", response.content_type)
            self.send_header("Content-Length", str(len(response.body)))
            self.send_header("Cache-Control", "no-cache")
            for name, value in response.headers:
                self.send_header(name, value)
            self.end_headers()
            try:
                self.wfile.write(response.body)
            except ConnectionError:
                pass  # the browser went away (e.g. navigated during a large image)

        def log_message(self, format: str, *args: Any) -> None:
            pass  # keep the terminal quiet; errors are shown in the browser

    server = _Server((HOST, port), Handler)
    return server


def port_number(value: str) -> int:
    """A port number from the command line (argparse type)."""
    if not value.isdigit() or not 0 <= int(value) <= 65535:
        raise argparse.ArgumentTypeError(f"expected a port number 0-65535, got {value!r}")
    return int(value)


def open_server(app: Application, port: int) -> ThreadingHTTPServer:
    """The server for a viewer, or a CatalogError that says what to do."""
    try:
        return make_server(app, port)
    except OSError as exc:
        raise CatalogError(f"Could not serve on port {port}: {exc.strerror or exc}. "
                           "Choose another with --port.") from exc


def serve(server: ThreadingHTTPServer, root: Path, browser: bool) -> None:
    """Print the address, open it in a browser unless told not to, and serve until
    Ctrl+C."""
    url = f"http://{HOST}:{server.server_port}/"
    print(f"Serving {root} at {url}  (Ctrl+C to stop)", flush=True)
    if browser:
        webbrowser.open(url)
    with server:
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("Stopped.")


def _origins(port: int) -> set[str]:
    """What browsers call this server's site; they leave out port 80, HTTP's default."""
    suffix = "" if port == 80 else f":{port}"
    return {f"http://{host}{suffix}" for host in (HOST, "localhost")}

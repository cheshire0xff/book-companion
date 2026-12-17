"""image-tools manual: the page's server and the saving, without a browser."""

import base64
import http.client
import json
import re
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pytest
from PIL import Image

from image_making import manual
from image_making.manual import Details, ManualError, Saved, Server, Session

PNG = b"\x89PNG\r\n\x1a\n" + b"png image"
JPEG = b"\xff\xd8\xff\xe0" + b"jpeg image"
WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"webp image"
AVIF = b"\x00\x00\x00\x1cftypavif" + b"avif image"


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    images = tmp_path / "images"
    images.mkdir()
    return images


@pytest.fixture
def session(folder: Path, tmp_path: Path) -> Session:
    reference = tmp_path / "face.png"
    reference.write_bytes(PNG)
    return Session("A woman with grey eyes.", folder / "mira-v01.png", [reference])


@pytest.fixture
def server(session: Session) -> Iterator[Server]:
    with Server(session) as running:
        thread = threading.Thread(
            target=running.serve_forever, kwargs={"poll_interval": 0.01}, daemon=True
        )
        thread.start()
        yield running
        running.shutdown()


def get(server: Server, path: str) -> bytes:
    with urllib.request.urlopen(server.url + path) as response:
        body: bytes = response.read()
        return body


def post(server: Server, path: str, body: object) -> tuple[int, dict[str, object]]:
    request = urllib.request.Request(
        server.url + path, json.dumps(body).encode(), {"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read())


def encoded(data: bytes) -> str:
    return base64.b64encode(data).decode()


# -- what can be saved --------------------------------------------------------


@pytest.mark.parametrize(
    ("data", "suffix"),
    [(PNG, ".png"), (JPEG, ".jpg"), (WEBP, ".webp"), (AVIF, ".avif"), (b"GIF89a...", ".gif")],
)
def test_the_image_type_decides_the_extension(data: bytes, suffix: str) -> None:
    assert manual.image_suffix(data) == suffix


def test_other_files_arent_images() -> None:
    with pytest.raises(ManualError, match="isn't a PNG, JPEG, WebP, AVIF or GIF image"):
        manual.image_suffix(b"<html>")
    with pytest.raises(ManualError, match="isn't a PNG"):
        manual.image_suffix(b"\x00\x00\x00\x18ftypmp42")  # another file of the same family


def test_check_output_refuses_a_name_used_with_any_image_extension(folder: Path) -> None:
    (folder / "mira-v01.webp").touch()
    with pytest.raises(ManualError, match=r"mira-v01\.webp already exists"):
        manual.check_output(folder / "mira-v01.png")
    with pytest.raises(ManualError, match="must end in"):
        manual.check_output(folder / "mira-v02.txt")
    with pytest.raises(ManualError, match="isn't a folder"):
        manual.check_output(folder / "missing" / "mira-v01.png")


def test_read_prompt_drops_a_byte_order_mark(tmp_path: Path) -> None:
    prompt = tmp_path / "prompt.txt"
    prompt.write_bytes("﻿One.\n\nTwo.\n".encode())
    assert manual.read_prompt(prompt) == "One.\n\nTwo."
    prompt.write_text(" \n", encoding="utf-8")
    with pytest.raises(ManualError, match="is empty"):
        manual.read_prompt(prompt)


# -- the page -----------------------------------------------------------------


def test_the_page_and_its_prompt_are_served_under_the_token(
    server: Server, session: Session
) -> None:
    assert b"Make this image" in get(server, "")
    info = json.loads(get(server, "info"))
    assert info["prompt"] == "A woman with grey eyes."
    assert info["references"] == ["face.png"]
    assert info["reference_folders"] == [str(session.references[0].resolve().parent)]
    assert get(server, "reference/1") == PNG


@pytest.mark.parametrize("path", ["/", "/wrong-token/info", "/{token}x/info"])
def test_anything_without_the_token_is_not_found(
    server: Server, session: Session, path: str
) -> None:
    connection = http.client.HTTPConnection("127.0.0.1", server.server_address[1])
    connection.request("GET", path.format(token=session.token))
    assert connection.getresponse().status == 404


def test_another_host_name_is_not_found(server: Server, session: Session) -> None:
    """Another site can't reach the page by pointing its own name at 127.0.0.1."""
    connection = http.client.HTTPConnection("127.0.0.1", server.server_address[1])
    connection.request("GET", f"/{session.token}/info", headers={"Host": "example.com"})
    assert connection.getresponse().status == 404


def test_only_listed_references_are_served(server: Server) -> None:
    for path in ["reference/0", "reference/2", "reference/../face.png"]:
        with pytest.raises(urllib.error.HTTPError, match="404"):
            get(server, path)


# -- saving -------------------------------------------------------------------


def test_a_dropped_file_is_saved_unchanged_with_what_the_user_says(
    server: Server, session: Session, folder: Path
) -> None:
    body = {"image": encoded(PNG), "name": "ChatGPT Image.png", "model": " gpt-image ",
            "cost": "included in my plan", "prompt": "A woman with blue eyes."}
    assert post(server, "save", body) == (200, {"saved": "mira-v01.png"})
    assert (folder / "mira-v01.png").read_bytes() == PNG
    assert session.saved == Saved(
        folder / "mira-v01.png",
        "a file named ChatGPT Image.png",
        Details("gpt-image", "included in my plan", "A woman with blue eyes."),
    )
    assert session.done.is_set()


def test_a_pasted_jpeg_keeps_its_own_extension(
    server: Server, session: Session, folder: Path
) -> None:
    body = {"image": encoded(JPEG), "name": "", "prompt": " A woman with grey eyes. "}
    assert post(server, "save", body) == (200, {"saved": "mira-v01.jpg"})
    assert session.saved is not None
    assert session.saved.source == "pasted"
    assert session.saved.details == Details()  # the prompt wasn't changed
    assert not (folder / "mira-v01.png").exists()


def test_only_one_image_is_saved(server: Server, session: Session, folder: Path) -> None:
    post(server, "save", {"image": encoded(PNG)})
    status, answer = post(server, "save", {"image": encoded(JPEG)})
    assert status == 400 and answer == {"error": "the image is already saved as mira-v01.png"}
    assert not (folder / "mira-v01.jpg").exists()


def test_nothing_is_overwritten(server: Server, session: Session, folder: Path) -> None:
    (folder / "mira-v01.png").write_bytes(b"older")
    status, answer = post(server, "save", {"image": encoded(PNG)})
    assert status == 400 and "already exists" in str(answer["error"])
    assert (folder / "mira-v01.png").read_bytes() == b"older"
    assert not session.done.is_set()


def test_what_isnt_an_image_is_refused(server: Server, session: Session) -> None:
    assert post(server, "save", {"image": encoded(b"<html>")})[0] == 400
    assert post(server, "save", {"image": "not base64!"})[0] == 400
    assert post(server, "save", {})[0] == 400
    assert session.saved is None and not session.done.is_set()


def test_an_image_saved_into_the_folder_is_offered_and_renamed(
    server: Server, session: Session, folder: Path
) -> None:
    (folder / "older.png").write_bytes(PNG)  # there before the page opened
    session.before = frozenset(path.name for path in folder.iterdir())
    assert json.loads(get(server, "waiting")) == []
    (folder / "ChatGPT Image.webp").write_bytes(WEBP)
    assert json.loads(get(server, "waiting")) == ["ChatGPT Image.webp"]
    assert get(server, "waiting/ChatGPT%20Image.webp") == WEBP
    with pytest.raises(urllib.error.HTTPError, match="404"):
        get(server, "waiting/older.png")

    assert post(server, "save", {"waiting": "ChatGPT Image.webp", "cost": "free"}) == (
        200, {"saved": "mira-v01.webp"})
    assert (folder / "mira-v01.webp").read_bytes() == WEBP
    assert not (folder / "ChatGPT Image.webp").exists()
    assert (folder / "older.png").exists()
    assert session.saved is not None
    assert session.saved.source == f"ChatGPT Image.webp, saved in {folder}"
    assert session.saved.details == Details(cost="free")


@pytest.mark.parametrize(("name", "content_type"), [
    ("waiting.avif", "image/avif"), ("waiting.webp", "image/webp"), ("waiting.JPG", "image/jpeg"),
])
def test_images_are_served_with_their_own_type(
    server: Server, folder: Path, name: str, content_type: str
) -> None:
    (folder / name).write_bytes(AVIF)
    with urllib.request.urlopen(f"{server.url}waiting/{name}") as response:
        assert response.headers["Content-Type"] == content_type


def test_only_waiting_images_can_be_taken(server: Server, session: Session) -> None:
    status, answer = post(server, "save", {"waiting": "../face.png"})
    assert status == 400 and "isn't waiting" in str(answer["error"])


def test_cancelling_ends_without_an_image(server: Server, session: Session) -> None:
    assert post(server, "cancel", {}) == (200, {"cancelled": True})
    assert session.done.is_set()
    assert post(server, "save", {"image": encoded(PNG)})[0] == 400


# -- running it ---------------------------------------------------------------


def test_run_says_when_the_page_was_cancelled(
    session: Session, capsys: pytest.CaptureFixture[str]
) -> None:
    session.cancelled = True
    session.done.set()
    with pytest.raises(ManualError, match="the user cancelled on the page"):
        manual.run(session, 1, open_browser=False)
    assert capsys.readouterr().out.startswith("Page: http://127.0.0.1:")


def test_run_stops_waiting_when_the_time_runs_out(session: Session) -> None:
    with pytest.raises(ManualError, match="nobody finished the page in 0.0001 minutes"):
        manual.run(session, 0.0001, open_browser=False)


def test_an_avif_reference_is_shown_as_a_png_copy_outside_its_folder(
    tmp_path: Path, folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """For generators that don't take AVIF; the copy goes away when the page is done."""
    avif, png = tmp_path / "face.avif", tmp_path / "hall.png"
    Image.new("RGB", (8, 4), (10, 120, 200)).save(avif, "AVIF", quality=100)
    png.write_bytes(PNG)
    shown: list[Path] = []

    def fake_run(session: Session, timeout_minutes: float, open_browser: bool) -> Saved:
        shown.extend(session.references)
        with Image.open(session.references[0]) as copy:
            assert copy.format == "PNG" and copy.size == (8, 4)
        assert session.info()["references"] == ["face.png", "hall.png"]
        raise ManualError("the user cancelled on the page")

    monkeypatch.setattr(manual, "run", fake_run)
    assert manual.make("A face.", folder / "mira-v01.png", [avif, png], open_browser=False) == 1
    assert shown[0].parent != tmp_path and not shown[0].exists()
    assert shown[1] == png
    assert sorted(path.name for path in tmp_path.iterdir()) == ["face.avif", "hall.png", "images"]


def test_run_returns_what_was_saved(session: Session, folder: Path) -> None:
    session.save_data(PNG, "pasted", Details())
    session.done.set()
    assert manual.run(session, 1, open_browser=False).path == folder / "mira-v01.png"


def test_the_report_gives_only_what_the_user_said(folder: Path) -> None:
    path = folder / "mira-v01.png"
    assert manual.report(Saved(path, "pasted", Details())) == (
        f"Saved: {path}\nFrom: pasted"
    )
    assert manual.report(Saved(path, "pasted", Details("m", "c", "One.\nTwo."))) == (
        f"Saved: {path}\nFrom: pasted\nImage model: m\nCost: c\nChanged prompt:\nOne.\nTwo."
    )


# -- what the review found ----------------------------------------------------


def test_the_script_ends_even_if_the_reply_to_a_save_fails(
    server: Server, session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The tab may be closed already, but the image is saved and the script must end."""

    def gone(*args: object, **options: object) -> None:
        raise BrokenPipeError

    monkeypatch.setattr(manual.Handler, "_json", gone)
    with pytest.raises((urllib.error.URLError, http.client.HTTPException, OSError)):
        post(server, "save", {"image": encoded(PNG)})
    assert session.done.wait(5) and session.saved is not None


def test_a_failed_move_leaves_no_copy_behind(
    server: Server, session: Session, folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (folder / "download.png").write_bytes(PNG)
    unlink = Path.unlink

    def locked(path: Path, missing_ok: bool = False) -> None:
        if path.name == "download.png":
            raise PermissionError("in use")
        unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", locked)
    status, answer = post(server, "save", {"waiting": "download.png"})
    assert status == 400 and "in use" in str(answer["error"])
    assert sorted(path.name for path in folder.iterdir()) == ["download.png"]
    assert session.saved is None and not session.done.is_set()


def test_images_named_after_something_else_arent_offered(folder: Path) -> None:
    pattern = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*-v\d+(?:-take\d+)?")  # as sidecar make's
    session = Session("A.", folder / "mira-v01.png", [], pattern)
    (folder / "valka-v03.png").write_bytes(PNG)  # Codex, saving for another sidecar
    (folder / "mira-v01.jpg").write_bytes(JPEG)  # the output's own name
    (folder / "ChatGPT Image.png").write_bytes(PNG)
    assert [path.name for path in session.waiting()] == ["ChatGPT Image.png", "mira-v01.jpg"]


def test_empty_files_arent_offered_until_they_have_content(session: Session, folder: Path) -> None:
    """Firefox creates the file empty and fills it in when the download ends."""
    (folder / "ChatGPT Image.png").touch()
    assert session.waiting() == []
    (folder / "ChatGPT Image.png").write_bytes(PNG)
    assert session.waiting() == [folder / "ChatGPT Image.png"]


def test_an_image_saved_with_the_outputs_name_in_capitals_is_used(
    session: Session, folder: Path
) -> None:
    (folder / "MIRA-V01.PNG").write_bytes(PNG)
    saved = session.take_waiting("MIRA-V01.PNG", Details())
    assert saved.path == folder / "mira-v01.png"
    assert [path.name for path in folder.iterdir()] == ["mira-v01.png"]


def test_nothing_is_saved_once_the_script_stopped_waiting(session: Session, folder: Path) -> None:
    session.close()
    with pytest.raises(ManualError, match="stopped waiting"):
        session.save_data(PNG, "pasted", Details())
    assert list(folder.iterdir()) == []


def test_a_negative_length_is_refused(server: Server, session: Session) -> None:
    connection = http.client.HTTPConnection("127.0.0.1", server.server_address[1], timeout=5)
    connection.putrequest("POST", f"/{session.token}/save")
    connection.putheader("Content-Length", "-1")
    connection.endheaders()
    assert connection.getresponse().status == 400

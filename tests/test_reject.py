"""book-library sidecar reject: keeping rejected images and their sidecars in _rejected/."""

from __future__ import annotations

import hashlib
import subprocess
from datetime import date
from pathlib import Path

import pytest

from book_companion.core.errors import BookError
from book_companion.core.sidecar import LIBRARY
from book_companion.library.cli import main
from helpers import Capture
from image_catalog import rejects
from image_catalog.rejects import Rejected, Rejection

SIDECAR = (
    "# Image prompt\n\n- Entity: Nell\n\n"
    "## Prompt\n> A portrait – “Nell”.\n\n## Notes\n- None.\n"
)
ENTITY = Path("author", "series", "characters", "nell")
INCOMING = Path("_incoming", "images")


def reject(path: Path, image: Path | None, rejection: Rejection) -> Rejected:
    """What book-library sidecar reject does with a sidecar of the library."""
    return rejects.reject(path, image, rejection, LIBRARY)


@pytest.fixture
def sidecar(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A sidecar in a small library, which is the current folder."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(rejects, "skill_version", lambda: "abc1234")
    INCOMING.mkdir(parents=True)
    return add_sidecar(ENTITY)


def add_sidecar(entity: Path, text: str = SIDECAR) -> Path:
    path = Path("books") / entity / "pics" / "nell-v01.prompt.md"
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8", newline="")
    return path


def add_image(name: str = "nell-v01.png", content: bytes = b"image") -> Path:
    path = INCOMING / name
    path.write_bytes(content)
    return path


def saved(name: str, content: bytes = b"image", entity: Path = ENTITY) -> Path:
    """Where an image is saved: its entity's path, then its name and a code."""
    code = hashlib.sha256(content).hexdigest()[:8]
    return Path.cwd() / "_rejected" / entity / f"{name}-{code}"


def all_files() -> dict[Path, bytes]:
    return {path: path.read_bytes() for path in Path().rglob("*") if path.is_file()}


def test_reject_moves_both_files_and_records_why(sidecar: Path) -> None:
    image = add_image()
    rejection = Rejection(reason="weird\nhand", note="the light is flat")
    assert reject(sidecar, image, rejection) == Rejected(saved("nell-v01"), False)

    folder = saved("nell-v01")
    assert not image.exists() and not sidecar.exists()
    assert sorted(path.name for path in folder.iterdir()) == ["image.png", "prompt.md"]
    assert (folder / "image.png").read_bytes() == b"image"
    assert (folder / "prompt.md").read_bytes().decode() == SIDECAR + (
        "\n## Rejection\n"
        f"- Rejected: {date.today().isoformat()}\n"
        "- Reason given by the user: weird hand\n"
        "- Noticed by the agent: the light is flat\n"
        "- Image: nell-v01.png\n"
        "- Sidecar: nell-v01.prompt.md (moved here)\n"
        "- Skill version when rejected (the prompt may be older): abc1234\n"
    )
    assert not list(Path("_rejected").glob("tmp-*"))


def test_a_missing_reason_is_not_made_up(sidecar: Path) -> None:
    folder = reject(sidecar, add_image(), Rejection(reason=" ")).folder
    text = (folder / "prompt.md").read_text(encoding="utf-8")
    assert "- Reason given by the user: not given\n" in text
    assert "- Noticed by the agent: nothing recorded\n" in text


@pytest.mark.parametrize(("before", "after"), [
    (b"One.\n", b"One.\n\nA\nB\n"),
    (b"One.", b"One.\n\nA\nB\n"),
    (b"One.\r\n", b"One.\r\n\r\nA\r\nB\r\n"),
])
def test_the_section_keeps_the_sidecar_and_its_line_breaks(before: bytes, after: bytes) -> None:
    assert rejects._add_section(before, "A\nB\n") == after


def test_the_folder_is_ignored_by_git_and_an_existing_rule_is_kept(sidecar: Path) -> None:
    subprocess.run(["git", "init", "-q"], check=True)
    reject(sidecar, add_image(), Rejection(keep_sidecar=True))
    status = ["git", "status", "--porcelain", "--untracked-files=all"]
    assert "_rejected" not in subprocess.run(status, capture_output=True, text=True).stdout

    ignore = Path("_rejected", ".gitignore")
    ignore.write_text("*.png\n", encoding="utf-8")
    reject(sidecar, add_image(content=b"other"), Rejection())
    assert ignore.read_text(encoding="utf-8") == "*.png\n"


def test_the_same_name_in_two_books_does_not_clash(sidecar: Path) -> None:
    entity = Path("author", "standalone", "book", "entities", "characters", "nell")
    other = add_sidecar(entity)
    first = reject(sidecar, add_image(), Rejection()).folder
    second = reject(other, add_image(), Rejection()).folder
    assert (first, second) == (saved("nell-v01"), saved("nell-v01", entity=entity))
    assert first.is_dir() and second.is_dir()


def test_a_reused_version_number_does_not_clash(sidecar: Path) -> None:
    first = reject(sidecar, add_image(), Rejection()).folder
    sidecar.write_text(SIDECAR, encoding="utf-8")
    second = reject(sidecar, add_image(content=b"other"), Rejection()).folder
    assert first.parent == second.parent and first != second
    assert (first / "image.png").read_bytes() == b"image"
    assert (second / "image.png").read_bytes() == b"other"


def test_the_sidecar_stays_until_its_last_take_is_rejected(sidecar: Path) -> None:
    first, second = add_image(), add_image("nell-v01-take2.png", b"other")
    result = reject(sidecar, second, Rejection())
    assert result == Rejected(saved("nell-v01-take2", b"other"), True)
    assert sidecar.read_text(encoding="utf-8") == SIDECAR and first.exists()
    assert "nell-v01.prompt.md (also kept in pics/)" in \
        (result.folder / "prompt.md").read_text(encoding="utf-8")

    # Without an image, it is the one still waiting under the sidecar's name.
    assert reject(sidecar, None, Rejection()) == Rejected(saved("nell-v01"), False)
    assert not first.exists() and not sidecar.exists()


def test_without_an_image_it_must_be_clear_which_one(sidecar: Path) -> None:
    with pytest.raises(BookError, match="no image named after nell-v01.prompt.md is waiting"):
        reject(sidecar, None, Rejection())
    add_image(), add_image("nell-v01-take2.png", b"other")
    with pytest.raises(BookError, match="several images from nell-v01.prompt.md are waiting: "
                                        "nell-v01.png, nell-v01-take2.png"):
        reject(sidecar, None, Rejection())


def test_the_sidecar_of_an_imported_image_stays(sidecar: Path) -> None:
    imported = sidecar.with_name("nell-v01.jpg")
    imported.write_bytes(b"imported")
    assert reject(sidecar, add_image("nell-v01-take2.png"), Rejection()).sidecar_kept
    assert sidecar.exists() and imported.read_bytes() == b"imported"


def test_the_sidecar_stays_when_asked(sidecar: Path) -> None:
    assert reject(sidecar, add_image(), Rejection(keep_sidecar=True)).sidecar_kept
    assert sidecar.exists()


def test_other_versions_do_not_keep_the_sidecar(sidecar: Path) -> None:
    add_image("nell-v010.png", b"other")
    add_image("nell-v01-take2-old.png", b"another")
    sidecar.with_name("nell-v02.png").write_bytes(b"imported")
    assert not reject(sidecar, add_image(), Rejection()).sidecar_kept


def test_an_image_with_its_own_name_can_be_rejected(sidecar: Path) -> None:
    add_image("nell-v01-take2.png", b"take2")
    image = add_image("Woman by the Sea, 2.PNG")
    result = reject(sidecar, image, Rejection())
    assert result == Rejected(saved("nell-v01"), True)  # kept for the take still waiting
    assert (result.folder / "image.png").read_bytes() == b"image"
    assert "- Image: Woman by the Sea, 2.PNG" in \
        (result.folder / "prompt.md").read_text("utf-8")


@pytest.mark.parametrize("name", ["nell-v02.png", "mira-v01-take2.png"])
def test_an_image_named_after_another_sidecar_is_refused(sidecar: Path, name: str) -> None:
    image = add_image(name)
    with pytest.raises(BookError, match=f"{name} is named after another sidecar"):
        reject(sidecar, image, Rejection())
    assert image.exists() and sidecar.exists() and not Path("_rejected").exists()


def test_an_image_already_saved_changes_nothing(sidecar: Path) -> None:
    reject(sidecar, add_image(), Rejection(keep_sidecar=True))
    add_image()
    before = all_files()
    with pytest.raises(BookError, match="already saved in"):
        reject(sidecar, INCOMING / "nell-v01.png", Rejection(reason="new"))
    assert all_files() == before


@pytest.mark.parametrize("step", ["write_bytes", "rename"])
def test_a_failed_save_removes_nothing(
        sidecar: Path, monkeypatch: pytest.MonkeyPatch, step: str) -> None:
    image = add_image()

    def fail(*arguments: object) -> None:
        raise OSError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr(Path, step, fail)
        with pytest.raises(OSError, match="disk full"):
            reject(sidecar, image, Rejection())
    assert image.read_bytes() == b"image"
    assert sidecar.read_text(encoding="utf-8") == SIDECAR
    assert list(Path("_rejected").glob("tmp-*")) == []
    assert not list(Path("_rejected").rglob("prompt.md"))


def test_it_says_where_the_copies_are_if_the_old_files_stay(
        sidecar: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    image = add_image()

    def fail(path: Path) -> None:
        raise PermissionError("in use")

    monkeypatch.setattr(Path, "unlink", fail)
    with pytest.raises(BookError, match="both files are saved in .*in use"):
        reject(sidecar, image, Rejection())
    assert image.exists() and sidecar.exists()
    assert (saved("nell-v01") / "image.png").is_file()


def test_only_a_sidecar_in_pics_and_a_waiting_image_are_accepted(sidecar: Path) -> None:
    image = add_image()
    imported = sidecar.with_name("nell-v01.png")
    imported.write_bytes(b"imported")
    description = sidecar.with_name("description.md")
    description.touch()
    outside = Path("nell-v01.prompt.md")
    outside.write_text(SIDECAR, encoding="utf-8")
    notes = INCOMING / "nell-v01.txt"
    notes.touch()
    before = all_files()
    for arguments, error in (
        ((sidecar, imported), "imported images stay in the library"),
        ((sidecar, INCOMING / "missing.png"), "isn't a file"),
        ((sidecar, notes), "isn't an image"),
        ((description, image), r"isn't a \.prompt\.md file"),
        ((outside, image), "isn't a sidecar in an entity's pics/"),
    ):
        with pytest.raises(BookError, match=error):
            reject(*arguments, Rejection())
    assert all_files() == before


def test_it_works_from_any_folder_with_full_paths(
        sidecar: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    folder = saved("nell-v01")
    paths = sidecar.resolve(), add_image().resolve()
    monkeypatch.chdir(sidecar.parent)
    assert reject(*paths, Rejection()).folder.resolve() == folder.resolve()


def test_skill_version_is_the_commit_of_this_repository_only(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    checkout = tmp_path.resolve() / "checkout"
    (checkout / "plugins").mkdir(parents=True)
    skill = checkout / "plugins" / "SKILL.md"
    skill.touch()

    def git(*arguments: str) -> str:
        identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
        command = ["git", "-C", str(checkout), *identity, "-c", "commit.gpgsign=false",
                   *arguments]
        return subprocess.run(command, capture_output=True, text=True, check=True).stdout.strip()

    git("init", "-q")
    git("add", ".")
    git("commit", "-q", "-m", "First")
    commit = git("rev-parse", "--short", "HEAD")

    monkeypatch.setattr(rejects, "CHECKOUT", checkout)
    assert rejects.skill_version() == commit
    skill.write_text("changed", encoding="utf-8")
    assert rejects.skill_version() == f"{commit}, with uncommitted changes"
    monkeypatch.setattr(rejects, "CHECKOUT", checkout / "plugins")
    assert rejects.skill_version() == "unknown"


def test_skill_version_is_unknown_without_git(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*arguments: object, **options: object) -> None:
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", fail)
    assert rejects.skill_version() == "unknown"


def test_cli_reject(sidecar: Path, capsys: Capture) -> None:
    add_image()
    assert main(["sidecar", "reject", str(sidecar), "--reason", "too old"]) == 0
    out = capsys.readouterr().out
    assert out == f"Saved: _rejected/{ENTITY.as_posix()}/{saved('nell-v01').name}\n" \
                  "Sidecar: moved\n"
    assert main(["sidecar", "reject", str(sidecar)]) == 2
    assert capsys.readouterr().err.startswith("error: ")

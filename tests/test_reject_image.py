"""The book-images skill's script that saves rejected images."""

import hashlib
import subprocess
from datetime import date
from pathlib import Path

import pytest

import reject_image
from book_companion.core import layout
from reject_image import RejectError, Rejection

SIDECAR = (
    "# Image prompt\n\n- Original image filename: not supplied yet\n\n"
    "## Prompt\n> A portrait – “Nell”.\n\n## Notes\n- None.\n"
)
ENTITY = Path("author", "series", "characters", "nell")
INCOMING = Path("_incoming", "images")


@pytest.fixture
def sidecar(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A sidecar in a small library, which is the current folder."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(reject_image, "skill_version", lambda: "abc1234")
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


def folder_name(name: str, content: bytes = b"image") -> str:
    return f"{name}-{hashlib.sha256(content).hexdigest()[:8]}"


def all_files() -> dict[Path, bytes]:
    return {path: path.read_bytes() for path in Path().rglob("*") if path.is_file()}


def test_the_names_match_the_library_layout() -> None:
    assert str(reject_image.BOOKS) == layout.BOOKS
    assert reject_image.INCOMING == Path(layout.INCOMING, layout.INCOMING_IMAGES)
    assert reject_image.PICS == layout.PICS
    assert reject_image.PROMPT_SUFFIX == layout.PROMPT_SUFFIX
    assert reject_image.IMAGE_SUFFIXES == layout.IMAGE_SUFFIXES


def test_reject_moves_both_files_and_records_why(sidecar: Path) -> None:
    image = add_image()
    rejection = Rejection(reason="weird\nhand", note="the light is flat")
    destination, kept = reject_image.reject(sidecar, image, rejection)

    assert destination == Path("_rejected") / ENTITY / folder_name("nell-v01")
    assert not kept and not image.exists() and not sidecar.exists()
    assert sorted(path.name for path in destination.iterdir()) == ["image.png", "prompt.md"]
    assert (destination / "image.png").read_bytes() == b"image"
    assert (destination / "prompt.md").read_bytes().decode() == SIDECAR + (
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
    destination, _ = reject_image.reject(sidecar, add_image(), Rejection(reason=" "))
    text = (destination / "prompt.md").read_text(encoding="utf-8")
    assert "- Reason given by the user: not given\n" in text
    assert "- Noticed by the agent: nothing recorded\n" in text


@pytest.mark.parametrize(
    ("before", "after"),
    [
        (b"One.\n", b"One.\n\nA\nB\n"),
        (b"One.", b"One.\n\nA\nB\n"),
        (b"One.\r\n", b"One.\r\n\r\nA\r\nB\r\n"),
    ],
)
def test_add_section_keeps_the_sidecar_and_its_line_breaks(before: bytes, after: bytes) -> None:
    assert reject_image.add_section(before, "A\nB\n") == after


def test_the_folder_is_ignored_by_git_and_an_existing_rule_is_kept(sidecar: Path) -> None:
    subprocess.run(["git", "init", "-q"], check=True)
    reject_image.reject(sidecar, add_image(), Rejection(keep_sidecar=True))
    status = ["git", "status", "--porcelain", "--untracked-files=all"]
    assert "_rejected" not in subprocess.run(status, capture_output=True, text=True).stdout

    ignore = Path("_rejected", ".gitignore")
    ignore.write_text("*.png\n", encoding="utf-8")
    reject_image.reject(sidecar, add_image(content=b"other"), Rejection())
    assert ignore.read_text(encoding="utf-8") == "*.png\n"


def test_the_same_name_in_two_books_does_not_clash(sidecar: Path) -> None:
    other = add_sidecar(Path("author", "standalone", "book", "entities", "characters", "nell"))
    first, _ = reject_image.reject(sidecar, add_image(), Rejection())
    second, _ = reject_image.reject(other, add_image(), Rejection())
    assert first != second and first.is_dir() and second.is_dir()


def test_a_reused_version_number_does_not_clash(sidecar: Path) -> None:
    first, _ = reject_image.reject(sidecar, add_image(), Rejection())
    sidecar.write_text(SIDECAR, encoding="utf-8")
    second, _ = reject_image.reject(sidecar, add_image(content=b"other"), Rejection())
    assert first.parent == second.parent and first != second
    assert (first / "image.png").read_bytes() == b"image"
    assert (second / "image.png").read_bytes() == b"other"


def test_the_sidecar_stays_until_its_last_take_is_rejected(sidecar: Path) -> None:
    first, second = add_image(), add_image("nell-v01-take2.png", b"other")
    destination, kept = reject_image.reject(sidecar, second, Rejection())
    assert destination.name == folder_name("nell-v01-take2", b"other")
    assert kept and sidecar.read_text(encoding="utf-8") == SIDECAR and first.exists()
    saved = (destination / "prompt.md").read_text(encoding="utf-8")
    assert "nell-v01.prompt.md (also kept in pics/)" in saved

    _, kept = reject_image.reject(sidecar, first, Rejection())
    assert not kept and not sidecar.exists()


def test_the_sidecar_of_an_imported_image_stays(sidecar: Path) -> None:
    imported = sidecar.with_name("nell-v01.jpg")
    imported.write_bytes(b"imported")
    _, kept = reject_image.reject(sidecar, add_image("nell-v01-take2.png"), Rejection())
    assert kept and sidecar.exists() and imported.read_bytes() == b"imported"


def test_the_sidecar_stays_when_asked(sidecar: Path) -> None:
    _, kept = reject_image.reject(sidecar, add_image(), Rejection(keep_sidecar=True))
    assert kept and sidecar.exists()


def test_other_versions_do_not_keep_the_sidecar(sidecar: Path) -> None:
    add_image("nell-v010.png", b"other")
    add_image("nell-v01-take2-old.png", b"another")
    sidecar.with_name("nell-v02.png").write_bytes(b"imported")
    _, kept = reject_image.reject(sidecar, add_image(), Rejection())
    assert not kept


def test_an_image_with_its_own_name_must_be_listed_in_the_sidecar(sidecar: Path) -> None:
    image = add_image("Woman by the Sea, 2.PNG")
    with pytest.raises(RejectError, match="may not belong"):
        reject_image.reject(sidecar, image, Rejection())
    assert image.exists() and sidecar.exists() and not Path("_rejected").exists()

    # A mention anywhere else, such as a reference picture in the notes, isn't enough.
    sidecar.write_text(SIDECAR + f"- Reference: {image.name}\n", encoding="utf-8")
    with pytest.raises(RejectError, match="may not belong"):
        reject_image.reject(sidecar, image, Rejection())

    listed = SIDECAR.replace("not supplied yet", f"first.png, {image.name}")
    sidecar.write_text(listed, encoding="utf-8", newline="\r\n")
    add_image("first.png", b"first")
    destination, kept = reject_image.reject(sidecar, image, Rejection())
    assert kept
    assert destination.name == folder_name("nell-v01")
    assert (destination / "image.png").read_bytes() == b"image"
    assert "- Image: Woman by the Sea, 2.PNG" in (destination / "prompt.md").read_text("utf-8")


def test_an_image_already_saved_changes_nothing(sidecar: Path) -> None:
    reject_image.reject(sidecar, add_image(), Rejection(keep_sidecar=True))
    add_image()
    before = all_files()
    with pytest.raises(RejectError, match="already saved in"):
        reject_image.reject(sidecar, INCOMING / "nell-v01.png", Rejection(reason="new"))
    assert all_files() == before


@pytest.mark.parametrize("step", ["write_bytes", "rename"])
def test_a_failed_save_removes_nothing(
    sidecar: Path, monkeypatch: pytest.MonkeyPatch, step: str
) -> None:
    image = add_image()

    def fail(*arguments: object) -> None:
        raise OSError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr(Path, step, fail)
        with pytest.raises(OSError, match="disk full"):
            reject_image.reject(sidecar, image, Rejection())
    assert image.read_bytes() == b"image"
    assert sidecar.read_text(encoding="utf-8") == SIDECAR
    assert list(Path("_rejected").glob("tmp-*")) == []
    assert not list(Path("_rejected").rglob("prompt.md"))


def test_it_says_where_the_copies_are_if_the_old_files_stay(
    sidecar: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    image = add_image()

    def fail(path: Path) -> None:
        raise PermissionError("in use")

    monkeypatch.setattr(Path, "unlink", fail)
    with pytest.raises(RejectError, match="both files are saved in .*in use"):
        reject_image.reject(sidecar, image, Rejection())
    assert image.exists() and sidecar.exists()
    assert (Path("_rejected") / ENTITY / folder_name("nell-v01") / "image.png").is_file()


def test_only_a_sidecar_in_pics_and_a_staged_image_are_accepted(
    sidecar: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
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
        ((sidecar, imported), "imported images are never rejected"),
        ((sidecar, INCOMING / "missing.png"), "isn't a file"),
        ((sidecar, notes), "isn't an image"),
        ((description, image), r"isn't a \.prompt\.md file"),
        ((outside, image), "isn't in a pics folder"),
    ):
        with pytest.raises(RejectError, match=error):
            reject_image.reject(*arguments, Rejection())
    assert all_files() == before

    absolute = sidecar.resolve(), image.resolve()
    monkeypatch.chdir("books")
    with pytest.raises(RejectError, match="library root"):
        reject_image.reject(*absolute, Rejection())


def test_full_paths_work_too(sidecar: Path) -> None:
    destination, _ = reject_image.reject(sidecar.resolve(), add_image().resolve(), Rejection())
    assert destination == Path("_rejected") / ENTITY / folder_name("nell-v01")


def test_skill_version_is_the_commit_of_this_repository_only(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    plugin = tmp_path.resolve() / "plugin"
    (plugin / "skills").mkdir(parents=True)
    skill = plugin / "skills" / "SKILL.md"
    skill.touch()

    def git(*arguments: str) -> str:
        identity = ["-c", "user.name=Test", "-c", "user.email=test@example.com"]
        command = ["git", "-C", str(plugin), *identity, "-c", "commit.gpgsign=false", *arguments]
        return subprocess.run(command, capture_output=True, text=True, check=True).stdout.strip()

    git("init", "-q")
    git("add", ".")
    git("commit", "-q", "-m", "First")
    commit = git("rev-parse", "--short", "HEAD")

    monkeypatch.setattr(reject_image, "PLUGIN", plugin)
    assert reject_image.skill_version() == commit
    skill.write_text("changed", encoding="utf-8")
    assert reject_image.skill_version() == f"{commit}, with uncommitted changes"
    monkeypatch.setattr(reject_image, "PLUGIN", plugin / "skills")
    assert reject_image.skill_version() == "unknown"


def test_skill_version_is_unknown_without_git(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(*arguments: object, **options: object) -> None:
        raise FileNotFoundError("git")

    monkeypatch.setattr(subprocess, "run", fail)
    assert reject_image.skill_version() == "unknown"


def test_main_reports_the_result(
    sidecar: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    command = ["reject_image.py", str(sidecar), str(add_image()), "--reason", "too old"]
    monkeypatch.setattr("sys.argv", command)
    assert reject_image.main() == 0
    assert capsys.readouterr().out.startswith("Saved: _rejected")
    assert reject_image.main() == 1
    assert "Not finished:" in capsys.readouterr().err

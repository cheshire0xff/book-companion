"""book-library sidecar make. Codex and the manual page are never run here."""

import re
from pathlib import Path

import pytest

from book_companion.core import sidecar
from book_companion.core.errors import BookError
from book_companion.core.sidecar import LIBRARY
from book_companion.library.cli import main
from helpers import make_library, write
from helpers import sidecar as sidecar_text
from image_catalog import make as shared_make
from image_catalog import sidecars
from image_catalog.sidecars import Tool
from image_making import codex, manual

MIRA = Path("books/jane-doe/night-saga/characters/mira-vale/pics")
ARMORED = MIRA / "mira-armored-v01.prompt.md"  # says that Codex makes the image
CLOAK = MIRA / "mira-cloak-v01.prompt.md"  # doesn't
PORTRAIT = MIRA / "mira-portrait-v01.png"
REFERENCES = f"1. `{PORTRAIT.as_posix()}`: her face\n2. `{PORTRAIT.as_posix()}`: her cloak"

Made = tuple[str, Path, list[Path], re.Pattern[str] | None]


def make(path: Path, tool: Tool = Tool.CODEX) -> int:
    """What book-library sidecar make does with a sidecar of the library."""
    return shared_make.make(path, LIBRARY, tool)


def choose_output(root: Path, path: Path) -> Path:
    return shared_make.choose_output(root, path, LIBRARY)


@pytest.fixture
def library(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The synthetic library, which is the current folder, with a sidecar for the page."""
    root = make_library(tmp_path / "library")
    write(root / CLOAK, sidecar_text("Mira, cloaked", REFERENCES, "> One – “two”.\n>\n> Three."))
    monkeypatch.chdir(root)
    return root


@pytest.fixture
def made(monkeypatch: pytest.MonkeyPatch) -> list[Made]:
    """What the image tools are asked to make; they make nothing and return 0."""
    calls: list[Made] = []

    def fake_codex(prompt: str, output: Path, references: list[Path]) -> int:
        calls.append((prompt, output, references, None))
        return 0

    def fake_manual(prompt: str, output: Path, references: list[Path],
                    skip: re.Pattern[str] | None = None) -> int:
        calls.append((prompt, output, references, skip))
        return 0

    monkeypatch.setattr(codex, "make", fake_codex)
    monkeypatch.setattr(manual, "make", fake_manual)
    return calls


def test_codex_gets_the_exact_prompt_and_the_pictures(library: Path, made: list[Made]) -> None:
    assert make(ARMORED) == 0
    assert made == [("A woman with grey eyes.", library / "_incoming" / "images" /
                     "mira-armored-v01.png", [library / PORTRAIT], None)]


def test_the_page_gets_the_exact_prompt_and_the_pictures_in_order(
        library: Path, made: list[Made]) -> None:
    assert make(CLOAK, Tool.MANUAL) == 0
    [(prompt, output, references, skip)] = made
    assert prompt == "One – “two”.\n\nThree."
    assert output == library / "_incoming" / "images" / "mira-cloak-v01.png"
    assert references == [library / PORTRAIT, library / PORTRAIT]
    assert skip is sidecars.SIDECAR_NAMED


def test_the_page_skips_images_named_after_other_sidecars() -> None:
    assert sidecars.SIDECAR_NAMED.fullmatch("valka-portrait-v05-take2")
    assert not sidecars.SIDECAR_NAMED.fullmatch("ChatGPT Image")


def test_it_works_from_any_folder_with_a_full_path(library: Path, made: list[Made],
                                                   monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(library.parent)
    assert make(library / ARMORED) == 0
    assert made[0][1] == library / "_incoming" / "images" / "mira-armored-v01.png"


def test_choose_output_numbers_further_takes(library: Path) -> None:
    names = []
    for _ in range(3):
        output = choose_output(library, ARMORED)
        output.touch()
        names.append(output.name)
    assert names == [
        "mira-armored-v01.png",
        "mira-armored-v01-take2.png",
        "mira-armored-v01-take3.png",
    ]


def test_choose_output_skips_a_name_used_with_another_extension(library: Path) -> None:
    (library / "_incoming" / "images" / "mira-armored-v01.jpg").touch()
    assert choose_output(library, ARMORED).name == "mira-armored-v01-take2.png"


def test_choose_output_needs_the_incoming_folder(library: Path) -> None:
    (library / "_incoming" / "images" / ".gitkeep").unlink()
    (library / "_incoming" / "images").rmdir()
    with pytest.raises(BookError, match="has no _incoming/images/ folder"):
        choose_output(library, ARMORED)


# -- what the sidecar must say ------------------------------------------------


def refused(path: Path, tool: Tool, capsys: pytest.CaptureFixture[str],
            made: list[Made]) -> str:
    assert make(path, tool) == 1
    assert made == []
    error = capsys.readouterr().err
    assert error.startswith("No image saved: ")
    return error


def test_it_refuses_a_sidecar_with_problems(
        library: Path, made: list[Made], capsys: pytest.CaptureFixture[str]) -> None:
    (library / PORTRAIT).unlink()
    error = refused(ARMORED, Tool.CODEX, capsys, made)
    assert "can't be used yet" in error
    assert "reference picture 1 isn't in the library" in error


def test_it_refuses_a_sidecar_whose_image_is_imported(
        library: Path, made: list[Made], capsys: pytest.CaptureFixture[str]) -> None:
    error = refused(PORTRAIT.with_suffix(".prompt.md"), Tool.MANUAL, capsys, made)
    assert "already has an imported image, mira-portrait-v01" in error


def test_codex_needs_a_sidecar_that_says_codex_makes_the_image(
        library: Path, made: list[Made], capsys: pytest.CaptureFixture[str]) -> None:
    error = refused(CLOAK, Tool.CODEX, capsys, made)
    assert "doesn't say that Codex makes the image" in error
    assert f"'- Cost: {sidecar.CODEX_FIELDS[sidecar.Field.COST]}'" in error


def test_the_page_needs_a_sidecar_that_doesnt_say_codex_makes_the_image(
        library: Path, made: list[Made], capsys: pytest.CaptureFixture[str]) -> None:
    assert "says that Codex makes the image" in refused(ARMORED, Tool.MANUAL, capsys, made)


def test_it_needs_a_sidecar_in_pics(
        library: Path, made: list[Made], capsys: pytest.CaptureFixture[str]) -> None:
    outside = write(library / "mira-v01.prompt.md", (library / ARMORED).read_text("utf-8"))
    assert "isn't a sidecar in an entity's pics/" in refused(outside, Tool.CODEX, capsys, made)


# -- the command ------------------------------------------------------------------


def test_cli_uses_codex_unless_told_otherwise(library: Path, made: list[Made]) -> None:
    assert main(["sidecar", "make", str(ARMORED)]) == 0
    assert main(["sidecar", "make", "--tool", "manual", str(CLOAK)]) == 0
    assert [skip is None for *_, skip in made] == [True, False]


def test_cli_passes_on_the_tools_exit_status(
        library: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(codex, "make", lambda prompt, output, references: 1)
    assert main(["sidecar", "make", str(ARMORED)]) == 1


def test_references_come_only_from_the_sidecar(library: Path, made: list[Made]) -> None:
    with pytest.raises(SystemExit):
        main(["sidecar", "make", str(ARMORED), "--reference", "a.png"])
    assert made == []

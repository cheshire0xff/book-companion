"""The book-images skill's script. The generate-image script is never run here."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import generate_book_image
import manual_image
from book_companion.core import layout, sidecar
from book_companion.library import sidecars
from generate_book_image import Request, SidecarError
from helpers import make_library, write

MIRA = "books/jane-doe/night-saga/characters/mira-vale/pics"
ARMORED = Path(MIRA, "mira-armored-v01.prompt.md")
PORTRAIT = Path(MIRA, "mira-portrait-v01.png")

needs_book_library = pytest.mark.skipif(
    shutil.which("book-library") is None, reason="book-library isn't on the PATH"
)


@pytest.fixture
def library(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The synthetic library, which is the current folder."""
    root = make_library(tmp_path / "library")
    monkeypatch.chdir(root)
    return root


@needs_book_library
def test_read_sidecar_gives_the_prompt_and_the_pictures(library: Path) -> None:
    assert generate_book_image.read_sidecar(ARMORED, "codex") == Request(
        "A woman with grey eyes.", [library / PORTRAIT]
    )


@needs_book_library
def test_read_sidecar_refuses_a_sidecar_with_problems(library: Path) -> None:
    (library / PORTRAIT).unlink()
    with pytest.raises(SidecarError, match="can't be used yet") as error:
        generate_book_image.read_sidecar(ARMORED, "codex")
    assert "reference picture 1 isn't in the library" in str(error.value)


@needs_book_library
def test_read_sidecar_keeps_the_exact_prompt(library: Path) -> None:
    text = (library / ARMORED).read_text(encoding="utf-8")
    prompt = "> One – “two”.\n>\n> Three."
    write(library / ARMORED, text.replace("> A woman with grey eyes.", prompt))
    assert generate_book_image.read_sidecar(ARMORED, "codex").prompt == "One – “two”.\n\nThree."


def test_read_sidecar_needs_book_library(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: None)
    with pytest.raises(SidecarError, match="book-library isn't installed; install it with: uv"):
        generate_book_image.read_sidecar(ARMORED, "codex")


def test_read_sidecar_asks_to_update_an_old_book_library(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def old(command: list[str], **options: object) -> subprocess.CompletedProcess[str]:
        assert command[1:] == ["sidecar", "check", "--json", "--tool", "codex", str(ARMORED)]
        error = "book-library: error: argument command: invalid choice: 'sidecar'"
        return subprocess.CompletedProcess(command, 2, "", error)

    monkeypatch.setattr(shutil, "which", lambda name: "book-library")
    monkeypatch.setattr(subprocess, "run", old)
    with pytest.raises(SidecarError, match="invalid choice.*update it") as error:
        generate_book_image.read_sidecar(ARMORED, "codex")
    assert generate_book_image.INSTALL in str(error.value)


def test_choose_output_numbers_further_takes(library: Path) -> None:
    names = []
    for _ in range(3):
        output = generate_book_image.choose_output(ARMORED)
        output.touch()
        names.append(output.name)
    assert names == [
        "mira-armored-v01.png",
        "mira-armored-v01-take2.png",
        "mira-armored-v01-take3.png",
    ]


def test_choose_output_needs_a_sidecar_and_the_library_root(
    library: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(SidecarError, match="isn't a .prompt.md file"):
        generate_book_image.choose_output(ARMORED.with_name("description.md"))
    monkeypatch.chdir(library / "_incoming")
    with pytest.raises(SidecarError, match="library root"):
        generate_book_image.choose_output(ARMORED)


def test_choose_output_skips_a_name_used_with_another_extension(library: Path) -> None:
    (library / "_incoming" / "images" / "mira-armored-v01.jpg").touch()
    assert generate_book_image.choose_output(ARMORED).name == "mira-armored-v01-take2.png"


def test_the_copied_naming_rules_match_book_library() -> None:
    """The skill scripts can't import the package, so they keep copies of its rules."""
    assert generate_book_image.SIDECAR_NAMED == sidecars._SIDECAR_NAMED.pattern
    assert set(generate_book_image.IMAGE_SUFFIXES) == layout.IMAGE_SUFFIXES
    assert manual_image.IMAGE_SUFFIXES == layout.IMAGE_SUFFIXES
    assert generate_book_image.PROMPT_SUFFIX == layout.PROMPT_SUFFIX


def test_the_shared_scripts_are_in_the_next_skill_folder() -> None:
    assert all(script.is_file() for script in generate_book_image.TOOLS.values())


@pytest.mark.parametrize("tool", ["codex", "manual"])
def test_generate_passes_on_the_exact_prompt_and_the_references_in_order(
    library: Path, monkeypatch: pytest.MonkeyPatch, tool: str
) -> None:
    request = Request("One – “two”.\n\nThree.", [Path("b.png"), Path("a.png")])
    checked = []

    def read_sidecar(sidecar: Path, tool: str) -> Request:
        checked.append(tool)
        return request

    monkeypatch.setattr(generate_book_image, "read_sidecar", read_sidecar)

    def fake_run(command: list[str], **options: object) -> subprocess.CompletedProcess[bytes]:
        script = command.index(str(generate_book_image.TOOLS[tool]))
        assert command[:script] == ["uv", "run", "--script"]
        prompt_file, *arguments = command[script + 1 :]
        assert Path(prompt_file).read_bytes() == "One – “two”.\n\nThree.".encode()
        assert arguments == [
            "--output",
            str(Path("_incoming", "images", "mira-armored-v01.png")),
            "--reference",
            "b.png",
            "--reference",
            "a.png",
            *(["--skip", generate_book_image.SIDECAR_NAMED] if tool == "manual" else []),
        ]
        return subprocess.CompletedProcess(command, 1)

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert generate_book_image.generate(ARMORED, tool) == 1
    assert checked == [tool]


def test_generate_says_when_the_shared_script_is_missing(
    library: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        generate_book_image, "read_sidecar", lambda sidecar, tool: Request("A.", [])
    )
    monkeypatch.setitem(generate_book_image.TOOLS, "codex", library / "missing.py")
    with pytest.raises(SidecarError, match="generate-image skill's script is missing"):
        generate_book_image.generate(ARMORED)


def test_references_come_only_from_the_sidecar(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["x", str(ARMORED), "--reference", "a.png"])
    with pytest.raises(SystemExit):
        generate_book_image.main()


# -- what the sidecar must say ------------------------------------------------


@needs_book_library
def test_read_sidecar_refuses_a_sidecar_whose_image_is_imported(library: Path) -> None:
    with pytest.raises(SidecarError, match="already has an imported image, mira-portrait-v01"):
        generate_book_image.read_sidecar(PORTRAIT.with_suffix(".prompt.md"), "manual")


@needs_book_library
def test_read_sidecar_needs_a_sidecar_that_says_codex_makes_the_image(library: Path) -> None:
    cost = sidecar.CODEX_FIELDS[sidecar.Field.COST]
    text = (library / ARMORED).read_text(encoding="utf-8")
    write(library / ARMORED, text.replace(cost, "not supplied"))
    with pytest.raises(SidecarError, match="doesn't say that Codex makes the image") as error:
        generate_book_image.read_sidecar(ARMORED, "codex")
    assert f"'- Cost: {cost}'" in str(error.value)

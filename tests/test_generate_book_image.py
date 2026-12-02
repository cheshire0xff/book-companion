"""The book-images skill's script. The generate-image script is never run here."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

import generate_book_image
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
    assert generate_book_image.read_sidecar(ARMORED) == Request(
        "A woman with grey eyes.", [library / PORTRAIT]
    )


@needs_book_library
def test_read_sidecar_refuses_a_sidecar_with_problems(library: Path) -> None:
    (library / PORTRAIT).unlink()
    with pytest.raises(SidecarError, match="can't be used yet") as error:
        generate_book_image.read_sidecar(ARMORED)
    assert "reference picture 1 isn't in the library" in str(error.value)


@needs_book_library
def test_read_sidecar_keeps_the_exact_prompt(library: Path) -> None:
    text = (library / ARMORED).read_text(encoding="utf-8")
    prompt = "> One – “two”.\n>\n> Three."
    write(library / ARMORED, text.replace("> A woman with grey eyes.", prompt))
    assert generate_book_image.read_sidecar(ARMORED).prompt == "One – “two”.\n\nThree."


def test_read_sidecar_needs_book_library(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: None)
    with pytest.raises(SidecarError, match="book-library isn't installed; install it with: uv"):
        generate_book_image.read_sidecar(ARMORED)


def test_read_sidecar_asks_to_update_an_old_book_library(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def old(command: list[str], **options: object) -> subprocess.CompletedProcess[str]:
        assert command[1:] == ["sidecar", "check", "--json", str(ARMORED)]
        error = "book-library: error: argument command: invalid choice: 'sidecar'"
        return subprocess.CompletedProcess(command, 2, "", error)

    monkeypatch.setattr(shutil, "which", lambda name: "book-library")
    monkeypatch.setattr(subprocess, "run", old)
    with pytest.raises(SidecarError, match="invalid choice.*update it") as error:
        generate_book_image.read_sidecar(ARMORED)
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


def test_the_shared_script_is_in_the_next_skill_folder() -> None:
    assert generate_book_image.GENERATOR.is_file()


def test_generate_passes_on_the_exact_prompt_and_the_references_in_order(
    library: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    request = Request("One – “two”.\n\nThree.", [Path("b.png"), Path("a.png")])
    monkeypatch.setattr(generate_book_image, "read_sidecar", lambda sidecar: request)

    def fake_run(command: list[str], **options: object) -> subprocess.CompletedProcess[bytes]:
        script = command.index(str(generate_book_image.GENERATOR))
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
        ]
        return subprocess.CompletedProcess(command, 1)

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert generate_book_image.generate(ARMORED) == 1


def test_generate_says_when_the_shared_script_is_missing(
    library: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(generate_book_image, "read_sidecar", lambda sidecar: Request("A.", []))
    monkeypatch.setattr(generate_book_image, "GENERATOR", library / "missing.py")
    with pytest.raises(SidecarError, match="generate-image skill's script is missing"):
        generate_book_image.generate(ARMORED)


def test_references_come_only_from_the_sidecar(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["x", str(ARMORED), "--reference", "a.png"])
    with pytest.raises(SystemExit):
        generate_book_image.main()


# -- recording the image ------------------------------------------------------

SAVED = (
    "Saved: _incoming\\images\\mira-armored-v01.png\n"
    "Original: C:\\Users\\u\\.codex\\generated_images\\019a-s1\\exec-1.png\n"
)


@needs_book_library
def test_read_sidecar_refuses_a_sidecar_whose_image_is_imported(library: Path) -> None:
    with pytest.raises(SidecarError, match="already has an imported image, mira-portrait-v01"):
        generate_book_image.read_sidecar(PORTRAIT.with_suffix(".prompt.md"))


def test_codex_note() -> None:
    first = Path("_incoming", "images", "mira-armored-v01.png")
    take2 = first.with_name("mira-armored-v01-take2.png")
    assert generate_book_image.codex_note(SAVED, ARMORED, first) in (
        "Codex original: generated_images/019a-s1/exec-1.png",  # on Windows
        "Codex original: C:\\Users\\u\\.codex\\generated_images\\019a-s1\\exec-1.png",
    )
    posix = "Original: /home/u/.codex/generated_images/s2/exec-2.png\n"
    assert generate_book_image.codex_note(posix, ARMORED, take2) == (
        "Codex original of mira-armored-v01-take2.png: generated_images/s2/exec-2.png"
    )
    assert generate_book_image.codex_note("Saved: x.png\n", ARMORED, first) == (
        "Codex original: not reported"
    )


def test_generate_records_a_saved_image(library: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(generate_book_image, "read_sidecar", lambda sidecar: Request("A.", []))
    recorded: list[tuple[Path, Path, str]] = []
    monkeypatch.setattr(
        generate_book_image, "record", lambda *arguments: recorded.append(arguments)
    )

    def made(command: list[str], **options: object) -> subprocess.CompletedProcess[str]:
        Path(command[command.index("--output") + 1]).write_bytes(b"png")
        return subprocess.CompletedProcess(command, 0, SAVED)

    monkeypatch.setattr(subprocess, "run", made)
    assert generate_book_image.generate(ARMORED) == 0
    assert recorded == [(ARMORED, Path("_incoming", "images", "mira-armored-v01.png"), SAVED)]


@needs_book_library
def test_record_fills_in_the_sidecar(library: Path, capsys: pytest.CaptureFixture[str]) -> None:
    output = library / "_incoming" / "images" / "mira-armored-v01.png"
    output.write_bytes(b"png")
    report = "Original: /home/u/.codex/generated_images/s2/exec-2.png\n"
    generate_book_image.record(ARMORED, Path("_incoming", "images", output.name), report)
    assert capsys.readouterr().out.startswith("Recorded in ")
    text = (library / ARMORED).read_text(encoding="utf-8")
    assert "- Status: image generated with Codex; not yet imported\n" in text
    assert "- Original image filename: mira-armored-v01.png\n" in text
    assert f"- Image model: {generate_book_image.IMAGE_MODEL}\n" in text
    assert f"- Cost: {generate_book_image.COST}\n" in text
    assert text.endswith("## Notes\n- Codex original: generated_images/s2/exec-2.png\n")


@needs_book_library
def test_record_reports_book_librarys_error_and_the_command_to_run(library: Path) -> None:
    with pytest.raises(generate_book_image.RecordError, match="isn't a file") as error:
        generate_book_image.record(ARMORED, Path("_incoming", "images", "gone.png"), "")
    command = str(error.value).split("record it with: ")[1]
    assert command.startswith(f"book-library sidecar generated {ARMORED} ")
    assert "--image-model \"not reported (Codex's built-in image tool)\"" in command
    assert "--note 'Codex original of gone.png: not reported'" in command


def test_record_says_what_to_run_without_book_library(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: None)
    with pytest.raises(generate_book_image.RecordError, match="Record it with: book-library "):
        generate_book_image.record(ARMORED, Path("x.png"), "")


def test_main_says_when_the_image_was_saved_but_not_recorded(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail(sidecar: Path) -> int:
        raise generate_book_image.RecordError("disk full")

    monkeypatch.setattr(generate_book_image, "generate", fail)
    monkeypatch.setattr(sys, "argv", ["x", str(ARMORED)])
    assert generate_book_image.main() == 1
    assert capsys.readouterr().err.startswith("The image was saved, but ")

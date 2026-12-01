"""The book-images skill's script. The generate-image script is never run here."""

import subprocess
from pathlib import Path

import pytest

import generate_book_image
from generate_book_image import SidecarError

SIDECAR = "# Image prompt\n\n- Entity: Nell\n\n## Prompt\n> A portrait.\n\n## Notes\n- None.\n"


@pytest.fixture
def sidecar(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A sidecar in an otherwise empty library, which is the current folder."""
    (tmp_path / "_incoming" / "images").mkdir(parents=True)
    path = tmp_path / "nell-portrait-v01.prompt.md"
    path.write_text(SIDECAR, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    return path


def test_read_prompt(sidecar: Path) -> None:
    assert generate_book_image.read_prompt(sidecar) == "A portrait."


def test_read_prompt_keeps_every_quoted_paragraph(sidecar: Path) -> None:
    sidecar.write_text("## Prompt\n\n> One – “two”.\n>\n> Three.\n\n> Four.\n", encoding="utf-8")
    assert generate_book_image.read_prompt(sidecar) == "One – “two”.\n\nThree.\n\nFour."


@pytest.mark.parametrize(
    ("text", "error"),
    [
        ("# Image prompt\n", "one '## Prompt' section"),
        ("## Prompt\n> One.\n## Prompt\n> Two.\n", "one '## Prompt' section"),
        ("## Prompt\n> One.\nTwo.\n", "must start with '>'"),
        ("## Prompt\n>\n\n## Notes\n- None.\n", "is empty"),
    ],
)
def test_read_prompt_refuses_an_unclear_prompt(sidecar: Path, text: str, error: str) -> None:
    sidecar.write_text(text, encoding="utf-8")
    with pytest.raises(SidecarError, match=error):
        generate_book_image.read_prompt(sidecar)


def test_every_example_prompt_can_be_read() -> None:
    examples = Path(__file__).parent.parent / "examples"
    sidecars = list(examples.rglob("*.prompt.md"))
    assert sidecars
    for path in sidecars:
        assert generate_book_image.read_prompt(path)


def test_choose_output_numbers_further_takes(sidecar: Path) -> None:
    names = []
    for _ in range(3):
        output = generate_book_image.choose_output(sidecar)
        output.touch()
        names.append(output.name)
    assert names == [
        "nell-portrait-v01.png",
        "nell-portrait-v01-take2.png",
        "nell-portrait-v01-take3.png",
    ]


def test_choose_output_needs_a_sidecar_and_the_library_root(
    sidecar: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(SidecarError, match="isn't a .prompt.md file"):
        generate_book_image.choose_output(sidecar.with_name("description.md"))
    monkeypatch.chdir(sidecar.parent / "_incoming")
    with pytest.raises(SidecarError, match="library root"):
        generate_book_image.choose_output(sidecar)


def test_the_shared_script_is_in_the_next_skill_folder() -> None:
    assert generate_book_image.GENERATOR.is_file()


def test_generate_passes_on_the_exact_prompt_and_the_references_in_order(
    sidecar: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sidecar.write_text("## Prompt\n> One – “two”.\n>\n> Three.\n", encoding="utf-8")

    def fake_run(command: list[str], **options: object) -> subprocess.CompletedProcess[bytes]:
        script = command.index(str(generate_book_image.GENERATOR))
        assert command[:script] == ["uv", "run", "--script"]
        prompt_file, *arguments = command[script + 1 :]
        assert Path(prompt_file).read_bytes() == "One – “two”.\n\nThree.".encode()
        assert arguments == [
            "--output",
            str(Path("_incoming", "images", "nell-portrait-v01.png")),
            "--reference",
            "b.png",
            "--reference",
            "a.png",
        ]
        return subprocess.CompletedProcess(command, 1)

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert generate_book_image.generate(sidecar, [Path("b.png"), Path("a.png")]) == 1


def test_generate_says_when_the_shared_script_is_missing(
    sidecar: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(generate_book_image, "GENERATOR", sidecar.with_name("missing.py"))
    with pytest.raises(SidecarError, match="generate-image skill's script is missing"):
        generate_book_image.generate(sidecar, [])

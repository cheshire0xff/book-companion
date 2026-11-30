"""The book-images skill's script. Codex itself is never run here."""

import shutil
import subprocess
from pathlib import Path
from uuid import UUID

import pytest

import generate_image
from generate_image import GenerationError, Run

THREAD_ID = UUID("00000000-0000-4000-8000-000000000001")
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
    assert generate_image.read_prompt(sidecar) == "A portrait."


def test_read_prompt_keeps_every_quoted_paragraph(sidecar: Path) -> None:
    sidecar.write_text("## Prompt\n\n> One – “two”.\n>\n> Three.\n\n> Four.\n", encoding="utf-8")
    assert generate_image.read_prompt(sidecar) == "One – “two”.\n\nThree.\n\nFour."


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
    with pytest.raises(GenerationError, match=error):
        generate_image.read_prompt(sidecar)


def test_every_example_prompt_can_be_read() -> None:
    examples = Path(__file__).parent.parent / "examples"
    sidecars = list(examples.rglob("*.prompt.md"))
    assert sidecars
    for path in sidecars:
        assert generate_image.read_prompt(path)


def test_build_request_has_the_exact_prompt() -> None:
    request = generate_image.build_request("A portrait.", [])
    assert request.endswith("<prompt>\nA portrait.\n</prompt>\n")
    assert generate_image.NO_REFERENCES in request


def test_build_request_lists_the_references_in_order() -> None:
    request = generate_image.build_request("A portrait.", [Path("b.png"), Path("a.png")])
    assert f"{generate_image.REFERENCES}\n  - b.png\n  - a.png\n" in request
    assert generate_image.NO_REFERENCES not in request


def test_choose_output_numbers_further_takes(sidecar: Path) -> None:
    names = []
    for _ in range(3):
        output = generate_image.choose_output(sidecar)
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
    with pytest.raises(GenerationError, match="isn't a .prompt.md file"):
        generate_image.choose_output(sidecar.with_name("description.md"))
    monkeypatch.chdir(sidecar.parent / "_incoming")
    with pytest.raises(GenerationError, match="library root"):
        generate_image.choose_output(sidecar)


def test_environment_leaves_out_api_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", "x")
    monkeypatch.setenv("CODEX_API_KEY", "x")
    monkeypatch.setenv("KEPT", "yes")
    environment = generate_image.environment()
    assert environment["KEPT"] == "yes"
    assert not generate_image.API_KEY_VARIABLES & environment.keys()


def test_find_codex_says_when_it_is_not_installed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: None)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    with pytest.raises(GenerationError, match="Codex isn't installed"):
        generate_image.find_codex()


def test_check_login_says_when_it_is_not_signed_in(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(command: list[str], **options: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(command, 1, "", "Not logged in")

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(GenerationError, match="isn't signed in with ChatGPT"):
        generate_image.check_login(Path("codex"))


def test_codex_command_is_read_only_and_reads_the_request_from_stdin() -> None:
    command = generate_image.codex_command(
        Path("codex"), Path("work"), Path("last.txt"), [Path("a.png"), Path("b.png")]
    )
    assert command[command.index("--sandbox") + 1] == "read-only"
    assert command[-3:] == ["--image=a.png", "--image=b.png", "-"]


def test_run_codex_sends_the_exact_prompt_and_hides_file_names(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    reference = tmp_path / "library-name.png"
    reference.write_bytes(b"image")

    def fake_run(
        command: list[str], *, input: bytes, **options: object
    ) -> subprocess.CompletedProcess[bytes]:
        copy = Path(command[-2].removeprefix("--image="))
        assert (copy.name, copy.read_bytes()) == ("reference-1.png", b"image")
        assert b"<prompt>\nOne.\n\nTwo.\n</prompt>" in input
        assert b"library-name" not in input
        Path(command[command.index("-o") + 1]).write_text("done\n", encoding="utf-8")
        events = f'{{"type":"thread.started","thread_id":"{THREAD_ID}"}}\n'
        return subprocess.CompletedProcess(command, 0, events.encode(), b"")

    monkeypatch.setattr(subprocess, "run", fake_run)
    run = generate_image.run_codex(Path("codex"), "One.\n\nTwo.", [reference])
    assert run == Run(THREAD_ID, "done")


def test_run_codex_reports_why_it_failed(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(command: list[str], **options: object) -> subprocess.CompletedProcess[bytes]:
        return subprocess.CompletedProcess(command, 1, b"usage limit reached", b"warning\n")

    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(GenerationError, match="usage limit reached"):
        generate_image.run_codex(Path("codex"), "One.", [])


def test_read_thread_id() -> None:
    events = f'{{"type":"thread.started","thread_id":"{THREAD_ID}"}}\n\n{{"type":"turn.started"}}\n'
    assert generate_image.read_thread_id(events) == THREAD_ID


def test_read_thread_id_missing() -> None:
    with pytest.raises(GenerationError, match="session ID"):
        generate_image.read_thread_id('{"type":"turn.started"}\n')


@pytest.mark.parametrize("images", [0, 2])
def test_find_image_needs_exactly_one_and_passes_on_codex_error(
    tmp_path: Path, images: int
) -> None:
    folder = tmp_path / "generated_images" / str(THREAD_ID)
    folder.mkdir(parents=True)
    for number in range(images):
        (folder / f"{number}.png").touch()
    with pytest.raises(GenerationError, match=f"found {images}. Codex said: usage limit reached"):
        generate_image.find_image(tmp_path, Run(THREAD_ID, "usage limit reached"))


def test_save_copy_is_exact_and_never_overwrites(tmp_path: Path) -> None:
    source, output = tmp_path / "source.png", tmp_path / "image.png"
    source.write_bytes(b"\x89PNG\r\n\x1a\n")

    generate_image.save_copy(source, output)
    assert output.read_bytes() == source.read_bytes()

    with pytest.raises(FileExistsError):
        generate_image.save_copy(source, output)


def test_generate_saves_the_image_for_import(
    sidecar: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    home = sidecar.parent / "codex-home"
    reference = sidecar.with_name("earlier.png")
    reference.touch()

    def fake_run(codex: Path, prompt: str, references: list[Path]) -> Run:
        assert (prompt, references) == ("A portrait.", [reference])
        folder = home / "generated_images" / str(THREAD_ID)
        folder.mkdir(parents=True)
        (folder / "exec-1.png").write_bytes(b"image")
        return Run(THREAD_ID, "done")

    monkeypatch.setenv("CODEX_HOME", str(home))
    monkeypatch.setattr(generate_image, "find_codex", lambda: Path("codex"))
    monkeypatch.setattr(generate_image, "check_login", lambda codex: None)
    monkeypatch.setattr(generate_image, "run_codex", fake_run)

    output, original = generate_image.generate(sidecar, [reference])
    assert output == Path("_incoming", "images", "nell-portrait-v01.png")
    assert output.read_bytes() == original.read_bytes() == b"image"


def test_generate_checks_the_references_before_looking_for_codex(
    sidecar: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail() -> Path:
        pytest.fail("looked for Codex before checking the references")

    monkeypatch.setattr(generate_image, "find_codex", fail)
    with pytest.raises(GenerationError, match="isn't a file"):
        generate_image.generate(sidecar, [sidecar.with_name("missing.png")])


def test_generate_stops_without_a_chatgpt_login(
    sidecar: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def refuse(codex: Path) -> None:
        raise GenerationError("Codex isn't signed in with ChatGPT")

    def fail(codex: Path, prompt: str, references: list[Path]) -> Run:
        pytest.fail("ran Codex without a ChatGPT login")

    monkeypatch.setattr(generate_image, "find_codex", lambda: Path("codex"))
    monkeypatch.setattr(generate_image, "check_login", refuse)
    monkeypatch.setattr(generate_image, "run_codex", fail)
    with pytest.raises(GenerationError, match="ChatGPT"):
        generate_image.generate(sidecar, [])

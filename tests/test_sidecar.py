"""Prompt sidecars: their form, and book-library sidecar new, check and import."""

from __future__ import annotations

import filecmp
import json
from datetime import date
from pathlib import Path

import pytest

from book_companion.core import sidecar
from book_companion.core.errors import BookError
from book_companion.core.progress import Progress, Status
from book_companion.core.sidecar import LIBRARY
from book_companion.library.check import check_library
from book_companion.library.cli import main
from book_companion.library.findings import Code
from book_companion.library.sidecars import NewSidecar, create
from helpers import Capture, make_library, write
from helpers import sidecar as sidecar_text
from image_catalog import sidecars
from image_catalog.sidecars import Imported

MIRA = "books/jane-doe/night-saga/characters/mira-vale"
PORTRAIT = f"{MIRA}/pics/mira-portrait-v01.png"
PORTRAIT_SIDECAR = f"{MIRA}/pics/mira-portrait-v01.prompt.md"
ARMORED = f"{MIRA}/pics/mira-armored-v01.prompt.md"


def import_image(path: Path, image: Path | None = None) -> Imported:
    """What book-library sidecar import does with a sidecar of the library."""
    return sidecars.import_image(path, LIBRARY, image)


@pytest.fixture
def library(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """The synthetic library, which is the current folder."""
    root = make_library(tmp_path / "library")
    monkeypatch.chdir(root)
    return root


def problems(text: str) -> list[str]:
    return [problem.text for problem in sidecar.parse(text).problems]


def run(capsys: Capture, *argv: str) -> tuple[int, str, str]:
    code = main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


# -- the form ---------------------------------------------------------------------

def test_a_complete_sidecar_has_no_problems() -> None:
    read = sidecar.parse(sidecar_text())
    assert read.problems == []
    assert read.prompt == "A woman with grey eyes."
    assert read.references == []
    assert read.fields["Entity"] == "Mira Vale"


def test_every_example_sidecar_has_no_problems() -> None:
    examples = Path(__file__).parent.parent / "examples" / "library"
    sidecars = list(examples.rglob("*.prompt.md"))
    assert sidecars
    for path in sidecars:
        assert sidecar.check(sidecar.read(path), examples) == [], path


def test_crlf_and_a_byte_order_mark_are_read() -> None:
    read = sidecar.parse("\ufeff" + sidecar_text().replace("\n", "\r\n"))
    assert read.problems == [] and read.prompt == "A woman with grey eyes."


def test_missing_and_empty_fields_and_sections() -> None:
    text = (sidecar_text().replace("- Prompt model: unknown\n", "")
            .replace("- Cost: not supplied", "- Cost:")
            .replace("## Inferences\n- None.\n", "## Inferences\n\n"))
    assert problems(text) == [
        "has no 'Prompt model' field.",
        "leaves 'Cost' empty; write unknown if it isn't known.",
        "leaves '## Inferences' empty; write '- None.' if there is nothing for it.",
    ]
    assert problems("# Image prompt\n")[-1] == "has no '## Notes' section."


def test_repeated_fields_and_sections() -> None:
    text = sidecar_text().replace("- Cost: not supplied\n", "- Cost: none\n- Cost: some\n")
    text += "\n## Prompt\n> Another.\n"
    assert problems(text) == ["has two '## Prompt' sections (line 31).",
                              "sets 'Cost' twice (line 11)."]
    assert sidecar.parse(text).prompt == "A woman with grey eyes."  # the first one


def test_other_fields_and_sections_are_allowed() -> None:
    text = sidecar_text().replace("- Cost: not supplied\n", "- Cost: none\n- Setting: a\n")
    assert problems(text + "\n## Rejection\n- Rejected: 2026-11-09\n") == []


@pytest.mark.parametrize(("value", "keywords"), [
    ("none", set()),
    ("skimpy", {"skimpy"}),
    ("skimpy, modern", {"modern", "skimpy"}),
    ("modern,skimpy", {"modern", "skimpy"}),
])
def test_keywords(value: str, keywords: set[str]) -> None:
    read = sidecar.parse(sidecar_text(keywords=value))
    assert read.problems == []
    assert read.keywords is not None
    assert set(read.keywords) == keywords


@pytest.mark.parametrize("value", [
    "Skimpy", "`skimpy`", "none, skimpy", "skimpy, skimpy", "modern skimpy", "unknown",
])
def test_unreadable_keywords(value: str) -> None:
    read = sidecar.parse(sidecar_text(keywords=value))
    assert read.keywords is None
    assert problems(sidecar_text(keywords=value)) == [
        f"has '- Keywords: {value}', which the tools can't read; write none, or the "
        "keywords the image was made with, separated by commas (modern, skimpy)."]


def test_missing_or_empty_keywords() -> None:
    assert problems(sidecar_text().replace("- Keywords: none\n", "")) == [
        "has no 'Keywords' field."]
    assert problems(sidecar_text(keywords="")) == [
        "leaves 'Keywords' empty; write none if the image has none."]
    assert sidecar.parse(sidecar_text(keywords="")).keywords is None


def test_keywords_line() -> None:
    assert sidecar.keywords_line([]) == "none"
    assert sidecar.keywords_line([sidecar.Keyword.SKIMPY, sidecar.Keyword.MODERN]) == \
        "modern, skimpy"


def test_the_prompt_keeps_every_quoted_paragraph() -> None:
    text = sidecar_text(prompt="> One – “two”.\n>\n> Three.\n\n> Four.")
    assert sidecar.parse(text).prompt == "One – “two”.\n\nThree.\n\nFour."


@pytest.mark.parametrize(("prompt", "problem"), [
    ("> One.\nTwo.", "has a line in '## Prompt' that doesn't start with '>'"),
    (">", "leaves '## Prompt' empty"),
])
def test_an_unclear_prompt_is_a_problem(prompt: str, problem: str) -> None:
    read = sidecar.parse(sidecar_text(prompt=prompt))
    assert read.prompt is None
    assert any(text.startswith(problem) for text in problems(sidecar_text(prompt=prompt)))


# -- reference pictures -----------------------------------------------------------

def test_references_in_order_with_their_purpose() -> None:
    text = sidecar_text(references="1. `books/a/face.png`: her face\n"
                                   "   and her hair, on a second line\n"
                                   "2. `books/b/dress.jpg` — the dress")
    read = sidecar.parse(text)
    assert read.problems == []
    assert read.references == [
        sidecar.Reference(1, "books/a/face.png", "her face"),
        sidecar.Reference(2, "books/b/dress.jpg", "the dress"),
    ]


@pytest.mark.parametrize("none", ["- None.", "None", "- None: the user asked for a fresh face.",
                                  "- Unknown: made before the template had this section."])
def test_no_references(none: str) -> None:
    read = sidecar.parse(sidecar_text(references=none))
    assert read.problems == [] and read.references == []


@pytest.mark.parametrize(("references", "problem"), [
    ("- `books/a.png`: a bullet, not a number", "can't read (line 25)"),
    ("Attach books/a.png.", "can't read (line 25)"),
    ("- None.\n1. `books/a.png`: but one", "says '## Reference pictures' has none"),
    ("2. `books/a.png`: face", "out of order"),
    ("1. `books/a.png`: face\n1. `books/b.png`: dress", "out of order"),
    ("1. `books/a.png`", "doesn't say what reference picture 1 is for"),
    ("1. ``: face", "reference picture 1: the path is empty."),
    ("1. `books\\a.png`: face", "use forward slashes"),
    ("1. `/books/a.png`: face", "from the library root"),
    ("1. `C:/library/books/a.png`: face", "from the library root"),
    ("1. `books/../../a.png`: face", "from the library root"),
    ("1. `books/a/description.md`: face", "isn't an image"),
])
def test_unreadable_references(references: str, problem: str) -> None:
    found = problems(sidecar_text(references=references))
    assert len(found) == 1 and problem in found[0], found


def test_check_looks_for_the_pictures_from_the_library_root(library: Path) -> None:
    read = sidecar.read(library / ARMORED)
    assert sidecar.check(read, library) == []
    (library / PORTRAIT).unlink()
    [problem] = sidecar.check(read, library)
    assert problem.missing_picture
    assert problem.text == f"reference picture 1 isn't in the library: {PORTRAIT}"


def test_library_root(library: Path) -> None:
    assert sidecar.library_root(library / ARMORED) == library
    assert sidecar.library_root(Path(ARMORED)) == library  # relative to the current folder
    assert sidecar.library_root(library / "_incoming" / "images" / "x.png") is None


def test_a_sidecar_that_isnt_utf8_is_an_error(tmp_path: Path) -> None:
    path = tmp_path / "x.prompt.md"
    path.write_bytes(b"\xff\xfe not utf-8")
    with pytest.raises(BookError, match="isn't UTF-8 text"):
        sidecar.read(path)


# -- new sidecars -----------------------------------------------------------------

def test_progress_line() -> None:
    assert sidecar.progress_line(Progress(status=Status.FINISHED, volume=1, chapter=72,
                                          updated=date(2026, 11, 9))) == \
        "volume 1, chapter 72 (status: finished, updated 2026-11-09)"
    assert sidecar.progress_line(Progress(status=Status.READING, part=2, chapter=5)) == \
        "part 2, chapter 5 (status: reading)"
    assert sidecar.progress_line(Progress(status=Status.READING, section=4)) == \
        "section 4 (status: reading)"
    assert sidecar.progress_line(Progress(status=Status.NOT_STARTED)) == \
        "nothing read yet (status: not started)"
    assert sidecar.progress_line(Progress(status=Status.FINISHED)) == \
        "the whole book (status: finished)"
    assert sidecar.progress_line(Progress(status=Status.READING)) == \
        "no chapter recorded (status: reading)"


def test_new_fills_in_what_the_library_knows(library: Path) -> None:
    path = create(Path(MIRA), "mira-riverside",
                  NewSidecar("Mira by the river", "current reading progress", "Claude Opus 5.5"),
                  today=date(2026, 12, 2))
    assert path == library / MIRA / "pics" / "mira-riverside-v01.prompt.md"
    text = path.read_bytes().decode()
    assert "\r" not in text
    assert text.startswith(
        "# Image prompt: Mira by the river\n\n"
        "- Entity: Mira Vale\n"
        "- Depicts: current reading progress\n"
        "- Keywords: none\n"
        "- Reading progress at preparation: volume 2, part 1, chapter 2 "
        "(status: reading, updated 2026-11-08)\n"
        "- Prepared: 2026-12-02\n"
        "- Prompt model: Claude Opus 5.5\n"
        "- Image model: not supplied yet\n"
        "- Cost: not supplied\n\n"
        "## Source-backed details\n\n## Inferences\n\n## Creative choices\n\n## Prompt\n\n"
        "## Reference pictures\n\n## Notes\n")
    # What only an agent can write is left for it, and the check says so.
    assert problems(text) == [
        "leaves '## Source-backed details' empty; write '- None.' if there is nothing for it.",
        "leaves '## Inferences' empty; write '- None.' if there is nothing for it.",
        "leaves '## Creative choices' empty; write '- None.' if there is nothing for it.",
        "leaves '## Prompt' empty; quote the prompt with '>'.",
        "leaves '## Reference pictures' empty; write '- None.' if there is nothing for it.",
        "leaves '## Notes' empty; write '- None.' if there is nothing for it.",
    ]


def test_new_continues_the_versions_in_pics_and_incoming(library: Path) -> None:
    pics = library / MIRA / "pics"
    write(pics / "mira-portrait-v03.prompt.md", "")
    (library / "_incoming" / "images" / "mira-portrait-v05-take2.png").write_bytes(b"png")
    (library / "_incoming" / "images" / "mira-portrait-v09.txt").write_bytes(b"not an image")
    (pics / "mira-portrait-extra-v12.png").write_bytes(b"another name")
    path = create(pics.parent, "mira-portrait", NewSidecar("Mira"))
    assert path.name == "mira-portrait-v06.prompt.md"
    assert create(pics.parent, "mira-portrait", NewSidecar("Mira")).name == \
        "mira-portrait-v07.prompt.md"


def test_new_in_a_standalone_book_without_a_profile(library: Path) -> None:
    rook = library / "books/jane-doe/standalone/lone-star/entities/characters/rook"
    rook.mkdir()
    path = create(rook, "rook-portrait", NewSidecar("Rook", in_set="2/5"),
                  today=date(2026, 12, 2))
    text = path.read_text(encoding="utf-8")
    assert "- Entity: rook\n" in text
    assert "- Depicts:\n" in text
    assert "- Prompt model: unknown\n" in text
    assert "- Reading progress at preparation: the whole book (status: finished, " \
           "updated 2026-11-08)\n" in text
    assert text.endswith("## Notes\n- Image 2 of 5, made together on 2026-12-02\n")


@pytest.mark.parametrize(("entity", "name", "details", "error"), [
    (MIRA, "mira-portrait-v02", NewSidecar("Mira"), "without a version"),
    (MIRA, "Mira Portrait", NewSidecar("Mira"), "lowercase, hyphen-separated"),
    (MIRA, "mira-portrait", NewSidecar("  "), "the title is empty"),
    (MIRA, "mira-portrait", NewSidecar("Mira", in_set="6/5"), "--set must be N/M"),
    (MIRA, "mira-portrait", NewSidecar("Mira", in_set="two"), "--set must be N/M"),
    (f"{MIRA}/pics", "mira-portrait", NewSidecar("Mira"), "not its pics/"),
    (f"{MIRA}-missing", "mira-portrait", NewSidecar("Mira"), "isn't an entity folder"),
    ("_incoming", "mira-portrait", NewSidecar("Mira"), "isn't an entity folder"),
])
def test_new_refuses(library: Path, entity: str, name: str, details: NewSidecar,
                     error: str) -> None:
    with pytest.raises(BookError, match=error):
        create(Path(entity), name, details)
    assert not (library / MIRA / "pics" / "mira-portrait-v02.prompt.md").exists()


def test_new_needs_valid_reading_progress(library: Path) -> None:
    write(library / "books/jane-doe/night-saga/reading-progress.md", "no front matter\n")
    with pytest.raises(BookError, match="front-matter"):
        create(Path(MIRA), "mira-portrait", NewSidecar("Mira"))
    (library / "books/jane-doe/night-saga/reading-progress.md").unlink()
    with pytest.raises(BookError, match="reading-progress.md"):
        create(Path(MIRA), "mira-portrait", NewSidecar("Mira"))


# -- the commands -----------------------------------------------------------------

def test_cli_new_prints_the_path_from_the_library(library: Path, capsys: Capture) -> None:
    code, out, _ = run(capsys, "sidecar", "new", MIRA, "mira-portrait", "--title", "Mira",
                       "--depicts", "volume 2, chapter 1", "--set", "1/3")
    assert code == 0
    assert out == f"{MIRA}/pics/mira-portrait-v02.prompt.md\n"
    code, _, err = run(capsys, "sidecar", "new", MIRA, "Mira", "--title", "Mira")
    assert code == 2 and err.startswith("error: 'Mira' must be")


def test_cli_new_for_codex(library: Path, capsys: Capture) -> None:
    code, out, _ = run(capsys, "sidecar", "new", MIRA, "mira-portrait", "--title", "Mira",
                       "--codex")
    assert code == 0
    fields = sidecar.read(Path(out.strip())).fields
    assert {name: fields[name] for name in sidecar.CODEX_FIELDS} == sidecar.CODEX_FIELDS


def test_cli_check(library: Path, capsys: Capture) -> None:
    broken = write(library / MIRA / "pics" / "mira-broken-v01.prompt.md",
                   sidecar_text().replace("- Prepared: 2026-11-08\n", ""))
    code, out, _ = run(capsys, "sidecar", "check", ARMORED, str(broken), "missing.prompt.md")
    assert code == 1
    assert out == (f"{ARMORED}: can be used\n"
                   f"{MIRA}/pics/mira-broken-v01.prompt.md:\n"
                   "  - has no 'Prepared' field.\n"
                   "missing.prompt.md:\n"
                   "  - isn't a file.\n")
    assert run(capsys, "sidecar", "check", ARMORED)[0] == 0


def test_cli_check_json_gives_the_prompt_and_full_picture_paths(library: Path,
                                                                capsys: Capture) -> None:
    code, out, _ = run(capsys, "sidecar", "check", "--json", ARMORED)
    assert code == 0
    assert json.loads(out) == [{
        "sidecar": str(library / ARMORED),
        "problems": [],
        "keywords": [],
        "prompt": "A woman with grey eyes.",
        "references": [{"number": 1, "path": PORTRAIT, "file": str(library / PORTRAIT),
                        "purpose": "her face"}],
        "imported": None,
    }]
    code, out, _ = run(capsys, "sidecar", "check", "--json", PORTRAIT_SIDECAR)
    assert json.loads(out)[0]["imported"] == str(library / PORTRAIT)
    write(library / "notes.prompt.md", "## Prompt\n> Hi.\n")  # outside books/
    code, out, _ = run(capsys, "sidecar", "check", "--json", "notes.prompt.md")
    [report] = json.loads(out)
    assert code == 1 and report["prompt"] == "Hi." and report["problems"]
    assert report["keywords"] is None


def test_cli_new_with_keywords(library: Path, capsys: Capture) -> None:
    code, out, _ = run(capsys, "sidecar", "new", MIRA, "mira-portrait", "--title", "Mira",
                       "--keyword", "skimpy", "--keyword", "modern")
    assert code == 0
    assert "- Keywords: modern, skimpy\n" in Path(out.strip()).read_text(encoding="utf-8")
    code, out, _ = run(capsys, "sidecar", "check", "--json", out.strip())
    assert json.loads(out)[0]["keywords"] == ["modern", "skimpy"]
    with pytest.raises(SystemExit):
        main(["sidecar", "new", MIRA, "mira-portrait", "--title", "Mira", "--keyword", "nsfw"])


def test_cli_check_codex_needs_codex_and_no_imported_image(library: Path,
                                                          capsys: Capture) -> None:
    code, out, _ = run(capsys, "sidecar", "check", "--tool", "codex", ARMORED,
                       PORTRAIT_SIDECAR)
    assert code == 1
    assert out.startswith(f"{ARMORED}: can be used\n{PORTRAIT_SIDECAR}:\n"
                          "  - doesn't say that Codex makes the image; if it does, write "
                          "'- Image model: not reported (Codex's built-in image tool)' and "
                          "'- Cost: Codex limits")
    assert out.endswith("  - already has an imported image, mira-portrait-v01.png; to make "
                        "another image from the same prompt, make a new version of the "
                        "sidecar.\n")
    assert run(capsys, "sidecar", "check", PORTRAIT_SIDECAR)[0] == 0  # only with --tool
    # The name older skills use.
    assert run(capsys, "sidecar", "check", "--codex", ARMORED, PORTRAIT_SIDECAR)[1] == out


def test_cli_check_manual_needs_a_sidecar_that_doesnt_say_codex(library: Path,
                                                               capsys: Capture) -> None:
    code, out, _ = run(capsys, "sidecar", "check", "--tool", "manual", ARMORED)
    assert code == 1
    assert out == (f"{ARMORED}:\n  - says that Codex makes the image; if the user makes it "
                   "instead, write '- Image model: not supplied yet' and '- Cost: not "
                   "supplied', as sidecar new does.\n")
    text = (library / ARMORED).read_text(encoding="utf-8")
    for name, value in sidecar.CODEX_FIELDS.items():
        text = text.replace(f"- {name}: {value}", f"- {name}: {sidecar.NEW_FIELDS[name]}")
    write(library / ARMORED, text)
    assert run(capsys, "sidecar", "check", "--tool", "manual", ARMORED) == (
        0, f"{ARMORED}: can be used\n", "")


def test_cli_check_refuses_other_files(library: Path, capsys: Capture) -> None:
    write(library / MIRA / "description.md", "# Mira Vale\n")
    code, out, _ = run(capsys, "sidecar", "check", f"{MIRA}/description.md")
    assert code == 1 and "isn't a .prompt.md file." in out


# -- importing an image -----------------------------------------------------------

def staged(library: Path, name: str, content: bytes = b"\x89PNG new") -> Path:
    path = library / "_incoming" / "images" / name
    path.write_bytes(content)
    return path


def test_import_the_image_waiting_under_the_sidecars_name(library: Path) -> None:
    image = staged(library, "mira-armored-v01.png")
    before = (library / ARMORED).read_bytes()
    copy = library / MIRA / "pics" / "mira-armored-v01.png"
    assert import_image(Path(ARMORED)) == Imported(copy, [])
    assert copy.read_bytes() == b"\x89PNG new" and not image.exists()
    assert (library / ARMORED).read_bytes() == before  # the sidecar isn't changed


def test_import_one_of_several_takes(library: Path) -> None:
    first = staged(library, "mira-armored-v01.png", b"first")
    take2 = staged(library, "mira-armored-v01-take2.png", b"second")
    with pytest.raises(BookError, match="several images from mira-armored-v01.prompt.md are "
                                        "waiting: mira-armored-v01.png, "
                                        "mira-armored-v01-take2.png. Give the one"):
        import_image(Path(ARMORED))
    result = import_image(Path(ARMORED), take2)
    assert result == Imported(library / MIRA / "pics" / "mira-armored-v01.png", [first])
    assert result.image.read_bytes() == b"second" and first.exists() and not take2.exists()


def test_import_an_image_with_its_own_name(library: Path) -> None:
    image = staged(library, "Grey Eyes at Dusk.png", b"\x89PNG the user's")
    with pytest.raises(BookError, match="no image named after mira-armored-v01.prompt.md is "
                                        "waiting in _incoming/images/. If it has its own name"):
        import_image(Path(ARMORED))
    result = import_image(Path(ARMORED), Path("_incoming/images/Grey Eyes at Dusk.png"))
    assert result.image.read_bytes() == b"\x89PNG the user's" and not image.exists()


@pytest.mark.parametrize(("image", "error"), [
    ("_incoming/images/mira-armored-v02.png", "named after another sidecar, not mira-armored"),
    ("_incoming/images/mira-portrait-v01-take2.png", "named after another sidecar"),
    ("_incoming/images/mira-armored-v01.txt", "isn't an image"),
    ("_incoming/images/missing.png", "isn't a file"),
    (PORTRAIT, "only images waiting there are imported or rejected"),
])
def test_import_refuses(library: Path, image: str, error: str) -> None:
    for name in ("mira-armored-v02.png", "mira-portrait-v01-take2.png", "mira-armored-v01.txt"):
        staged(library, name)
    with pytest.raises(BookError, match=error):
        import_image(Path(ARMORED), Path(image))
    assert not (library / MIRA / "pics" / "mira-armored-v01.png").exists()


def test_import_needs_a_sidecar_that_passes_the_check(library: Path) -> None:
    staged(library, "mira-armored-v01.png")
    write(library / ARMORED, sidecar_text().replace("- Prepared: 2026-11-08\n", ""))
    with pytest.raises(BookError, match="can't be used yet. Correct it first: has no 'Prepared'"):
        import_image(Path(ARMORED))


def test_import_never_overwrites(library: Path) -> None:
    image = staged(library, "mira-portrait-v01-take2.png")
    with pytest.raises(BookError, match="already has an imported image, mira-portrait-v01.png"):
        import_image(Path(PORTRAIT_SIDECAR))
    assert (library / PORTRAIT).read_bytes() == b"\x89PNG fake" and image.exists()


def test_import_keeps_the_waiting_image_if_the_copy_isnt_exact(
        library: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    image = staged(library, "mira-armored-v01.png")
    monkeypatch.setattr(filecmp, "cmp", lambda *arguments, **options: False)
    with pytest.raises(BookError, match="isn't an exact copy"):
        import_image(Path(ARMORED))
    assert image.exists() and not (library / MIRA / "pics" / "mira-armored-v01.png").exists()


def test_an_imported_image_leaves_the_library_check_clean(library: Path) -> None:
    staged(library, "mira-armored-v01.png")
    import_image(Path(ARMORED))
    findings = check_library(library).findings
    assert not [f for f in findings if f.code in (Code.PENDING_PROMPT, Code.BAD_SIDECAR)]


def test_cli_import(library: Path, capsys: Capture) -> None:
    staged(library, "mira-armored-v01.png")
    staged(library, "mira-armored-v01-take2.png")
    code, out, _ = run(capsys, "sidecar", "import", ARMORED,
                       "_incoming/images/mira-armored-v01-take2.png")
    assert code == 0 and out == (f"Imported: {MIRA}/pics/mira-armored-v01.png\n"
                                 "Other takes still waiting: _incoming/images/"
                                 "mira-armored-v01.png\n")
    code, _, err = run(capsys, "sidecar", "import", ARMORED)
    assert code == 2 and err.startswith("error: ") and "already has an imported image" in err

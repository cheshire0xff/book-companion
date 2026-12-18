"""The gallery command: sidecar new, the gallery's sidecar template, the shared sidecar
commands in a gallery, and gallery check."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import pytest

from gallery.catalog import GALLERY, Heading, Keyword
from gallery.check import RULES, Code, check_gallery
from gallery.cli import main
from gallery.sidecars import NewSidecar, create
from helpers import Capture, gallery_sidecar, sidecar, write
from image_catalog import rejects
from image_catalog.check import Severity, relative
from image_catalog.errors import CatalogError
from image_catalog.rejects import Rejection, reject
from image_catalog.sidecars import check, import_image

TODAY = date(2026, 12, 18)
WYRM = "gallery/dragons/ember-wyrm"
PNG = b"\x89PNG\r\n\x1a\nfake png"


@pytest.fixture
def root(tmp_path: Path) -> Path:
    """A gallery: a theme with a subject that has an image and a prompt waiting, and a
    world with a description."""
    root = tmp_path / "gallery-root"
    pics = root / WYRM / "pics"
    write(pics / "ember-wyrm-v01.prompt.md", gallery_sidecar())
    (pics / "ember-wyrm-v01.png").write_bytes(PNG)
    write(pics / "ember-wyrm-v02.prompt.md", gallery_sidecar("Ember wyrm, awake", codex=True))
    write(root / "gallery" / "ashen-reach" / "description.md", "# The Ashen Reach\n")
    write(root / "_incoming" / "images" / ".gitkeep", "")
    return root


def run(capsys: Capture, *argv: str) -> tuple[int, str, str]:
    code = main(list(argv))
    captured = capsys.readouterr()
    return code, captured.out, captured.err


# -- sidecar new --------------------------------------------------------------------

def test_new_sidecar_creates_the_subject_and_fills_in_what_it_knows(root: Path) -> None:
    path = create(root / "gallery" / "ships" / "night-heron", "night-heron",
                  NewSidecar("The Night Heron at dock"), TODAY)
    assert path == root / "gallery/ships/night-heron/pics/night-heron-v01.prompt.md"
    assert path.read_text(encoding="utf-8") == (
        "# Image prompt: The Night Heron at dock\n\n"
        "- Keywords: none\n- Prepared: 2026-12-18\n- Prompt model: unknown\n"
        "- Image model: not supplied yet\n- Cost: not supplied\n\n"
        "## Idea\n\n## Creative choices\n\n## Prompt\n\n## Reference pictures\n\n## Notes\n")
    again = create(root / "gallery/ships/night-heron", "night-heron", NewSidecar("Again"), TODAY)
    assert again.name == "night-heron-v02.prompt.md"


def test_new_sidecar_for_codex_with_a_keyword_and_a_set(root: Path) -> None:
    details = NewSidecar("Ember wyrm, flying", "gpt-5", "2/3", codex=True,
                         keywords=(Keyword.SKIMPY,))
    text = create(root / WYRM, "ember-wyrm", details, TODAY).read_text(encoding="utf-8")
    assert "- Keywords: skimpy\n" in text and "- Prompt model: gpt-5\n" in text
    assert "- Image model: not reported (Codex's built-in image tool)\n" in text
    assert text.endswith("## Notes\n- Image 2 of 3, made together on 2026-12-18\n")


@pytest.mark.parametrize(("subject", "message"), [
    ("gallery/dragons", "isn't a subject's folder"),
    ("gallery", "isn't a subject's folder"),
    ("gallery/dragons/ember-wyrm/extra", "isn't a subject's folder"),
    ("gallery/dragons/ember-wyrm/pics", "give the subject's folder, not its pics/"),
    ("gallery/Dragons/ember-wyrm", "'Dragons' must be a lowercase, hyphen-separated name, "
                                   "such as dragons"),
    ("gallery/dragons/ember wyrm", "such as ember-wyrm"),
    ("gallery/dragons/pics", "pics is the name of a subject's image folder"),
    ("gallery/_drafts/ember-wyrm", "must be a lowercase"),
    ("elsewhere/dragons/ember-wyrm", "isn't in a gallery"),
])
def test_new_sidecar_refuses_anything_but_a_subjects_folder(root: Path, subject: str,
                                                            message: str) -> None:
    before = sorted(root.rglob("*"))
    with pytest.raises(CatalogError, match=message):
        create(root / subject, "ember-wyrm", NewSidecar("A title"), TODAY)
    assert sorted(root.rglob("*")) == before  # nothing created


@pytest.mark.parametrize(("name", "title"), [
    ("ember-wyrm-v03", "A title"), ("Ember Wyrm", "A title"), ("ember-wyrm", "  ")])
def test_new_sidecar_refuses_a_bad_name_or_title(root: Path, name: str, title: str) -> None:
    with pytest.raises(CatalogError):
        create(root / "gallery/ships/night-heron", name, NewSidecar(title), TODAY)
    assert not (root / "gallery/ships").exists()


def test_the_command_prints_the_new_sidecar(root: Path, capsys: Capture,
                                            monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(root)
    code, out, _ = run(capsys, "sidecar", "new", "gallery/ships/night-heron", "night-heron",
                       "--title", "The Night Heron", "--keyword", "skimpy", "--codex")
    assert code == 0
    assert out == "gallery/ships/night-heron/pics/night-heron-v01.prompt.md\n"
    code, _, err = run(capsys, "sidecar", "new", "gallery/ships", "night-heron", "--title", "x")
    assert code == 2 and err.startswith("error: ")


def test_the_book_keywords_are_not_the_gallerys(capsys: Capture) -> None:
    with pytest.raises(SystemExit):
        main(["sidecar", "new", WYRM, "ember-wyrm", "--title", "x", "--keyword", "modern"])
    assert "invalid Keyword value: 'modern'" in capsys.readouterr().err


# -- the gallery's sidecars ---------------------------------------------------------

def test_a_new_sidecar_lists_the_sections_to_write(root: Path) -> None:
    path = create(root / WYRM, "ember-wyrm", NewSidecar("A title"), TODAY)
    problems = [problem.text for problem in check(path, GALLERY).problems]
    for heading in (Heading.IDEA, Heading.CREATIVE, Heading.PROMPT, Heading.REFERENCES,
                    Heading.NOTES):
        assert any(f"'## {heading}' empty" in text for text in problems)


def test_a_filled_sidecar_can_be_used(root: Path) -> None:
    assert check(root / WYRM / "pics" / "ember-wyrm-v01.prompt.md", GALLERY).problems == []


def test_a_book_sidecar_is_not_a_gallery_sidecar(root: Path) -> None:
    path = write(root / WYRM / "pics" / "ember-wyrm-v03.prompt.md", sidecar())
    problems = [problem.text for problem in check(path, GALLERY).problems]
    assert "has no '## Idea' section." in problems
    assert not any("Entity" in text or "Source-backed" in text for text in problems)


def test_modern_is_not_a_gallery_keyword(root: Path) -> None:
    path = write(root / WYRM / "pics" / "ember-wyrm-v03.prompt.md",
                 gallery_sidecar(keywords="modern"))
    assert any("(skimpy)" in problem.text for problem in check(path, GALLERY).problems)


def test_reference_pictures_are_looked_for_in_the_gallery(root: Path) -> None:
    listed = f"1. `{WYRM}/pics/ember-wyrm-v01.png`: its scales"
    path = write(root / WYRM / "pics" / "ember-wyrm-v03.prompt.md",
                 gallery_sidecar(references=listed))
    assert check(path, GALLERY).problems == []
    (root / WYRM / "pics" / "ember-wyrm-v01.png").unlink()
    problems = check(path, GALLERY).problems
    assert [problem.missing_picture for problem in problems] == [True]
    assert "isn't in the gallery" in problems[0].text


def test_an_image_is_imported_into_its_subjects_pics(root: Path) -> None:
    waiting = write(root / "_incoming" / "images" / "ember-wyrm-v02.png", "image")
    imported = import_image(root / WYRM / "pics" / "ember-wyrm-v02.prompt.md", GALLERY)
    assert imported.image == root / WYRM / "pics" / "ember-wyrm-v02.png"
    assert imported.image.read_text() == "image" and not waiting.exists()


def test_the_gallery_reads_its_own_settings_file(root: Path) -> None:
    write(root / "_incoming" / "images" / "ember-wyrm-v02.png", "image")
    write(root / "gallery.toml", "[images]\nformat = 'gif'\n")
    with pytest.raises(CatalogError, match="gallery.toml has a setting"):
        import_image(root / WYRM / "pics" / "ember-wyrm-v02.prompt.md", GALLERY)


def test_a_rejected_image_keeps_the_subjects_path(root: Path,
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rejects, "skill_version", lambda: "abc1234")
    write(root / "_incoming" / "images" / "ember-wyrm-v02.png", "image")
    rejected = reject(root / WYRM / "pics" / "ember-wyrm-v02.prompt.md", None,
                      Rejection("Too dark"), GALLERY)
    assert rejected.folder.parent == root / "_rejected" / "dragons" / "ember-wyrm"
    assert rejected.folder.name.startswith("ember-wyrm-v02-")
    saved = (rejected.folder / "prompt.md").read_text(encoding="utf-8")
    assert "## Idea" in saved and "- Reason given by the user: Too dark" in saved


# -- gallery check ------------------------------------------------------------------

def problems(root: Path) -> set[tuple[Code, str]]:
    return {(finding.code, relative(root, finding.path))
            for finding in check_gallery(root).findings}


PENDING = (Code.PENDING_PROMPT, f"{WYRM}/pics/ember-wyrm-v02.prompt.md")


def test_every_code_has_a_rule() -> None:
    assert set(RULES) == set(Code)


def test_a_clean_gallery_only_has_things_waiting(root: Path) -> None:
    report = check_gallery(root)
    assert problems(root) == {PENDING}
    assert {finding.severity for finding in report.findings} == {Severity.WAITING}
    assert [group.name for group in report.groups] == ["gallery/ashen-reach", "gallery/dragons"]


def test_the_check_reports_what_the_tools_cant_use(root: Path) -> None:
    pics = root / WYRM / "pics"
    (pics / "ember-wyrm-v09.png").write_bytes(PNG)
    write(pics / "notes.txt", "notes")
    write(pics / "ember-wyrm-v01.prompt.md", gallery_sidecar(prompt="Not quoted."))
    write(root / "gallery" / "Ships" / "night-heron" / "description.md", "# Night Heron\n")
    write(root / "gallery" / "fleet" / "Night Heron" / "description.md", "# Night Heron\n")
    (root / "gallery" / "dragons" / "pics").mkdir()
    (root / "gallery" / "pics").mkdir()
    (root / WYRM / "refs" / "pics").mkdir(parents=True)
    (root / WYRM / "old" / "drafts" / "pics").mkdir(parents=True)
    write(root / "gallery" / "dragons" / "_drafts" / "pics" / "notes.txt", "ignored")
    write(root / "_incoming" / "images" / "night-heron-v01.png", "image")
    write(root / "_incoming" / "images" / "readme.txt", "notes")
    write(root / "_incoming" / "loose.png", "image")
    (root / "gallery" / "dragons" / "night-heron" / "pics").mkdir(parents=True)
    write(root / "gallery" / "dragons" / "hidden-only" / "pics" / ".DS_Store", "")
    (root / "gallery" / "dragons" / "no-pics").mkdir()
    write(root / "gallery" / "dragons" / "drafts-only" / "old" / "pics" / "a.png", "image")
    assert problems(root) == {
        PENDING,
        (Code.IMAGE_WITHOUT_PROMPT, f"{WYRM}/pics/ember-wyrm-v09.png"),
        (Code.STRAY_FILE, f"{WYRM}/pics/notes.txt"),
        (Code.BAD_SIDECAR, f"{WYRM}/pics/ember-wyrm-v01.prompt.md"),
        (Code.SLUG, "gallery/Ships"),
        (Code.SLUG, "gallery/fleet/Night Heron"),
        (Code.MISPLACED_PICS, "gallery/dragons/pics"),
        (Code.MISPLACED_PICS, "gallery/pics"),
        (Code.MISPLACED_PICS, f"{WYRM}/refs/pics"),
        (Code.MISPLACED_PICS, f"{WYRM}/old/drafts/pics"),
        (Code.EMPTY_SUBJECT, "gallery/dragons/night-heron"),
        (Code.EMPTY_SUBJECT, "gallery/dragons/hidden-only"),
        (Code.EMPTY_SUBJECT, "gallery/dragons/no-pics"),
        (Code.MISPLACED_PICS, "gallery/dragons/drafts-only/old/pics"),  # not empty
        (Code.INCOMING, "_incoming/images/night-heron-v01.png"),
        (Code.STRAY_FILE, "_incoming/images/readme.txt"),
        (Code.STRAY_FILE, "_incoming/loose.png"),
    }
    found = {relative(root, finding.path): finding for finding in check_gallery(root).findings}
    assert "gallery skill's section 2; gallery sidecar check" in \
        found[f"{WYRM}/pics/ember-wyrm-v01.prompt.md"].fix
    assert found["gallery/Ships"].fix == "Rename it ships, if the user agrees."
    assert found["gallery/fleet/Night Heron"].fix == "Rename it night-heron, if the user agrees."
    assert found["_incoming/loose.png"].problem == "_incoming/ holds only images/."
    assert found["_incoming/loose.png"].fix == "Move images into _incoming/images/."
    assert found["gallery/dragons/night-heron"].fix == "Delete the folder, if the user agrees."


def test_the_command_prints_the_report(root: Path, capsys: Capture,
                                       monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(root)
    code, out, _ = run(capsys, "check")
    assert code == 0
    assert out.startswith(f"Gallery check of {os.path.abspath(root)} (nothing is changed)\n")
    assert "## gallery/ashen-reach\n  ok\n" in out
    assert out.endswith("Result: 0 errors, 0 warnings, 1 waiting\n")


def test_the_command_needs_a_gallery(tmp_path: Path, capsys: Capture) -> None:
    code, _, err = run(capsys, "check", str(tmp_path))
    assert code == 2 and "has no gallery/ folder" in err


def test_help_lists_every_rule_by_severity(capsys: Capture) -> None:
    with pytest.raises(SystemExit):
        main(["check", "--help"])
    help_text = " ".join(capsys.readouterr().out.split())
    for rule in RULES.values():
        assert rule.description in help_text
    order = ["warnings: against the gallery's conventions", RULES[Code.SLUG].description,
             "waiting: ", RULES[Code.INCOMING].description]
    positions = [help_text.index(text) for text in order]
    assert positions == sorted(positions)
    assert "errors:" not in help_text and "exit status is then 1" not in help_text


@pytest.mark.parametrize(("command", "expected"), [
    ("import", "If the gallery's gallery.toml says format"),
    ("import", "The sidecar must pass gallery sidecar check"),
    ("reject", "_rejected/<the subject's path in gallery/>/<name>-<code>/"),
    ("make", "The sidecar must be in a subject's pics/"),
    ("check", "`gallery/<path from the gallery root>.png`"),
])
def test_the_sidecar_commands_help_names_the_gallery(capsys: Capture, command: str,
                                                     expected: str) -> None:
    with pytest.raises(SystemExit):
        main(["sidecar", command, "--help"])
    assert expected in " ".join(capsys.readouterr().out.split())

"""The DOCX booklet: presentation text, clue wording and embedded diagrams."""

import re
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("docx")

from docx import Document

from csp.cli import main
from csp.docx_export import Entry, write_booklet
from csp.puzzlefile import load_presentation
from csp.story import clue_paragraphs, clue_texts, figure_clues, object_list
from tests.examples import all_examples, example, played_examples

pytestmark = pytest.mark.booklet

PRRRDOKUS = ["prrrdoku1", "prrrdoku2", "prrrdoku3"]


@pytest.mark.parametrize("number", (1, 2, 3))
def test_halloween_booklet_keeps_explicit_murderer_reveal_on_solution_page(number, tmp_path):
    source = example(f"halloween-museum-{number}.txt")
    text = source.read_text()
    presentation = load_presentation(text)
    output = tmp_path / "museum.docx"
    assert main([str(source), "--docx", str(output)]) == 0
    rendered = _text(output)
    reveal = " ".join(presentation.reveal)
    assert presentation.question.startswith("Who is the murderer")
    assert presentation.question in rendered
    assert "is the murderer:" in reveal
    assert rendered.count(reveal) == 1
    assert rendered.index(reveal) > rendered.index("\nSolution\n")


def write_docx(text, out, base, solution=None):
    write_booklet([Entry(text, base / "x.txt", solution)], out)


def _text(path: Path) -> str:
    from docx.table import Table

    document = Document(str(path))
    paragraphs = []
    for block in document.iter_inner_content():
        if isinstance(block, Table):
            paragraphs.extend(
                p for row in block.rows for cell in row.cells for p in cell.paragraphs
            )
        else:
            paragraphs.append(block)
    return "\n".join(p.text for p in paragraphs)


@pytest.mark.parametrize("language", ["en", "nl"])
def test_battleships_booklet_has_localized_fleet_rules(language, tmp_path):
    from csp.story import family_rules, phrase

    text = example("battleships_1_6x6_fleet.txt").read_text() + f"\nLanguage:\n{language}\n"
    source, output = tmp_path / "fleet.txt", tmp_path / "fleet.docx"
    source.write_text(text)
    assert main([str(source), "--docx", str(output)]) == 0
    rendered = _text(output)
    assert all(rule in rendered for rule in family_rules(text, "battleships"))
    assert phrase(text, "generic.doc_how") in rendered
    assert "ship" in rendered


@pytest.mark.parametrize("name", PRRRDOKUS)
def test_prrrdoku_booklet_has_text_and_diagram(name, tmp_path):
    source = example(f"{name}.txt")
    out = tmp_path / f"{name}.docx"
    assert main([str(source), "--docx", str(out)]) == 0
    text = _text(out)
    heading = "De figuren en hun aanwijzingen"
    assert "Prrrdoku" in text and heading in text and "Vladimir" in text
    assert any(n.startswith("word/media/") for n in zipfile.ZipFile(out).namelist())
    assert "Oplossing" in text
    media = [n for n in zipfile.ZipFile(out).namelist() if n.startswith("word/media/")]
    assert len(media) == 2 + len(object_list(source.read_text()))  # puzzle, solution, objects
    assert text.index(heading) < text.index("Oplossing")


def test_nosolution_booklet_skips_the_solution_page(tmp_path, monkeypatch):
    from csp import cli, docx_export

    source = example("murdoku_2_point_objects.txt")
    solved = tmp_path / "solved.docx"
    plain = tmp_path / "plain.docx"
    assert main([str(source), "--docx", str(solved)]) == 0

    def unexpected(*args, **kwargs):
        pytest.fail("a puzzle-only booklet must not solve or narrate the solution")

    monkeypatch.setattr(cli.Solver, "solve", unexpected)
    monkeypatch.setattr(docx_export, "explain", unexpected)
    assert main([str(source), "--docx", str(plain), "--nosolution"]) == 0
    solved_text, plain_text = _text(solved), _text(plain)
    assert "Solution" in solved_text
    assert "Solution" not in plain_text
    assert "Mice in the garden" in plain_text
    assert "Where does everyone stand?" in plain_text
    images = [n for n in zipfile.ZipFile(plain).namelist() if n.startswith("word/media/")]
    solved_images = [n for n in zipfile.ZipFile(solved).namelist() if n.startswith("word/media/")]
    assert len(images) == len(solved_images) - 1  # the solved board is the one left out


def test_nosolution_applies_to_docx_and_pdf_together(tmp_path, monkeypatch, capsys):
    from csp import cli, pdf_convert

    def unexpected(*args, **kwargs):
        pytest.fail("puzzle-only booklets must not run the solver")

    def convert(source, target):
        assert "Solution" not in _text(source)
        assert len(Document(str(source)).inline_shapes) == 1
        target.write_bytes(b"%PDF-1.4 mock\n")
        return "test converter"

    monkeypatch.setattr(cli.Solver, "solve", unexpected)
    monkeypatch.setattr(pdf_convert, "docx_to_pdf", convert)
    docx, pdf = tmp_path / "puzzle.docx", tmp_path / "puzzle.pdf"
    source = example("sudoku_1_4x4.txt")
    assert main([str(source), "--docx", str(docx), "--pdf", str(pdf), "--nosolution"]) == 0
    assert "Solution" not in _text(docx)
    assert pdf.read_bytes().startswith(b"%PDF-")
    assert "without solutions" in capsys.readouterr().out


def test_sudoku_nosolution_skips_solving_and_narration(tmp_path, monkeypatch):
    from csp import cli

    def unexpected(*args, **kwargs):
        pytest.fail("a puzzle-only booklet must not solve or narrate the solution")

    monkeypatch.setattr(cli.Solver, "solve", unexpected)
    monkeypatch.setattr(cli.sudoku_story, "explain", unexpected)
    out = tmp_path / "sudoku.docx"
    source = example("sudoku_17_9x9_pointing.txt")
    assert main([str(source), "--docx", str(out), "--nosolution"]) == 0
    text = _text(out)
    assert "Fill the grid" in text
    assert "Solution" not in text
    assert len(Document(str(out)).inline_shapes) == 1


def test_clue_text_override_wins():
    source = example("wie-doet-het-met-wie-2.txt").read_text()
    assert load_presentation(source).clue_text[2].startswith("Sanne draagt alleen een badjas")


def test_puzzle_without_presentation_still_gets_a_booklet(tmp_path):
    source = example("murdoku_3_house.txt")
    plain = source.read_text().split("# Booklet text")[0]
    assert not load_presentation(plain).title
    out = tmp_path / "plain.docx"
    write_docx(plain, out, source.parent)
    text = _text(out)
    assert "The figures and their clues" in text
    groups = figure_clues(plain)
    assert all(figure.name in text for figure in groups.figures)
    assert all(clue.text in text for clue in groups.other)
    assert "Ben is on the carpet and is not beside the lamp." in text


@pytest.mark.parametrize(
    ("name", "note"),
    [
        (
            "murdoku_3_house",
            "Only the puzzle's stated rules and clues determine what is possible;",
        ),
        (
            "zoo-murdoku-1",
            "Alleen de expliciete regels en aanwijzingen bepalen wat mogelijk is;",
        ),
    ],
)
def test_murdoku_booklet_includes_the_character_description_note(name, note, tmp_path):
    out = tmp_path / f"{name}.docx"
    assert main([str(example(f"{name}.txt")), "--docx", str(out)]) == 0
    text = _text(out)
    assert text.count(note) == 1


def test_murdoku_booklet_keeps_door_and_distance_rules_when_intro_mentions_points(tmp_path):
    source = example("murdoku_2_point_objects.txt")
    text = (
        source.read_text()
        .replace("PointObjects:", "EdgeItems:\ngate: door r1c3 r1c4\nPointObjects:")
        .replace("Clues:\n", "Clues:\nAda on edge_item:gate\nAda dir:manhattan Bo <= 2\n")
        .replace(
            "\n\nQuestion:",
            "\nThe distance is a mystery; take your first steps into the garden.\n\nQuestion:",
        )
    )
    out = tmp_path / "mixed-targets.docx"
    write_docx(text, out, source.parent)
    rendered = _text(out)
    assert (
        "On a door means standing on either square it touches, even across an area boundary."
        in rendered
    )
    assert (
        "On a point object means standing on any square it touches, even in another area."
        in rendered
    )
    assert "Distance counts steps across sides, not diagonals." in rendered


def test_missing_figure_image_falls_back_to_text(tmp_path):
    base = (example("prrrdoku1.txt")).read_text()
    source = base.replace(
        "Figures:\nVladimir: de poes die iemand op schoot zoekt, zonder eigen aanwijzingen",
        "Figures:\nVladimir: de poes ; image=missing.png",
    )
    out = tmp_path / "x.docx"
    write_docx(source, out, tmp_path)
    assert "Vladimir (de poes)" in _text(out)


def test_pages_pdf_export_converts_paths_to_posix_files(monkeypatch, tmp_path):
    source = tmp_path / "booklet.docx"
    target = tmp_path / "booklet.pdf"
    source.write_bytes(b"docx")

    called = {}

    def fake_run(command):
        called["command"] = command
        target.write_bytes(b"pdf")
        return type("Result", (), {"returncode": 0, "stdout": "", "stderr": ""})()

    monkeypatch.setattr("csp.pdf_convert.converters", lambda: ["Pages"])
    monkeypatch.setattr("csp.pdf_convert._run", fake_run)

    from csp.pdf_convert import docx_to_pdf

    assert docx_to_pdf(source, target) == "Pages"
    script = called["command"][2]
    assert "set sourceFile to POSIX file source" in script
    assert "set targetFile to POSIX file target" in script
    assert "export theDocument to targetFile as PDF" in script
    assert target.exists()


def test_figure_image_is_embedded(tmp_path):
    from PIL import Image

    Image.new("RGB", (20, 20), "red").save(tmp_path / "v.png")
    source = (
        (example("prrrdoku1.txt"))
        .read_text()
        .replace(
            "Vladimir: de poes die iemand op schoot zoekt, zonder eigen aanwijzingen",
            "Vladimir: poes ; image=v.png",
        )
    )
    out = tmp_path / "x.docx"
    write_docx(source, out, tmp_path)
    media = [n for n in zipfile.ZipFile(out).namelist() if n.startswith("word/media/")]
    assert len(media) == 2 + len(object_list(source))


def test_bad_presentation_is_rejected_and_linted():
    bad = (example("prrrdoku1.txt")).read_text() + "\nFigures:\nNobody: x\n"
    with pytest.raises(ValueError):
        load_presentation(bad)


def test_human_readable_clues():
    got = clue_texts((example("food-murdoku-3.txt")).read_text())
    assert "Okonomiyaki is in column 1." in got
    assert "Gyoza is above Sushi." in got


def test_glob_makes_one_multi_puzzle_booklet(tmp_path):
    for name in PRRRDOKUS[:2]:
        (tmp_path / f"{name}.txt").write_text((example(f"{name}.txt")).read_text())
    out = tmp_path / "all.docx"
    assert main([str(tmp_path / "prrrdoku*.txt"), "--docx", str(out)]) == 0
    text = _text(out)
    assert "Prrrdoku 1" in text and "Prrrdoku 2" in text
    assert text.count("De figuren en hun aanwijzingen") == 2 and "Oplossing" in text
    assert text.rindex("Prrrdoku 1") > text.index("Oplossing")
    assert not (tmp_path / "all-solution.docx").exists()


def test_full_booklet_generates_for_every_published_puzzle(tmp_path, capsys):
    out = tmp_path / "all-puzzles.docx"
    files = played_examples()

    assert main([*(str(path) for path in files), "--docx", str(out)]) == 0
    assert out.is_file()
    assert f"({len(files)} puzzles, then their solutions)" in capsys.readouterr().out
    text = _text(out)
    assert "Oplossing" in text or "Solution" in text


def test_inline_wording_does_not_change_the_puzzle():
    from csp.murdoku_expression_file import load_expression_board

    source = example("prrrdoku1.txt").read_text()
    plain = source.replace(" | Otto zit precies één rij boven Tjitske.", "")
    board, rules, clues = load_expression_board(plain)
    original_board, original_rules, original_clues = load_expression_board(source)
    assert board == original_board
    assert [statement.formula for statement in (*rules, *clues)] == [
        statement.formula for statement in (*original_rules, *original_clues)
    ]


def test_direct_booklet_entry_detects_expressions_and_generates_its_solution_story(tmp_path):
    from csp.bruteforce import solutions

    source = example("murdoku_3_house.txt")
    text = source.read_text()
    (solution,) = solutions(text, "murdoku", limit=2)
    output = tmp_path / "house.docx"
    write_booklet([Entry(text, source, solution)], output)
    rendered = _text(output)
    assert all(f"{person} on {square}" in rendered for person, square in solution.items())


def _media(path):
    return [n for n in zipfile.ZipFile(path).namelist() if n.startswith("word/media/")]


def test_figures_folder_gives_thumbnails_by_name(tmp_path):
    from PIL import Image

    text = (example("tamagotchi-murdoku-6x6.txt")).read_text()
    (tmp_path / "t.txt").write_text(text)
    folder = tmp_path / "t-figures"
    folder.mkdir()
    Image.new("RGB", (20, 20), "green").save(folder / "Mametchi.png")
    out = tmp_path / "x.docx"
    write_booklet([Entry(text, tmp_path / "t.txt")], out)
    assert len(_media(out)) > 7  # board, six figures, then the objects


def test_icon_figures_use_builtin_icons(tmp_path):
    # Every icon= in the example is vendored, so each figure gets a thumbnail.
    text = (example("food-murdoku-2.txt")).read_text()
    out = tmp_path / "x.docx"
    write_booklet([Entry(text, example("food-murdoku-2.txt"))], out)
    figures = sum(1 for line in text.splitlines() if "icon=" in line)
    assert figures >= 4
    assert len(_media(out)) >= 1 + figures


def test_unknown_icon_is_linted(tmp_path, capsys):
    text = (example("food-murdoku-2.txt")).read_text().replace("U+1F35C", "nonsense")
    (tmp_path / "f.txt").write_text(text)
    main([str(tmp_path / "f.txt"), "--lint"])
    assert "unknown icon nonsense" in capsys.readouterr().out


def test_icon_that_is_not_vendored_is_linted(tmp_path, capsys):
    # A valid code point whose picture was never vendored would print as text.
    text = (example("food-murdoku-2.txt")).read_text().replace("U+1F35C", "U+1F680")
    (tmp_path / "f.txt").write_text(text)
    main([str(tmp_path / "f.txt"), "--lint"])
    assert "unknown icon U+1F680" in capsys.readouterr().out


def test_unknown_backdrop_is_linted(tmp_path, capsys):
    text = (
        example("food-murdoku-2.txt")
        .read_text()
        .replace("People:", "Backdrop:\nzorblax\n\nPeople:", 1)
    )
    (tmp_path / "f.txt").write_text(text)
    main([str(tmp_path / "f.txt"), "--lint"])
    assert "unknown backdrop icon zorblax" in capsys.readouterr().out


def test_unknown_decoration_is_linted(tmp_path, capsys):
    text = example("food-murdoku-2.txt").read_text()
    text = text.replace("People:", "Decorations:\nzorblax: r0.5c0.5\n\nPeople:", 1)
    (tmp_path / "f.txt").write_text(text)
    main([str(tmp_path / "f.txt"), "--lint"])
    assert "unknown decoration icon zorblax" in capsys.readouterr().out


def test_booklet_footer_carries_copyright_notice(tmp_path):
    from docx import Document

    from csp.docx_export import COPYRIGHT_NOTICE

    out = tmp_path / "b.docx"
    assert main([str(example("prrrdoku1.txt")), "--docx", str(out)]) == 0
    assert COPYRIGHT_NOTICE in Document(str(out)).sections[0].footer.paragraphs[0].text


def test_murdoku_booklet_credits_the_inventor_of_the_family(tmp_path):
    from csp.docx_export import MURDOKU_CREDIT

    out = tmp_path / "b.docx"
    assert main([str(example("prrrdoku1.txt")), "--docx", str(out)]) == 0
    texts = [paragraph.text for paragraph in Document(str(out)).paragraphs]
    assert MURDOKU_CREDIT in texts
    assert "Manuel Garand" in MURDOKU_CREDIT and "murdoku.com" in MURDOKU_CREDIT


@pytest.mark.parametrize("name", ["sudoku_5_9x9", "queens_1_4x4"])
def test_other_family_booklet_leaves_the_murdoku_credit_out(name, tmp_path):
    out = tmp_path / "b.docx"
    assert main([str(example(f"{name}.txt")), "--docx", str(out)]) == 0
    texts = [paragraph.text for paragraph in Document(str(out)).paragraphs]
    assert not any("Manuel Garand" in text for text in texts)


@pytest.mark.parametrize("name", ["sudoku_5_9x9", "queens_1_4x4", "tents_3_4x4", "calcudoku_1_4x4"])
def test_other_families_get_rules_puzzle_and_solution(name, tmp_path):
    out = tmp_path / "b.docx"
    assert main([str(example(f"{name}.txt")), "--docx", str(out)]) == 0
    document = Document(str(out))
    headings = [p.text for p in document.paragraphs if p.style.name == "Heading 1"]
    assert len(headings) == 2 and headings[1].startswith("Solution")
    assert any(p.text == "Rules" for p in document.paragraphs)
    assert any(p.text == "How to solve it" for p in document.paragraphs)
    assert len(document.inline_shapes) == 2


def test_rooms_booklet_prints_intro_rules_clues_question_and_solution(tmp_path):
    """A rooms page carries the prose itself: the plan picture leaves the clues out."""
    from csp import rooms

    source = example("rooms_2_5x7.txt")
    text = source.read_text()
    presentation = load_presentation(text)
    puzzle = rooms.parse(text)
    out = tmp_path / "rooms.docx"
    assert main([str(source), "--docx", str(out)]) == 0
    document = Document(str(out))
    texts = [paragraph.text for paragraph in document.paragraphs]
    joined = "\n".join(texts)
    assert presentation.intro and presentation.intro[0] in texts
    assert "Rules" in texts and "Clues" in texts and "Who is where" in texts
    for number, sentence in enumerate(puzzle.clue_lines, 1):
        assert f"{number}. {sentence}" in texts
    assert presentation.question in texts
    reveal = " ".join(presentation.reveal)
    assert reveal and reveal in texts
    assert joined.index(reveal) > joined.index("Who is where")
    # One plan per page, plus a key thumbnail for every room property.
    assert len(document.inline_shapes) == 2 + 2 * len(puzzle.tags)


def test_a_rooms_picture_can_leave_its_clues_and_key_out():
    from csp import picture, rooms

    puzzle = rooms.parse(example("rooms_2_5x7.txt").read_text())
    full = picture.rooms_picture(puzzle, cell=60)
    bare = picture.rooms_picture(puzzle, cell=60, clue_lines=False, legend=False)
    assert bare.size[1] < full.size[1]
    phrase = puzzle.phrase(next(iter(puzzle.tags)))
    assert phrase in full.to_svg()
    assert phrase not in bare.to_svg()


def test_a_rooms_picture_can_leave_its_properties_out():
    """A hand-out hides where the mirror and the pepernoten are: no icons, no key."""
    from csp import icons, picture, rooms

    puzzle = rooms.parse(example("rooms_2_5x7.txt").read_text())
    tag = next(iter(puzzle.tags))
    icon = icons.object_icon(tag)
    assert icon is not None
    marker = f"emoji-{icon.emoji}" if icon.emoji else f"icon-{icon.name}"
    with_properties = picture.rooms_picture(puzzle, cell=60).to_svg()
    bare = picture.rooms_picture(puzzle, cell=60, clue_lines=False, properties=False).to_svg()
    assert marker in with_properties
    assert marker not in bare
    assert puzzle.phrase(tag) not in bare


def test_sudoku_booklet_uses_readable_bold_pattern_narrative(tmp_path):
    out = tmp_path / "sudoku.docx"
    assert main([str(example("sudoku_17_9x9_pointing.txt")), "--docx", str(out)]) == 0
    document = Document(str(out))
    paragraphs = [p for p in document.paragraphs if "Locked candidate." in p.text]
    assert len(paragraphs) == 1
    assert any("cross 4 out" in run.text and run.bold for run in paragraphs[0].runs)
    assert all(run.font.size.pt == 10 for run in paragraphs[0].runs)
    assert "rule single" not in _text(out)


def test_sudoku_booklet_falls_back_to_the_generic_story(tmp_path):
    out = tmp_path / "sudoku-chains.docx"
    assert main([str(example("sudoku_33_9x9_chains.txt")), "--docx", str(out)]) == 0
    text = _text(out)
    assert "Chain. If r3c7 ≠ 8" in text
    assert "rule single" not in text


def test_calcudoku_booklet_keeps_case_continuations_separate(tmp_path):
    out = tmp_path / "calcudoku.docx"
    assert main([str(example("calcudoku_12_6x6.txt")), "--docx", str(out)]) == 0
    paragraphs = Document(str(out)).paragraphs
    first = next(i for i, p in enumerate(paragraphs) if p.text.startswith("Suppose r2c2 = 6."))
    assert paragraphs[first + 1].text.startswith("Continuing the case r2c2 = 6.")
    assert any(
        run.bold and "r2c2 ≠ 6" in run.text
        for paragraph in paragraphs[first + 1 :]
        for run in paragraph.runs
    )


def test_sudoku_booklet_localizes_the_explanation_heading(tmp_path):
    source = tmp_path / "sudoku.txt"
    text = "Language: nl\nGivens:\n" + example("sudoku_17_9x9_pointing.txt").read_text()
    source.write_text(text)
    out = tmp_path / "sudoku.docx"
    assert main([str(source), "--docx", str(out)]) == 0
    rendered = _text(out)
    assert "Zo los je het op" in rendered
    assert "Gebonden kandidaat." in rendered


def _read(name):
    return (example(f"{name}.txt")).read_text()


def test_clues_are_grouped_per_person():
    paragraphs = clue_paragraphs(_read("zoo-murdoku-1"))
    makaak = next(p for p in paragraphs if p.startswith("De makaak"))
    assert makaak == "De makaak is in de bergen en staat niet naast het gras."
    assert sum(p.startswith("De kameel") for p in paragraphs) == 1


@pytest.mark.parametrize("language", ["en", "nl"])
def test_sudoku_booklet_includes_all_active_variant_rules(language, tmp_path):
    from csp.story import family_rules

    text = (
        example("sudoku_16_4x4_kropki_consecutive_thermometers.txt").read_text()
        + f"\nLanguage:\n{language}\n"
    )
    source = tmp_path / "variants.txt"
    source.write_text(text)
    out = tmp_path / "variants.docx"
    assert main([str(source), "--docx", str(out)]) == 0
    rendered = _text(out)
    assert all(rule in rendered for rule in family_rules(text, "sudoku"))


@pytest.mark.parametrize("language", ["en", "nl"])
def test_sudoku_booklet_includes_sandwich_rule_with_grid_size(language, tmp_path):
    from csp.story import family_rules

    text = example("sandwich_1_4x4.txt").read_text() + f"\nLanguage:\n{language}\n"
    source = tmp_path / "sandwich.txt"
    source.write_text(text)
    out = tmp_path / "sandwich.docx"
    assert main([str(source), "--docx", str(out)]) == 0
    assert all(rule in _text(out) for rule in family_rules(text, "sudoku"))


def test_exactly_one_same_area_distance_reads_as_either_or():
    paragraphs = clue_paragraphs(_read("murdoku_sparse_mystery"))
    assert any(
        "Either Tomas and Mara are in the same area, or Tomas and Ria are in the same area, "
        "but not both." in p
        for p in paragraphs
    )


def test_two_alternatives_read_as_either_or_not_both():
    clues = clue_texts(_read("murdoku_3_house"))
    assert any(c.startswith("Either Ada is in the study, or Ben is in the hall") for c in clues)


@pytest.fixture
def companion_attribute_puzzle():
    return (
        """Size: 3
Regions:
a: room
Grid:
a a a
a a a
a a a
People:
Akumatchi
Ichigotchi
Hashizotchi
Attributes:
friend: Ichigotchi Hashizotchi
Words:
name.attribute: a {name}
Clues:
count (people in area of Akumatchi) = 1 + 1 and """
        "every ((people except Akumatchi) in area of Akumatchi) is attribute:friend\n"
    )


def test_attribute_target_can_be_reworded(companion_attribute_puzzle):
    text = companion_attribute_puzzle.replace("a {name}", "one of the {name}s", 1)
    (paragraph,) = clue_paragraphs(text)
    assert (
        "Akumatchi shares an area with exactly one other person, "
        "and that person is one of the friends"
    ) in paragraph
    assert "attribute friend" not in paragraph


def test_companion_count_and_universal_attribute_membership_are_preserved(
    companion_attribute_puzzle,
):
    (paragraph,) = clue_paragraphs(companion_attribute_puzzle)
    assert (
        "Akumatchi shares an area with exactly one other person, and that person is a friend"
    ) in paragraph
    for fallback in ("plus", "the number of", "every member of", "member of at least one"):
        assert fallback not in paragraph


@pytest.mark.parametrize(("size", "mark"), [(6, "quiet"), (9, "social"), (12, "social")])
def test_tamagotchi_count_includes_every_figure(size, mark):
    text = _read(f"tamagotchi-murdoku-{size}x{size}")
    presentation = load_presentation(text)
    clues = clue_paragraphs(text, presentation.clue_text)
    assert f"Exactly one figure stands on a {mark} square." in clues


def test_tamagotchi_question_leaves_quiet_squares_open():
    text = _read("tamagotchi-murdoku-12x12")
    presentation = load_presentation(text)
    clues = clue_paragraphs(text, presentation.clue_text)
    assert "Violetchi is on the stage." in clues
    assert "which figures, if any, occupy quiet squares" in presentation.question


def test_solution_without_clue_numbers():
    from csp.story import explain

    assert (
        "(" not in explain(_read("zoo-murdoku-1"), numbered=False).replace("**", "").split(":")[0]
    )
    assert "which clue" not in explain(_read("murdoku_composition"), numbered=False)


def test_zoo_roles_are_not_called_roles():
    from csp.story import explain

    text = explain(_read("zoo-murdoku-1"), numbered=False)
    assert "de rol" not in text
    # The figure list already says which animals are apes; the booklet does not repeat it.
    assert "is geen aap" not in text
    assert "is geen aap" in explain(_read("zoo-murdoku-1"))


def test_examples_print_all_and_only_their_explicit_numbered_clues():
    from csp.murdoku_expression_file import load_expression_board
    from csp.puzzlefile import detect
    from csp.story import figure_clues

    for path in all_examples():
        text = path.read_text()
        if detect(text) == "murdoku":
            _, _, clues = load_expression_board(text)
            printed = figure_clues(text)
            paragraphs = [clue for figure in printed.figures for clue in figure.clues] + list(
                printed.other
            )
            assert {number for clue in paragraphs for number in clue.sources} == set(
                range(1, len(clues) + 1)
            ), path.name


def _lint_output(text):
    from csp.cli import _murdoku_lint, load
    from csp.puzzlefile import load_board_layout

    board = load_board_layout(text)
    return "\n".join(_murdoku_lint(board, [], load(text, "murdoku").model, text))


def test_zoo_puzzles_have_no_one_person_role():
    for i in (1, 2, 3):
        assert "can only be held" not in _lint_output(_read(f"zoo-murdoku-{i}"))


def test_single_holder_role_is_linted():
    text = _read("zoo-murdoku-1").replace("RoleEligibility:\n", "RoleEligibility:\nsolo: Leeuw\n")
    text = text.replace("Roles:\n", "Roles:\nsolo: 1\n")
    assert "role solo can only be held by Leeuw" in _lint_output(text)


def test_furthest_clue_names_nobody_to_compare_with():
    text = _read("prrrdoku3")
    assert "van alle figuren het verst van Mao" in " ".join(clue_paragraphs(text))
    assert "dan Tim" not in " ".join(clue_paragraphs(text))


def test_board_notes_explain_marks_and_attributes_and_roles_are_listed_apart():
    from csp.story import attribute_list, board_notes, role_list

    notes = board_notes(_read("murdoku_composition"))
    assert any("whoever stands on one is alone in their area" in n for n in notes)
    assert not any("trained" in n for n in notes)
    assert ("trained", "Cal and Dee") in attribute_list(_read("murdoku_composition"))
    assert not any("navigator" in n for n in notes)
    assert ("navigator", "held by exactly one person, chosen from Cal and Dee") in role_list(
        _read("murdoku_composition")
    )


def test_booklet_lists_roles_under_the_board(tmp_path):
    out = tmp_path / "r.docx"
    assert main([str(example("murdoku_composition.txt")), "--docx", str(out)]) == 0
    texts = [p.text for p in Document(str(out)).paragraphs]
    assert any(t.startswith("The attributes") and "trained: Cal and Dee" in t for t in texts)
    assert any(t.startswith("The roles") and "navigator: held by" in t for t in texts)


def test_booklet_groups_objects_by_kind_on_one_line(tmp_path):
    out = tmp_path / "o.docx"
    assert main([str(example("murdoku_orient_express.txt")), "--docx", str(out)]) == 0
    line = next(p.text for p in Document(str(out)).paragraphs if p.text.startswith("De voorwerpen"))
    assert "Begaanbaar:" in line and "Blokkerend:" in line
    assert line.index("Treinbank") < line.index("Blokkerend:") < line.index("Klok")
    assert "hier kan niemand staan" not in line


def test_booklet_combines_each_figure_description_and_clues_without_numbers(tmp_path):
    out = tmp_path / "b.docx"
    assert main([str(example("prrrdoku1.txt")), "--docx", str(out)]) == 0
    document = Document(str(out))
    assert not any(p.text.startswith("1.\t") for p in document.paragraphs)
    assert "De figuren en hun aanwijzingen" in [p.text for p in document.paragraphs]
    assert "De figuren" not in [p.text for p in document.paragraphs]
    assert "Aanwijzingen" not in [p.text for p in document.paragraphs]
    assert len(document.tables) == 1
    rows = document.tables[0].rows
    assert len(rows) == 7
    assert rows[0].cells[1].text == "Tim staat naast de klimwand."
    assert rows[-1].cells[1].text == (
        "Vladimir (de poes die iemand op schoot zoekt, zonder eigen aanwijzingen)"
    )
    assert rows[-1].cells[1].paragraphs[0].runs[0].bold
    # Joint subjects retain both names without repeating the heading.
    assert rows[3].cells[1].text == "Anna en Jos staan in hetzelfde gebied."


def test_booklet_keeps_semantic_custom_clues_with_their_figure(tmp_path):
    source = example("murdoku_3_house.txt")
    text = source.read_text().replace(
        "Ada dir:left Dirk", "Ada dir:left Dirk | The person to Dirk's left is Ada."
    )
    out = tmp_path / "custom.docx"
    write_docx(text, out, source.parent)
    document = Document(str(out))
    ada = document.tables[0].rows[0].cells[1].text
    assert ada.startswith("Ada\n")
    assert "The person to Dirk's left is Ada." in ada
    assert "Other clues" in _text(out)  # The either/or clue has no single owner.


@pytest.mark.parametrize("number", [1, 2, 3])
def test_vietnam_booklet_keeps_clear_avoidance_clues_with_each_traveler(number, tmp_path):
    source = example(f"vietnam-murdoku-{number}.txt")
    out = tmp_path / "vietnam.docx"
    write_docx(source.read_text(), out, source.parent)
    rows = Document(str(out)).tables[0].rows
    for row, person in zip(rows[:2], ("Pippo", "Swena"), strict=True):
        clue = row.cells[1].text
        assert person in clue
        assert "staat niet op of direct naast een vakje met een varkensvleesgerecht" in clue
        assert "(ook niet schuin, en dit geldt zelfs over gebiedsgrenzen heen)" in clue
        assert "bún chả" not in clue
        assert "iemand op" not in clue
        assert "koningszet" not in clue


def test_booklet_uses_display_names_and_keeps_late_reveal_descriptions(tmp_path):
    source = example("zoo-murdoku-1.txt")
    out = tmp_path / "zoo.docx"
    write_docx(source.read_text(), out, source.parent)
    rows = Document(str(out)).tables[0].rows
    assert rows[0].cells[1].text == (
        "De leeuw (altijd alleen in zijn verblijf) is in de savanne.\n"
        "Staat alleen in zijn verblijf."
    )
    assert rows[-1].cells[1].text == (
        "De verzorger (wordt als laatste geplaatst) deelt een verblijf met precies één dier."
    )
    assert rows[3].cells[1].text == "De kameel staat links van de berggorilla."


def test_vietnam_booklet_combines_figure_rule_with_its_description(tmp_path):
    from csp.story import phrase

    source = example("vietnam-murdoku-3.txt")
    text = source.read_text()
    out = tmp_path / "vietnam.docx"
    write_docx(text, out, source.parent)
    document = Document(str(out))
    paragraphs = [p.text for p in document.paragraphs]
    rules = [p.text for p in document.paragraphs if p.style.name == "List Bullet"]
    intro = next(
        paragraph
        for paragraph in load_presentation(text).intro
        if "precies twee anderen: Pippo en Swena" in paragraph
    )
    # The personalized rule stays in the intro, which is printed above the reference.
    assert paragraphs.index(intro) < paragraphs.index(phrase(text, "doc.rules_title"))
    assert not any("precies twee anderen: Pippo en Swena" in rule for rule in rules)
    assert not any("allebei reizigers" in rule for rule in rules)
    assert document.tables[0].rows[-1].cells[1].text == (
        "De rau muống (rau muống xào, waterspinazie met knoflook) "
        "deelt een gebied met precies twee anderen, en dat zijn allebei reizigers."
    )
    assert "zonder eigen aanwijzingen" not in document.tables[0].rows[-1].cells[1].text


def test_booklet_global_clues_are_separate_and_each_shown_once(tmp_path):
    source = example("murdoku_composition.txt")
    text = source.read_text()
    out = tmp_path / "counts.docx"
    write_docx(text, out, source.parent)
    document = Document(str(out))
    paragraphs = [p.text for p in document.paragraphs]
    heading = paragraphs.index("Other clues")
    other = [clue.text for clue in figure_clues(text).other]
    assert paragraphs[heading + 1 : heading + 1 + len(other)] == other
    rendered = _text(out)
    assert all(rendered.count(clue) == 1 for clue in other)
    assert all(
        clue not in cell.text
        for row in document.tables[0].rows
        for cell in row.cells
        for clue in other
    )


def test_figure_fit_reserves_clueless_rows_and_wrapped_descriptions():
    from dataclasses import replace

    from csp.docx_export import _figure_clue_height
    from csp.story import FigureClues

    clues = figure_clues(_read("prrrdoku1"))
    height = _figure_clue_height(clues, False)
    more_cast = replace(clues, figures=(*clues.figures, FigureClues("Extra", "Extra", "", ())))
    long_description = replace(clues.figures[-1], description="Late-reveal description. " * 30)
    longer = replace(clues, figures=(*clues.figures[:-1], long_description))
    assert _figure_clue_height(more_cast, False) > height
    assert _figure_clue_height(longer, False) > height
    assert _figure_clue_height(longer, True) < _figure_clue_height(longer, False)


def test_booklet_page_has_the_space_used_by_its_fit_estimates(tmp_path):
    from docx.shared import Cm

    from csp.docx_export import PAGE_BODY_CM, TEXT_WIDTH_CM

    source = example("murdoku_3_house.txt")
    out = tmp_path / "page.docx"
    write_docx(source.read_text(), out, source.parent)
    section = Document(str(out)).sections[0]
    assert (section.page_height - section.top_margin - section.bottom_margin) / Cm(1) >= (
        PAGE_BODY_CM
    )
    assert (section.page_width - section.left_margin - section.right_margin) / Cm(1) == (
        pytest.approx(TEXT_WIDTH_CM, abs=0.01)
    )


def test_dense_puzzle_compacts_rules_without_dropping_them_or_the_question(tmp_path):
    from csp.story import murdoku_reference_rules

    sizes = []
    source = example("murdoku_1_first_case.txt")
    description = "Wouter: has no clues of his own"
    assert description in source.read_text()
    for extra in (" and a very long story" * 200, ""):
        text = source.read_text().replace(description, description + extra)
        output = tmp_path / f"{source.stem}.docx"
        write_docx(text, output, source.parent)
        document = Document(str(output))
        bullets = [p for p in document.paragraphs if p.style.name == "List Bullet"]
        assert [p.text for p in bullets] == murdoku_reference_rules(text)
        assert load_presentation(text).question in _text(output)
        normal = document.styles["Normal"].font.size.pt
        sizes.append(
            {run.font.size.pt if run.font.size else normal for p in bullets for run in p.runs}
        )
    assert max(sizes[0]) < min(sizes[1])


def test_board_notes_name_the_areas_of_a_tag():
    from csp.story import board_notes

    notes = board_notes(_read("murdoku_sparse_mystery"))
    assert "The noble areas are Maras house and Blue hall." in notes


def test_booklet_is_numbered_by_category_and_has_a_contents_page(tmp_path):
    out = tmp_path / "t.docx"
    names = [str(example("food-murdoku-2.txt")), str(example("zoo-murdoku-1.txt"))]
    assert main([*names, "--docx", str(out)]) == 0
    document = Document(str(out))
    texts = [p.text for p in document.paragraphs]
    assert texts[0] == "Inhoud"  # the first puzzle, Dutch, sets the language
    lines = [t.split("\t")[0] for t in texts if "\t" in t]
    assert [line.split(":")[0] for line in lines[:3]] == [
        "1. Dierentuin-murdoku 5x5",
        "2. Food Murdoku 5x5",
        "Oplossingen",
    ]
    assert "Murdoku \u00b7 Japanese food" in texts
    assert any(text.startswith("Solution 2") for text in texts)
    xml = document.element.xml
    assert 'w:anchor="puzzle0"' in xml and 'w:name="puzzle1"' in xml


def test_single_puzzle_booklet_has_no_contents(tmp_path):
    out = tmp_path / "s.docx"
    assert main([str(example("prrrdoku1.txt")), "--docx", str(out)]) == 0
    assert "Contents" not in [p.text for p in Document(str(out)).paragraphs]


def test_booklet_solutions_have_no_empty_reasons_or_clue_numbers():
    import re

    from csp.story import explain

    for name in ("menu-murdoku-3", "zoo-murdoku-1", "food-murdoku-1", "prrrdoku1"):
        text = explain(_read(name), numbered=False)
        assert ", ." not in text and ": ." not in text, name
        assert not re.search(r"\b(clue|aanwijzing) \d", text), name
        assert not re.search(r"\(via [\d, en]+\)", text), name


def test_booklet_population_explanation_includes_the_unnumbered_comparison(tmp_path):
    source = example("japan-2-samen-onderweg.txt")
    output = tmp_path / "population.docx"
    assert main([str(source), "--docx", str(output)]) == 0
    rendered = _text(output)
    assert "Keiko en Mio zijn in Osaka, dus daar zijn minstens twee mensen." in rendered
    assert (
        "Het gebied met de meeste mensen is Tokyo, dus zijn er in Tokyo minstens drie mensen."
        in rendered
    )
    assert "Samen zijn dat alle vijf mensen, dus niemand is in Okinawa." in rendered
    paragraph = next(p for p in Document(str(output)).paragraphs if "Keiko en Mio zijn" in p.text)
    bold = [run.text for run in paragraph.runs if run.bold]
    assert "daar zijn minstens twee mensen" in bold
    assert "zijn er in Tokyo minstens drie mensen" in bold
    assert "niemand is in Okinawa" in bold
    assert any("Keiko en Mio zijn in Osaka" in run.text and not run.bold for run in paragraph.runs)
    assert all("Keiko en Mio zijn in Osaka" not in run for run in bold)
    assert "**" not in rendered


def test_booklet_highlights_the_unnumbered_line_and_population_conclusions(tmp_path):
    source = example("japan-1-samen-in-de-blauwe-bladeren.txt")
    output = tmp_path / "line.docx"
    assert main([str(source), "--docx", str(output)]) == 0
    document = Document(str(output))
    paragraph = next(
        p for p in document.paragraphs if "Mizuki zit op een vakje dat de torii raakt" in p.text
    )
    instruction = "streep de zes andere nog open vakjes in die kolom weg"
    assert (
        f"Mizuki zit op een vakje dat de torii raakt: in kolom 1, dus {instruction}: "
        "r2k1, r5k1, r6k1, r7k1, r8k1 en r9k1." in paragraph.text
    )
    assert any(instruction in run.text for run in paragraph.runs if run.bold)
    assert "**" not in paragraph.text
    paragraph = next(
        p for p in document.paragraphs if "alle andere vrije vakjes in Hiroshima" in p.text
    )
    assert "De gebieden met de minste mensen zijn Hiroshima en Okinawa, dus" in paragraph.text
    bold = [run.text for run in paragraph.runs if run.bold]
    assert "alleen Goro zit in Hiroshima" in bold
    assert "alleen Tatsuya zit in Okinawa" in bold


def test_worked_solution_sets_quoted_rules_in_italics(tmp_path):
    output = tmp_path / "quotes.docx"
    assert main([str(example("kerstherberg-murdoku-1.txt")), "--docx", str(output)]) == 0
    runs = [run for p in Document(str(output)).paragraphs for run in p.runs]
    assert any(run.italic and run.text.startswith("Wie dronken is, moet") for run in runs)
    assert "*" not in _text(output)


def test_markers_become_bold_and_italic_runs_but_a_loose_star_stays():
    from csp.docx_export import _runs

    paragraph = Document().add_paragraph()
    _runs(paragraph, "By *rule 1*, **A is *not* here**; 2 * 3 * 4.")
    assert [(run.text, bool(run.bold), bool(run.italic)) for run in paragraph.runs] == [
        ("By ", False, False),
        ("rule 1", False, True),
        (", ", False, False),
        ("A is ", True, False),
        ("not", True, True),
        (" here", True, False),
        ("; 2 * 3 * 4.", False, False),
    ]


def test_solution_text_size_ignores_bold_markers(tmp_path, monkeypatch):
    import csp.docx_export as docx_export

    source = example("murdoku_3_house.txt")
    text = "A" * docx_export.CLUE_LINE_CHARS

    def text_size(marked):
        explanation = "\n\n".join(f"- {marked}" for _ in range(20))
        monkeypatch.setattr(docx_export, "explain", lambda *_args, **_kwargs: explanation)
        output = tmp_path / "sizing.docx"
        write_docx(source.read_text(), output, source.parent, solution={})
        steps = [p for p in Document(str(output)).paragraphs if "AAAA" in p.text]
        assert len(steps) == 20
        return {run.font.size for step in steps for run in step.runs}

    assert text_size(text) == text_size(f"**{text}**") == text_size(f"*{text}*") == {None}


def test_repeated_premises_are_merged():
    import itertools
    import re

    from csp.story import explain

    for name in ("menu-murdoku-3", "zoo-murdoku-1", "zoo-murdoku-3", "prrrdoku2"):
        text = explain(_read(name), numbered=False)
        premises = [
            re.split(", (?:dus|so) ", s)[0] if re.search(", (?:dus|so) ", s) else None
            for s in re.split(r"(?<=\.) ", text)
        ]
        repeats = [a for a, b in itertools.pairwise(premises) if a is not None and a == b]
        assert not repeats, (name, repeats)


def test_pdf_writes_every_example_murdoku_without_puzzle_files(tmp_path, monkeypatch, capsys):
    import shutil

    from csp import cli, pdf_convert

    seen = {}

    def fake_convert(source, target):
        seen["text"] = "\n".join(p.text for p in Document(str(source)).paragraphs)
        shutil.copy(source, target)
        return "Fake Office"

    monkeypatch.setattr(pdf_convert, "docx_to_pdf", fake_convert)
    monkeypatch.chdir(tmp_path)
    files = cli._murdoku_examples()
    assert files and all("tests" not in file.parts for file in files)
    assert {file.parent.name for file in files} >= {"demo", "prrrdoku", "wie-doet-het-met-wie"}
    assert main(["--pdf"]) == 0
    assert (tmp_path / "booklet.pdf").exists()
    assert "Prrrdoku 1" in seen["text"] and "Sudoku" not in seen["text"]
    assert f"({len(files)} puzzles" in capsys.readouterr().out


def test_pdf_with_a_puzzle_file_writes_beside_it(tmp_path, monkeypatch):
    import shutil

    from csp import pdf_convert

    monkeypatch.setattr(
        pdf_convert, "docx_to_pdf", lambda source, target: shutil.copy(source, target) and "Fake"
    )
    source = tmp_path / "prrrdoku1.txt"
    shutil.copy(example("prrrdoku1.txt"), source)
    assert main([str(source), "--pdf"]) == 0
    assert (tmp_path / "prrrdoku1.pdf").exists()


def test_pdf_without_an_office_program_explains_what_to_install(tmp_path, monkeypatch):
    from csp import pdf_convert

    monkeypatch.setattr(pdf_convert, "converters", lambda: [])
    with pytest.raises(pdf_convert.ConversionError, match="install LibreOffice"):
        pdf_convert.docx_to_pdf(tmp_path / "x.docx", tmp_path / "x.pdf")


def test_docx_without_puzzle_files_takes_the_example_murdoku(tmp_path, monkeypatch, capsys):
    # The PDF test above builds the booklet of every example; two puzzles are
    # enough to check the default --docx name and count.
    from csp import cli

    files = [file.resolve() for file in cli._murdoku_examples()[:2]]
    monkeypatch.setattr(cli, "_murdoku_examples", lambda: files)
    monkeypatch.chdir(tmp_path)
    assert main(["--docx"]) == 0
    assert (tmp_path / "booklet.docx").exists()
    assert "(2 puzzles" in capsys.readouterr().out


def test_an_object_with_several_pieces_is_named_indefinitely_despite_its_words():
    clues = clue_texts(_read("murdoku_orient_express"))
    assert "Anastasia zit op een perronbankje." in clues
    assert "Vladimir staat niet naast een treinbank." in clues
    assert not any("het perronbankje" in clue for clue in clues)


def test_english_uses_an_before_a_vowel_for_one_of_several_objects():
    from csp.puzzlefile import load_board_layout
    from csp.story import Places, Wording

    text = """Size: 3
Language: en
Regions:
a: room #EEEEEE
Grid:
a a a
a a a
a a a
People:
Ada
Objects:
apple: standable r1c1
apple: standable r3c3
bench: standable r1c3
bench: standable r3c1
Words:
bench: the bench
"""
    board = load_board_layout(text)
    places = Places(board, Wording.read(text))
    assert places.thing("apple") == "an apple"
    assert places.thing("bench") == "a bench"


def test_one_of_several_windows_is_named_indefinitely():
    clues = clue_texts(_read("murdoku_orient_express_3"))
    assert "Bogdan zit op een vakje dat een raam raakt." in clues
    assert not any("het raam" in clue for clue in clues)


@pytest.mark.parametrize(
    ("story", "kept"), [("Short.", True), ("Long story. " * 200, False)], ids=["short", "long"]
)
def test_a_booklet_page_too_full_for_the_backdrop_leaves_it_out(story, kept, tmp_path, monkeypatch):
    import csp.docx_export as docx_export

    used = []
    original = docx_export._picture_stream

    def record(text, solution, role_statuses, backdrop=True, expressions=False):
        used.append(backdrop)
        return original(text, solution, role_statuses, backdrop, expressions)

    monkeypatch.setattr(docx_export, "_picture_stream", record)
    text = re.sub(
        r"(?ms)^Intro:\n.*?\n\n",
        lambda _: f"Intro:\n{story}\n\n",
        example("kerstherberg-murdoku-2.txt").read_text(),
    )
    assert story in text
    write_docx(text, tmp_path / "b.docx", tmp_path)
    assert used[-1] is kept


@pytest.mark.parametrize("name", ["kerstherberg-murdoku-3", "berghut-murdoku-3", "murdoku_3_house"])
def test_a_murdoku_board_is_large_and_the_clues_start_on_the_next_page(name, tmp_path):
    from csp.docx_export import PAGE_BODY_CM, TEXT_WIDTH_CM

    source = example(f"{name}.txt")
    output = tmp_path / "large.docx"
    write_docx(source.read_text(), output, source.parent, solution={})
    document = Document(str(output))
    boards = [shape for shape in document.inline_shapes if shape.width.cm > 5]
    assert len(boards) == 2
    for board in boards:
        assert 0.8 * TEXT_WIDTH_CM < board.width.cm <= TEXT_WIDTH_CM + 0.01
        assert board.height.cm < PAGE_BODY_CM
    breaks = [
        paragraph.style.name
        for paragraph in document.paragraphs
        if paragraph.paragraph_format.page_break_before
    ]
    assert breaks == ["Heading 2", "Heading 1", "Heading 2"]


def test_the_clues_of_every_published_murdoku_fit_one_page():
    from csp.docx_export import PAGE_BODY_CM, _clues_page_height
    from csp.murdoku_expression_file import load_expression_board
    from csp.puzzlefile import detect
    from csp.story import murdoku_reference_rules

    checked = 0
    for path in played_examples():
        text = path.read_text()
        if detect(text) != "murdoku":
            continue
        _, rules, clues = load_expression_board(text)
        reference = murdoku_reference_rules(text, expression_rules=rules, expression_clues=clues)
        figures = figure_clues(text, expressions=clues, expression_rules=rules)
        assert _clues_page_height(text, reference, figures) <= PAGE_BODY_CM, path.name
        checked += 1
    assert checked > 40


@pytest.mark.parametrize("expressions", [False, True])
def test_the_booklet_board_rings_the_objects_a_count_counts(monkeypatch, expressions):
    import csp.docx_export as docx_export
    import csp.picture as picture
    from csp.puzzlefile import load_board_layout

    seen = {}
    original = picture.murdoku_picture

    def capture(board, placed=None, **kwargs):
        seen.update(kwargs)
        return original(board, placed, **kwargs)

    monkeypatch.setattr(picture, "murdoku_picture", capture)
    text = example("wie-doet-het-met-wie-3.txt").read_text()
    docx_export._picture_stream(text, None, None, expressions=expressions)
    assert seen["count_scope"] == load_board_layout(text).squares_of(["badjas", "sloffen"])
    # The page states the counts itself, so the picture leaves those lines out.
    assert seen["count_lines"] is False


def test_the_booklet_prints_intro_before_the_rules_reference(tmp_path):
    from csp.story import phrase

    out = tmp_path / "hotel.docx"
    source = example("wie-doet-het-met-wie-5.txt")
    text = source.read_text()
    presentation = load_presentation(text)
    rules_heading = phrase(text, "doc.rules_title")
    assert main([str(source), "--docx", str(out)]) == 0
    document = Document(str(out))
    paragraphs = [paragraph.text for paragraph in document.paragraphs]
    bullets = [
        paragraph.text for paragraph in document.paragraphs if paragraph.style.name == "List Bullet"
    ]
    wouter = (
        "Wouter wordt als laatste geplaatst en is alleen in een gebied met degene "
        "met wie hij het doet: iemand in een badjas."
    )
    assert any(wouter in paragraph for paragraph in presentation.intro)
    assert paragraphs.index(presentation.intro[0]) < paragraphs.index(rules_heading)
    assert all(wouter not in bullet for bullet in bullets)
    assert len(bullets) == len(dict.fromkeys(bullets))

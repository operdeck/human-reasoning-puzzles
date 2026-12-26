import re
import unicodedata
from pathlib import Path

from csp import collection
from csp.collection import arrange, categories, category_label

ROOT = Path(__file__).resolve().parents[1]


def test_category_is_the_top_folder_below_the_common_root():
    root = Path("/x/examples")
    files = [root / "a.txt", root / "japanese-food" / "f.txt", root / "demo" / "sub" / "g.txt"]
    assert categories(files) == {files[0]: None, files[1]: "japanese-food", files[2]: "demo"}
    assert categories([root / "demo" / "one.txt"]) == {root / "demo" / "one.txt": None}


def test_category_label_reads_as_a_heading():
    assert category_label("japanese-food") == "Japanese food"
    assert category_label("wie-doet-het-met-wie") == "Wie doet het met wie"


def test_murdoku_first_demo_leading_then_families_with_natural_order():
    root = Path("/x/examples")
    kinds = {
        root / "sudoku_1_4x4.txt": "sudoku",
        root / "akari_1_6x6.txt": "akari",
        root / "zoo" / "t-12x12.txt": "murdoku",
        root / "zoo" / "t-6x6.txt": "murdoku",
        root / "demo" / "house.txt": "murdoku",
        root / "apple" / "a.txt": "murdoku",
    }
    listed = arrange(kinds)
    assert [item.path.name for item in listed] == [
        "house.txt", "a.txt", "t-6x6.txt", "t-12x12.txt", "akari_1_6x6.txt", "sudoku_1_4x4.txt"
    ]  # fmt: skip
    assert [item.number for item in listed] == [1, 2, 3, 4, 5, 6]
    assert listed[0].section == "Murdoku \u00b7 Demo"
    assert listed[4].section == "Akari"


def test_display_aliases_have_distinct_collection_sections():
    root = Path("/x/examples")
    paths = {
        root / "queens_1_4x4.txt": "starbattle",
        root / "queens_2_5x5.txt": "starbattle",
        root / "binairo_3_4x4.txt": "binairo",
        root / "tango_2_4x4.txt": "binairo",
    }
    names = {
        root / "queens_1_4x4.txt": "queens",
        root / "queens_2_5x5.txt": "queens",
        root / "binairo_3_4x4.txt": "binairo",
        root / "tango_2_4x4.txt": "tango",
    }
    sections = {item.path.name: item.section for item in arrange(paths, names)}
    assert sections == {
        "queens_1_4x4.txt": "Queens",
        "queens_2_5x5.txt": "Queens",
        "binairo_3_4x4.txt": "Binairo",
        "tango_2_4x4.txt": "Tango",
    }


def _anchor(label: str) -> str:
    """The index anchor for a section, as `web/src/sections.mjs` builds it."""
    text = unicodedata.normalize("NFKD", label)
    text = "".join(char for char in text if not unicodedata.combining(char))
    return "family-" + re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def test_every_section_preview_is_a_family_label_with_a_generated_picture():
    assert set(collection.SECTION_PREVIEWS) <= set(collection.FAMILY_LABELS.values())
    for label, name in collection.SECTION_PREVIEWS.items():
        picture = ROOT / "docs" / "images" / name
        assert picture.is_file(), f"{label} preview {name} is missing"
        assert picture.stat().st_size > 0, f"{label} preview {name} is empty"


def _readme_cards() -> list[tuple[str, str, str]]:
    """(anchor, href, line) for every README family card that shows a picture."""
    cards = []
    for line in (ROOT / "README.md").read_text(encoding="utf-8").splitlines():
        link = re.search(r'href="([^"#]*#(family-[a-z0-9-]+))"', line)
        if link and 'src="docs/images/' in line:
            cards.append((link.group(2), link.group(1), line))
    return cards


def test_the_readme_gallery_and_the_web_index_share_one_picture_per_section():
    """The README card image and the index thumbnail must be the same file."""
    shown: dict[str, str] = {}
    for anchor, _href, line in _readme_cards():
        pictures = re.findall(r'src="docs/images/([^"]+)"', line)
        # One card picture per section: a second picture in the same cell would
        # make the README and the index disagree about which one is the card.
        assert len(pictures) == 1, f"{anchor}: a card shows {len(pictures)} pictures"
        shown[anchor] = pictures[0]
    expected = {_anchor(label): name for label, name in collection.SECTION_PREVIEWS.items()}
    assert shown == expected


def test_every_readme_card_picture_links_to_its_family_section():
    """Clicking a gallery picture goes to the same link as the family name."""
    for anchor, href, line in _readme_cards():
        pictures = re.findall(r'src="docs/images/([^"]+)"', line)
        assert pictures, anchor
        for name in pictures:
            linked = f'<a href="{href}"><img src="docs/images/{name}"'
            assert linked in line, f"{anchor}: {name} does not link to {href}"
        wrapped = len(re.findall(rf'<a href="{re.escape(href)}"><img ', line))
        assert wrapped == line.count("<img "), f"{anchor}: an unlinked picture"


def test_readme_card_descriptions_repeat_the_family_rules():
    """The card blurb is the same text as the family's “How to play” block."""
    from csp import web

    sections = {_anchor(label): label for label in web.SECTION_RULES}
    for anchor, _href, line in _readme_cards():
        description = re.search(r"</strong><br>(.*?)<br>", line)
        assert description, anchor
        section = sections[anchor]
        assert description.group(1) == " ".join(web.SECTION_RULES[section]), (
            anchor,
            section,
        )

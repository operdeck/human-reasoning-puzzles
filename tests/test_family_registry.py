import pytest

from csp.puzzlefile import KINDS, detect


@pytest.mark.parametrize(
    "family, kind",
    [
        ("queens", "starbattle"),
        ("suguru", "suguru"),
        ("tectonic", "suguru"),
        ("rooms", "rooms"),
        ("starbattle", "starbattle"),
        ("binairo", "binairo"),
        ("tango", "binairo"),
        ("tents", "tents"),
        ("minesweeper", "minesweeper"),
        ("akari", "akari"),
        ("lightup", "akari"),
        ("kakurasu", "kakurasu"),
        ("battleships", "battleships"),
        ("towers", "towers"),
        ("skyscrapers", "towers"),
        ("mosaic", "mosaic"),
        ("dominosa", "dominosa"),
        ("rectangles", "rectangles"),
        ("shikaku", "rectangles"),
        ("coloured-shikaku", "coloured-shikaku"),
        ("square-jam", "square-jam"),
        ("unique-marker", "unique-marker"),
        ("magnets", "magnets"),
        ("undead", "undead"),
        ("pattern", "pattern"),
        ("nonogram", "pattern"),
        ("picross", "pattern"),
        ("map", "map"),
        ("fourcolour", "map"),
        ("kakuro", "kakuro"),
        ("killer", "sudoku"),
        ("arrow", "sudoku"),
        ("evenodd", "sudoku"),
        ("sandwich", "sudoku"),
        ("skyscrapersudoku", "sudoku"),
        ("hidato", "hidato"),
        ("numbrix", "hidato"),
        ("thermometers", "thermometers"),
        ("bridges", "bridges"),
        ("hashiwokakero", "bridges"),
        ("hitori", "hitori"),
        ("slitherlink", "slitherlink"),
    ],
)
def test_family_detector_maps_canonical_names_and_aliases(family, kind):
    assert detect(f"Family: {family}\n") == kind
    assert kind in KINDS

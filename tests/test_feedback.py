"""What each family declares for Auto-mark and Warnings, checked against its own puzzle.

These tests hold the exporter's side of the contract in issue #293: each family's
row in the audit table is backed by the metadata the shared player actually
receives, and that metadata only names cells and palette items a player can see.
"""

from csp import feedback, mapcolour
from tests.examples import example


def rules(name: str, kind: str) -> list[dict]:
    return feedback.rules(kind, example(name).read_text())


def of_kind(name: str, kind: str, rule_kind: str) -> list[dict]:
    return [rule for rule in rules(name, kind) if rule["kind"] == rule_kind]


def test_akari_reports_each_numbered_wall_and_its_target() -> None:
    from csp import akari

    text = example("akari_1_6x6.txt").read_text()
    puzzle = akari.parse(text)
    walls = feedback.rules("akari", text)
    expected = {
        f"Wall r{row + 1}c{col + 1}"
        for row in range(puzzle.size)
        for col in range(puzzle.size)
        if puzzle.board[row][col].isdigit()
    }
    assert {rule["label"] for rule in walls} == expected
    assert all(rule["items"] == ["bulb"] and rule.get("meter") for rule in walls)
    assert all(rule["allowed"] == [rule["target"]] for rule in walls)


def test_battleships_reports_both_line_totals() -> None:
    lines = rules("battleships_1_6x6_fleet.txt", "battleships")
    assert [rule["label"] for rule in lines] == [
        *(f"Row {row}" for row in range(1, 7)),
        *(f"Column {column}" for column in range(1, 7)),
    ]
    assert all(rule["items"] == ["ship"] and rule.get("meter") for rule in lines)


def test_binairo_reports_balance_three_in_a_row_and_duplicate_lines() -> None:
    puzzle = rules("binairo_1_8x8.txt", "binairo")
    meters = [rule for rule in puzzle if rule["kind"] == "count" and rule.get("meter")]
    windows = [rule for rule in puzzle if rule["kind"] == "count" and not rule.get("meter")]
    assert len(meters) == 16  # eight rows and eight columns, each balancing 4/4
    assert all(rule["allowed"] == [4] for rule in meters)
    assert len(windows) == 96  # six overlapping windows of three per line
    assert all(rule["allowed"] == [1, 2] for rule in windows)
    duplicates = of_kind("binairo_1_8x8.txt", "binairo", "lines")
    # Rows are compared with rows and columns with columns, never across.
    assert len(duplicates) == 2
    assert all(len(rule["lines"]) == 8 for rule in duplicates)


def test_calcudoku_states_reasons_without_drawing_over_its_cages() -> None:
    puzzle = rules("calcudoku_1_4x4.txt", "calcudoku")
    sums = [rule for rule in puzzle if rule["kind"] == "sum"]
    cages = [rule for rule in puzzle if rule["kind"] == "cage"]
    assert sums and all(rule["op"] in ("sum", "product") for rule in sums)
    # Subtraction, division and a single stated cell are not monotone: no meter.
    assert all(rule["op"] in ("-", "/", "exact") for rule in cages)
    # No rule meters at all: a badge sits where the cage clue is printed.
    assert all("meter" not in rule for rule in puzzle)
    # The labels carry the printed sign rather than the file's ASCII operator.
    assert any(rule["label"].endswith("÷") for rule in rules("calcudoku_3_6x6.txt", "calcudoku"))


def test_dominosa_counts_finished_pairs_only() -> None:
    (rule,) = rules("dominosa_1_5x6.txt", "dominosa")
    assert rule["kind"] == "pairs" and rule.get("meter")
    assert rule["total"] == len({group["pair"] for group in rule["groups"]})
    assert all(len(group["cells"]) == 2 for group in rule["groups"])
    # A pair is finished only when both cells hold the matching halves.
    assert {tuple(group["halves"]) for group in rule["groups"]} == {
        ("left", "right"),
        ("top", "bottom"),
    }


def test_futoshiki_marks_inequalities_and_strikes_candidates() -> None:
    (rule,) = rules("futoshiki_1_5x5.txt", "futoshiki")
    assert rule["kind"] == "inequality"
    (strike,) = feedback.strikes("futoshiki", example("futoshiki_1_5x5.txt").read_text())
    assert strike["kind"] == "inequality" and strike["pairs"] == rule["pairs"]


def test_hidato_hides_used_values_and_names_its_adjacency() -> None:
    (rule,) = rules("hidato_1_4x4.txt", "hidato")
    assert rule["kind"] == "sequence" and rule["adjacency"] == "king"
    (numbrix,) = rules("numbrix_1_4x4.txt", "hidato")
    assert numbrix["adjacency"] == "neighbors4"
    assert feedback.omit_used("hidato")
    assert not feedback.omit_used("sudoku")


def test_hitori_prints_its_numbers_and_marks_direct_conflicts() -> None:
    puzzle = rules("hitori_1_5x5.txt", "hitori")
    assert {rule["kind"] for rule in puzzle} == {"repeat", "adjacent"}
    assert all(rule["items"] == ["shaded"] for rule in puzzle if rule["kind"] == "repeat")
    values = feedback.values("hitori", example("hitori_1_5x5.txt").read_text())
    assert values["r1c1"].isdigit() and len(values) == 25


def test_kakurasu_weighs_each_line() -> None:
    puzzle = rules("kakurasu_1_4x4.txt", "kakurasu")
    assert [rule["weights"] for rule in puzzle] == [[1, 2, 3, 4]] * 8


def test_kakuro_sums_a_run_of_distinct_digits() -> None:
    runs = rules("kakuro_1_4x4.txt", "kakuro")
    assert runs and all(rule["unique"] and rule["op"] == "sum" for rule in runs)
    assert all(rule["target"] > 0 for rule in runs)


def test_magnets_counts_each_pole_and_marks_equal_neighbours() -> None:
    puzzle = rules("magnets_1_4x4.txt", "magnets")
    poles = [rule for rule in puzzle if rule["kind"] == "count"]
    assert {tuple(rule["items"]) for rule in poles} == {("plus",), ("minus",)}
    assert all(rule["allowed"] == [rule["target"]] for rule in poles)
    (adjacent,) = of_kind("magnets_1_4x4.txt", "magnets", "adjacent")
    assert adjacent["mark"] and adjacent["items"] == ["plus", "minus"]


def test_map_lists_neighbouring_cells_across_regions() -> None:
    (rule,) = rules("map_1_6x6.txt", "map")
    assert rule["kind"] == "distinct" and rule["mark"]
    puzzle = mapcolour.parse(example("map_1_6x6.txt").read_text())

    def at(cell: str) -> tuple[int, int]:
        return int(cell[1]) - 1, int(cell.split("c")[1]) - 1

    for first, second in rule["pairs"]:
        row, col = at(first)
        row2, col2 = at(second)
        assert puzzle.grid[row][col] != puzzle.grid[row2][col2]


def test_minesweeper_counts_its_window_and_its_total() -> None:
    puzzle = rules("minesweeper_1_8x8.txt", "minesweeper")
    windows = [rule for rule in puzzle if rule.get("meter")]
    totals = [rule for rule in puzzle if not rule.get("meter")]
    assert len(windows) == 47 and all(rule["items"] == ["mine"] for rule in windows)
    assert len(totals) == 1 and totals[0]["allowed"] == [4]


def test_mosaic_counts_black_cells_in_each_window() -> None:
    puzzle = rules("mosaic_1_5x5.txt", "mosaic")
    assert len(puzzle) == 18
    assert all(rule["kind"] == "count" and rule["items"] == ["black"] for rule in puzzle)


def test_pattern_reports_a_run_only_on_a_finished_line() -> None:
    puzzle = rules("pattern_1_4x4.txt", "pattern")
    assert all(rule["kind"] == "runs" for rule in puzzle)
    # Every rule names a whole line, so an unfinished line has no result at all.
    assert all(len(rule["cells"]) == 4 and rule["at"] for rule in puzzle)


def test_rectangles_counts_each_clue_area() -> None:
    puzzle = rules("rectangles_1_5x5.txt", "rectangles")
    assert all(rule["kind"] == "area" and rule["target"] >= 2 for rule in puzzle)
    assert all(rule["item"].startswith("r") and rule.get("meter") for rule in puzzle)


def test_slitherlink_counts_cell_edges_and_waits_at_points() -> None:
    puzzle = rules("slitherlink_1_5x5.txt", "slitherlink")
    cells = [rule for rule in puzzle if rule.get("meter")]
    points = [rule for rule in puzzle if not rule.get("meter")]
    assert len(cells) == 18 and all(len(rule["cells"]) == 4 for rule in cells)
    assert points and all(rule["overOnly"] and rule["allowed"] == [0, 2] for rule in points)


def test_starbattle_states_every_row_column_and_region_quota() -> None:
    puzzle = rules("starbattle_1_8x8.txt", "starbattle")
    quotas = [rule for rule in puzzle if rule["kind"] == "count"]
    touching = [rule for rule in puzzle if rule["kind"] == "adjacent"]
    assert len(quotas) == 8 + 8 + len({rule["label"] for rule in quotas[16:]})
    assert all(rule["items"] == ["star"] and rule["allowed"] == [2] for rule in quotas)
    # Touching pieces are a conflict in the pieces themselves, not an exclusion mark.
    (adjacent,) = touching
    assert adjacent["items"] == ["star"] and not adjacent.get("mark")


def test_sudoku_variants_export_their_own_clue_kinds() -> None:
    assert {rule["kind"] for rule in rules("arrow_1_4x4.txt", "sudoku")} == {"arrow"}
    assert {rule["kind"] for rule in rules("evenodd_1_4x4.txt", "sudoku")} == {"parity"}
    assert {rule["kind"] for rule in rules("killer_1_4x4.txt", "sudoku")} == {"sum"}
    assert {rule["kind"] for rule in rules("sandwich_1_4x4.txt", "sudoku")} == {"sandwich"}
    assert {rule["kind"] for rule in rules("skyscrapersudoku_1_4x4.txt", "sudoku")} == {
        "visibility"
    }
    # Plain Sudoku has no variant clue: the peer overlay is all it needs.
    assert rules("sudoku_1_4x4.txt", "sudoku") == []


def test_tents_counts_its_lines_and_marks_touching_tents() -> None:
    puzzle = rules("tents_1_8x8.txt", "tents")
    assert len([rule for rule in puzzle if rule["kind"] == "count"]) == 16
    (adjacent,) = [rule for rule in puzzle if rule["kind"] == "adjacent"]
    assert adjacent["mark"] and adjacent["items"] == ["tent"]


def test_thermometers_follow_the_bulb() -> None:
    puzzle = rules("thermometers_1_4x4.txt", "thermometers")
    assert puzzle and all(rule["kind"] == "order" and rule["cells"] for rule in puzzle)


def test_towers_waits_for_the_whole_line() -> None:
    puzzle = rules("towers_1_4x4.txt", "towers")
    assert puzzle and all(
        rule["kind"] == "visibility" and len(rule["cells"]) == 4 for rule in puzzle
    )


def test_undead_explains_what_a_mirror_shows() -> None:
    puzzle = rules("undead_1_4x4.txt", "undead")
    sights = [rule for rule in puzzle if rule["kind"] == "sight"]
    totals = [rule for rule in puzzle if rule["kind"] == "total"]
    assert sights and all(rule["seen"]["always"] == ["zombie"] for rule in sights)
    assert {tuple(rule["items"]) for rule in totals} == {("ghost",), ("vampire",), ("zombie",)}
    assert all(rule["whenFull"] for rule in totals)


def test_bridges_gives_each_island_a_meter_only() -> None:
    puzzle = rules("bridges_1_7x7.txt", "bridges")
    assert puzzle and all(rule["kind"] == "sum" and rule.get("meter") for rule in puzzle)
    # Crossing and over-total reasons come from the links board itself, not twice here.
    assert all(rule["warn"] is False for rule in puzzle)


def test_rooms_sudoku_suguru_and_logic_grid_declare_no_rules() -> None:
    for name, kind in (
        ("rooms_1_4x5.txt", "rooms"),
        ("sudoku_1_4x4.txt", "sudoku"),
        ("suguru_1_4x4.txt", "suguru"),
        ("logicgrid_1_3x3.txt", "logicgrid"),
    ):
        assert rules(name, kind) == [], name

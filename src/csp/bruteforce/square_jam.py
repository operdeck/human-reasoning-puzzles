"""Search square covers and colours directly, apart from the deduction engine."""

from ..coloured_shikaku import placement
from ..mapcolour import COLOURS
from ..rectangles import cell_name
from ..square_jam import NONE, parse


def solutions(text: str, limit: int = 2) -> list[dict[str, str]]:
    puzzle = parse(text)
    rows, cols = puzzle.rows, puzzle.cols
    owner: list[list[int]] = [[-1] * cols for _ in range(rows)]
    colours: list[str] = []
    letter_colour: dict[str, str] = {}
    starts: dict[str, str] = {}
    found: list[dict[str, str]] = []

    def fits(top: int, left: int, size: int, colour: str) -> bool:
        for r in range(top, top + size):
            for c in range(left, left + size):
                if puzzle.givens.get((r, c), colour) != colour:
                    return False
                letter = puzzle.letters.get((r, c))
                if letter and letter_colour.get(letter, colour) != colour:
                    return False
        for r in range(top - 1, top + size + 1):
            for c in range(left - 1, left + size + 1):
                inside = top <= r < top + size and left <= c < left + size
                beside = (top <= r < top + size) != (left <= c < left + size)
                if inside or not beside or not (0 <= r < rows and 0 <= c < cols):
                    continue
                if owner[r][c] >= 0 and colours[owner[r][c]] == colour:
                    return False
        return True

    def four_way(top: int, left: int, size: int) -> bool:
        for r in range(max(0, top - 1), min(rows - 1, top + size)):
            for c in range(max(0, left - 1), min(cols - 1, left + size)):
                ids = {owner[r][c], owner[r][c + 1], owner[r + 1][c], owner[r + 1][c + 1]}
                if -1 not in ids and len(ids) == 4:
                    return True
        return False

    def search(index: int) -> None:
        while index < rows * cols and owner[index // cols][index % cols] >= 0:
            index += 1
        if index == rows * cols:
            answer = {cell_name((r, c)): NONE for r in range(rows) for c in range(cols)}
            found.append(answer | starts)
            return
        top, left = divmod(index, cols)
        size = 0
        while (
            top + size < rows
            and left + size < cols
            and all(owner[top + i][left + size] < 0 for i in range(size + 1))
            and all(owner[top + size][left + i] < 0 for i in range(size + 1))
        ):
            size += 1
            for colour in COLOURS:
                if not fits(top, left, size, colour):
                    continue
                square = len(colours)
                colours.append(colour)
                for r in range(top, top + size):
                    for c in range(left, left + size):
                        owner[r][c] = square
                learned = {
                    letter
                    for (r, c), letter in puzzle.letters.items()
                    if owner[r][c] == square and letter not in letter_colour
                }
                for letter in learned:
                    letter_colour[letter] = colour
                if not four_way(top, left, size):
                    name = cell_name((top, left))
                    rect = (top, left, top + size - 1, left + size - 1)
                    starts[name] = placement(rect, colour)
                    search(index + 1)
                    del starts[name]
                for letter in learned:
                    del letter_colour[letter]
                for r in range(top, top + size):
                    for c in range(left, left + size):
                        owner[r][c] = -1
                colours.pop()
                if len(found) >= limit:
                    return

    if limit > 0:
        search(0)
    return found

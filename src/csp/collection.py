"""The order, numbers and sections of a set of puzzle files, shared by the booklet
and the web player's index.

A puzzle's category is the folder it sits in below the folder all the files have
in common, so `examples/japanese-food/food-murdoku-2.txt` is in "Japanese food".
Murdoku comes first, by category ("Demo" leads), then the other families. Within
a section files sort naturally, so `x-6x6` comes before `x-12x12`.
"""

import os
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path

FAMILY_LABELS = {
    "murdoku": "Murdoku",
    "sudoku": "Sudoku",
    "calcudoku": "Calcudoku",
    "futoshiki": "Futoshiki",
    "queens": "Queens",
    "suguru": "Suguru",
    "starbattle": "Star Battle",
    "binairo": "Binairo",
    "tango": "Tango",
    "tents": "Tents and Trees",
    "minesweeper": "Minesweeper",
    "akari": "Akari",
    "kakurasu": "Kakurasu",
    "battleships": "Battleships",
    "towers": "Towers",
    "mosaic": "Mosaic",
    "dominosa": "Dominosa",
    "rectangles": "Rectangles",
    "coloured-shikaku": "Coloured Shikaku",
    "square-jam": "Square Jam",
    "unique-marker": "Unique Marker",
    "magnets": "Magnets",
    "undead": "Undead",
    "pattern": "Pattern",
    "map": "Map",
    "kakuro": "Kakuro",
    "killer": "Killer Sudoku",
    "arrow": "Arrow Sudoku",
    "evenodd": "Even/Odd Sudoku",
    "sandwich": "Sandwich Sudoku",
    "skyscrapersudoku": "Skyscraper Sudoku",
    "hidato": "Hidato",
    "numbrix": "Numbrix",
    "thermometers": "Thermometers",
    "bridges": "Bridges",
    "hitori": "Hitori",
    "slitherlink": "Slitherlink",
    "rooms": "Rooms",
}
FIRST_CATEGORY = "demo"

# One card picture per family section: the README gallery shows it and the web
# index uses the same file as its section thumbnail, so the two cannot drift.
# `--export` copies the file from `docs/images` into the site and marks the
# section's first entry, which both the app and the prerendered pages use as the
# section's preview. Values are the files the README links to; a section without
# a card keeps the first puzzle's unsolved picture.
SECTION_PREVIEWS = {
    "Queens": "queens_3_7x7-solution.png",
    "Sudoku": "sudoku_16_4x4_kropki_consecutive_thermometers.png",
    "Star Battle": "starbattle_2_8x8-solution.png",
    "Battleships": "battleships_2_8x8_fleet-solution.png",
    "Tents and Trees": "tents_3_4x4-solution.png",
    "Akari": "akari_1_6x6-solution.png",
    "Towers": "towers_2_5x5-solution.png",
    "Mosaic": "mosaic_2_5x5-solution.png",
    "Dominosa": "dominosa_2_6x7-solution.png",
    "Rectangles": "rectangles_3_9x9-solution.png",
    "Coloured Shikaku": "coloured-shikaku_3_4x4-solution.png",
    "Square Jam": "square-jam_3_6x6-solution.png",
    "Unique Marker": "unique-marker_3_6x6-solution.png",
    "Magnets": "magnets_3_6x6-solution.png",
    "Undead": "undead_5_5x5-solution.png",
    "Pattern": "pattern_2_8x8-solution.png",
    "Map": "map_3_9x9-solution.png",
    "Thermometers": "thermometers_2_5x5-solution.png",
    "Kakuro": "kakuro_2_5x5-solution.png",
    "Hidato": "hidato_2_5x5-solution.png",
    "Killer Sudoku": "killer_2_6x6-solution.png",
    "Rooms": "rooms_2_5x7-solution.png",
    "Bridges": "bridges_2_7x7-solution.png",
    "Hitori": "hitori_1_5x5-solution.png",
    "Slitherlink": "slitherlink_1_5x5-solution.png",
}


@dataclass(frozen=True)
class Listed:
    """A puzzle file in its place: `number` counts from 1 over the whole set."""

    path: Path
    kind: str
    category: str | None
    number: int
    family_label: str | None = None

    @property
    def section(self) -> str:
        """The heading the puzzle is listed under."""
        family = self.family_label or FAMILY_LABELS.get(self.kind, self.kind.capitalize())
        return f"{family} \u00b7 {category_label(self.category)}" if self.category else family


def category_label(slug: str) -> str:
    """A folder name for reading: "japanese-food" becomes "Japanese food"."""
    words = " ".join(word for word in re.split(r"[-_ ]+", slug) if word)
    return words[:1].upper() + words[1:]


def _natural(text: str) -> list[tuple[int, str]]:
    return [(int(part), "") if part.isdigit() else (0, part) for part in re.split(r"(\d+)", text)]


def categories(paths: Iterable[Path]) -> dict[Path, str | None]:
    """Each file's category: its top folder below the files' common folder."""
    paths = list(paths)
    if not paths:
        return {}
    root = Path(os.path.commonpath([path.resolve().parent for path in paths]))
    out: dict[Path, str | None] = {}
    for path in paths:
        parts = path.resolve().parent.relative_to(root).parts
        out[path] = parts[0] if parts else None
    return out


def arrange(
    kinds: Mapping[Path, str], family_names: Mapping[Path, str] | None = None
) -> list[Listed]:
    """The files of `kinds` (path to family) in reading order, numbered."""
    found = categories(kinds)
    labels = {
        path: FAMILY_LABELS.get((family_names or {}).get(path, kind), FAMILY_LABELS.get(kind, kind))
        for path, kind in kinds.items()
    }

    def key(path: Path) -> tuple[object, ...]:
        kind, category = kinds[path], found[path]
        family = (kind != "murdoku", labels[path].casefold())
        place = (category is not None, category != FIRST_CATEGORY, category_label(category or ""))
        return (*family, *place, _natural(path.stem.casefold()), str(path))

    ordered = sorted(kinds, key=key)
    return [
        Listed(path, kinds[path], found[path], n, labels[path]) for n, path in enumerate(ordered, 1)
    ]

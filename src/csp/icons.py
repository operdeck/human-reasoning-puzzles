"""The icon registry: one place that says how every puzzle symbol looks.

Families refer to semantic names ("star", "queen", "tent", "mine", ...), never
to glyphs. Each `Icon` gives

- the drawing used on boards: either a small SVG drawing kept here (geometric
  icons, which take the given/solved colour through `currentColor`) or a
  picture vendored from Google's Noto Emoji (pictorial icons),
- a Unicode fallback for text output and the Word booklets, chosen from
  symbols that print in ordinary fonts rather than as emoji where possible,
- a label for legends and accessibility.

Murdoku objects use the same pictures: `CATALOGUE` maps the object names used
in puzzles (Dutch, plus English synonyms) to Noto Emoji code points. The
pictures are vendored under `assets/emoji` (see the NOTICE there and
scripts/vendor_emoji.py), so rendering never needs the network.
"""

import math
import re
from dataclasses import dataclass

from . import svg

NOTO_COMMIT = "e20cbc2bbec1926686be9f9bee7d1d2cfa1fea0e"

type Box = tuple[float, float, float, float]


@dataclass(frozen=True)
class Icon:
    name: str
    unicode: str
    label: str
    emoji: str | None = None  # code point(s) of a vendored Noto Emoji picture
    markup: str | None = None  # SVG drawing in `view` units
    view: Box = (0, 0, 100, 100)
    bounds: Box | None = None  # the visible part of `markup`, used by `draw(crop=True)`


def _star() -> str:
    points = []
    for k in range(10):
        radius = 47 if k % 2 == 0 else 19
        angle = math.pi * (k / 5 - 0.5)
        points.append(f"{50 + radius * math.cos(angle):.1f},{54 + radius * math.sin(angle):.1f}")
    return f'<polygon points="{" ".join(points)}" fill="currentColor"/>'


def _domino_half(turn: int) -> str:
    """The left half of an ivory domino (its partner on the right), turned `turn` degrees.

    Two halves placed side by side join into one domino: the open edge has no outline.
    """
    return (
        f'<g transform="rotate({turn} 50 50)">'
        '<path d="M100 8H26A18 18 0 0 0 8 26V74A18 18 0 0 0 26 92H100Z" fill="#f6efd9"/>'
        '<path d="M100 8H26A18 18 0 0 0 8 26V74A18 18 0 0 0 26 92H100" fill="none"'
        ' stroke="#6b5a3a" stroke-width="5" stroke-linejoin="round"/>'
        '<path d="M100 26V74" stroke="#6b5a3a" stroke-width="4" stroke-linecap="round"/></g>'
    )


def _magnet_pole(fill: str, rim: str, sign: str) -> str:
    """A rounded tile in a pole colour with a white sign on it."""
    return (
        f'<rect x="8" y="8" width="84" height="84" rx="16" fill="{fill}" stroke="{rim}"'
        f' stroke-width="5"/><g fill="#fff">{sign}</g>'
    )


MAGNET_PLUS = _magnet_pole(
    "#d8453f", "#8e2420", '<rect x="43" y="22" width="14" height="56"/>'
    '<rect x="22" y="43" width="56" height="14"/>'
)  # fmt: skip
MAGNET_MINUS = _magnet_pole("#3f6fd8", "#24428e", '<rect x="22" y="43" width="56" height="14"/>')
# A bead of red thermometer mercury with a small highlight.
MERCURY_DROP = (
    '<circle cx="50" cy="50" r="34" fill="#d6363e" stroke="#8c1f25" stroke-width="5"/>'
    '<circle cx="39" cy="38" r="9" fill="#f4a3a8"/>'
)
MAGNET_NEUTRAL = (
    '<rect x="8" y="8" width="84" height="84" rx="16" fill="#d4d4d4" stroke="#8a8a8a"'
    ' stroke-width="5"/><path d="M30 70L70 30" stroke="#8a8a8a" stroke-width="9"'
    ' stroke-linecap="round"/>'
)


def _mirror(slash: bool) -> str:
    """A pale glass tile with a silvered diagonal; `/` when `slash`, else `\\`."""
    bar = "M18 82L82 18" if slash else "M18 18L82 82"
    shine = "M26 88L88 26" if slash else "M12 26L74 88"
    return (
        '<rect x="6" y="6" width="88" height="88" rx="10" fill="#e8f2fa" stroke="#9db8cf"'
        ' stroke-width="4"/>'
        f'<path d="{bar}" stroke="#5f86ad" stroke-width="13" stroke-linecap="round"/>'
        f'<path d="{shine}" stroke="#fff" stroke-width="3" stroke-opacity="0.9"/>'
    )


def bridge(
    canvas: svg.Canvas,
    first: svg.Point,
    second: svg.Point,
    count: int,
    *,
    scale: float = 64,
    tint: svg.Colour = "#526b70",
) -> None:
    """Draw one or two separate timber decks, with rails and cross-planks."""
    if count not in (1, 2):
        return
    x1, y1 = first
    x2, y2 = second
    horizontal = y1 == y2
    length = abs(x2 - x1) if horizontal else abs(y2 - y1)
    deck = scale * 0.105
    offsets = (0.0,) if count == 1 else (-scale * 0.105, scale * 0.105)
    for offset in offsets:
        a = (x1, y1 + offset) if horizontal else (x1 + offset, y1)
        b = (x2, y2 + offset) if horizontal else (x2 + offset, y2)
        canvas.line((a, b), fill="#dce7e4", width=deck)
        for side in (-deck / 2, deck / 2):
            start = (a[0], a[1] + side) if horizontal else (a[0] + side, a[1])
            end = (b[0], b[1] + side) if horizontal else (b[0] + side, b[1])
            canvas.line((start, end), fill=tint, width=max(1, scale * 0.024))
        planks = max(1, round(length / (scale * 0.14)))
        for index in range(1, planks):
            fraction = index / planks
            x, y = a[0] + (b[0] - a[0]) * fraction, a[1] + (b[1] - a[1]) * fraction
            ends = (
                ((x, y - deck / 2), (x, y + deck / 2))
                if horizontal
                else ((x - deck / 2, y), (x + deck / 2, y))
            )
            canvas.line(ends, fill=tint, width=max(0.7, scale * 0.012))


def _bridge_icon(count: int) -> str:
    canvas = svg.Canvas(100, 100, background="none")
    bridge(canvas, (7, 50), (92, 50), count, scale=130)
    image = canvas.to_svg()
    return image[image.index(">") + 1 : image.rindex("</svg>")]


CROWN = (
    '<g fill="currentColor"><polygon points="20,75 10,25 33.3,50 50,12.5 66.7,50 90,25 80,75"/>'
    '<rect x="20" y="75" width="60" height="6"/><rect x="25" y="83.3" width="50" height="7.7"/>'
    '<circle cx="10" cy="25" r="5.6"/><circle cx="50" cy="12.5" r="5.6"/>'
    '<circle cx="90" cy="25" r="5.6"/></g>'
)
# A double bed seen from above, with two pillows and a shared bedspread.
DOUBLE_BED = (
    '<rect x="4" y="4" width="92" height="92" rx="7" fill="#9b7254" stroke="#59402f"'
    ' stroke-width="4"/>'
    '<rect x="10" y="10" width="80" height="20" rx="4" fill="#f5f0e5" stroke="#76624f"'
    ' stroke-width="2"/>'
    '<path d="M50 11V29" stroke="#b3a38e" stroke-width="2"/>'
    '<rect x="10" y="34" width="80" height="54" rx="5" fill="#b7c8d6" stroke="#64798b"'
    ' stroke-width="3"/>'
    '<path d="M50 36V86" stroke="#879aaa" stroke-width="2"/>'
    '<path d="M14 54H86M14 70H86" stroke="#d7e0e7" stroke-width="2"/>'
)
# A white bathrobe and a pair of house slippers, drawn as simple icons.
# A snowed-in inn to lie behind a board: the square y = 24..124 goes behind the
# board. The snowy roof with chimney, fairy lights and antlers rises above it, the
# timber walls run down the sides and a snowdrift lies along the bottom.
SNOWY_INN = (
    '<g fill="#eef2f5" stroke="#b7c4ce" stroke-width="0.6"><circle cx="84" cy="3" r="2.6"/>'
    '<circle cx="88.5" cy="1.8" r="1.7"/></g>'
    '<path d="M77 7H87V22H77Z" fill="#a4553f" stroke="#5d2c20" stroke-width="1"/>'
    '<path d="M75.5 5.5Q82 2.5 88.5 5.5V8.5H75.5Z" fill="#fff"'
    ' stroke="#a9bccb" stroke-width="0.8"/>'
    '<g fill="none" stroke="#7a4a26" stroke-width="1.8" stroke-linecap="round">'
    '<path d="M48 13Q40 11 38 2M42 9.5Q37 10 34 6M39.5 6Q42 4 42 1"/>'
    '<path d="M52 13Q60 11 62 2M58 9.5Q63 10 66 6M60.5 6Q58 4 58 1"/></g>'
    '<path d="M0.8 28H99.2V124H0.8Z" fill="#dcb98f" stroke="#7a4a26" stroke-width="1"/>'
    '<path d="M1 44H99M1 60H99M1 76H99M1 92H99M1 108H99" stroke="#b78b5c" stroke-width="0.8"/>'
    '<path d="M0 31Q-1 28 2 26L16 13Q18 11.5 21 11.5H79Q82 11.5 84 13L98 26Q101 28 100 31Z"'
    ' fill="#f9fcfe" stroke="#9fb6c6" stroke-width="1" stroke-linejoin="round"/>'
    '<path d="M15 17Q26 22 38 17.5T62 17.5T85 17" fill="none" stroke="#3d5a45" stroke-width="0.8"/>'
    '<g stroke="#5a4a3a" stroke-width="0.3"><circle cx="20" cy="19.3" r="1.5" fill="#d9403a"/>'
    '<circle cx="29" cy="20" r="1.5" fill="#f4c23c"/>'
    '<circle cx="38" cy="17.7" r="1.5" fill="#3f9a5a"/>'
    '<circle cx="62" cy="17.7" r="1.5" fill="#f4c23c"/>'
    '<circle cx="71" cy="19.3" r="1.5" fill="#d9403a"/>'
    '<circle cx="80" cy="18.3" r="1.5" fill="#3f9a5a"/></g>'
    '<circle cx="50" cy="14" r="3" fill="#d9403a" stroke="#7d1d1a" stroke-width="0.8"/>'
    '<circle cx="49" cy="13" r="0.8" fill="#fff"/>'
    '<path d="M0 124V116Q8 111 18 115Q34 118 50 115Q66 118 82 115Q92 111 100 116V124Z"'
    ' fill="#f9fcfe" stroke="#9fb6c6" stroke-width="1"/>'
)
# A tortoiseshell cat to lie behind a board: the square y = 22..122 goes behind
# the board; ears and eyes peek over its top edge and the front paws below it.
TORTIE_CAT = (
    '<g fill="#2a1f1a" stroke="#1c1512" stroke-width="1.5" stroke-linejoin="round">'
    '<path d="M8 36L14 2Q15 0 17 2L38 14H62L83 2Q85 0 86 2L92 36Z"/>'
    '<path d="M4 44Q4 16 22 11Q50 4 78 11Q96 16 96 44V122H4Z"/>'
    "</g>"
    '<path d="M16 17L17 6L31 14Z" fill="#c98466"/>'
    '<path d="M84 17L83 6L69 14Z" fill="#a8664a"/>'
    '<path d="M20 15l-1 -6M25 15l2 -5M80 15l1 -6M75 15l-2 -5"'
    ' stroke="#e8c9a8" stroke-width="0.8" stroke-linecap="round"/>'
    '<g fill="#b86f38">'
    '<path d="M46 7Q50 5 55 7Q58 20 54 34H47Q43 20 46 7Z"/>'
    '<path d="M4 58Q12 52 14 62Q10 74 4 76Z" opacity="0.85"/>'
    '<path d="M96 84Q88 80 87 92Q90 104 96 106Z" opacity="0.85"/>'
    '<path d="M4 102Q10 98 14 106L12 122H4Z" opacity="0.85"/>'
    '<path d="M62 116Q74 110 86 116L86 122H60Z" opacity="0.85"/>'
    "</g>"
    '<path d="M27 18Q34 14 41 18" fill="none" stroke="#14100d" stroke-width="1.6"'
    ' stroke-linecap="round"/>'
    '<path d="M28 18.5Q34 16 40 18.5" fill="none" stroke="#7a8a3a" stroke-width="0.8"/>'
    '<path d="M59 18Q66 12 73 18Q66 22 59 18Z" fill="#b5c84a" stroke="#14100d"'
    ' stroke-width="1"/>'
    '<ellipse cx="66" cy="18" rx="1.1" ry="2.6" fill="#14100d"/>'
    '<circle cx="67.1" cy="16.6" r="0.7" fill="#ffffff"/>'
    '<g stroke="#1c1512" stroke-width="1.5">'
    '<ellipse cx="30" cy="121" rx="10" ry="5.5" fill="#2a1f1a"/>'
    '<ellipse cx="70" cy="121" rx="10" ry="5.5" fill="#3a2a20"/>'
    "</g>"
    '<path d="M66 118Q70 116 75 119" fill="none" stroke="#b86f38" stroke-width="2"/>'
    '<path d="M27 123v3M33 123v3M67 123v3M73 123v3" stroke="#14100d" stroke-width="1"/>'
)
# A lacquered ramen bowl: the board is the broth, chopsticks and steam rise above it.
RAMEN_BOWL = (
    '<g fill="none" stroke="#b9c2c8" stroke-width="2.5" stroke-linecap="round">'
    '<path d="M22 21Q17 15 22 10T22 0"/><path d="M36 21Q31 15 36 10T36 1"/>'
    '<path d="M50 21Q45 15 50 10T50 2"/>'
    "</g>"
    '<path d="M0 26H100V96Q100 122 50 122Q0 122 0 96Z" fill="#b8322a" stroke="#5c1712"'
    ' stroke-width="1.5"/>'
    '<path d="M0 104Q50 112 100 104M0 110Q50 118 100 110" fill="none" stroke="#f1d9a0"'
    ' stroke-width="1.5"/>'
    '<rect x="0" y="22" width="100" height="8" rx="4" fill="#2b1b17"/>'
    '<rect x="3" y="24" width="94" height="5" rx="2.5" fill="#f2d49b"/>'
    '<path d="M8 26.5h14M30 26q4 -2 8 0t8 0M66 26.5h10" stroke="#f7e7c4" stroke-width="1"/>'
    '<circle cx="85" cy="26.5" r="2" fill="#fff" stroke="#e46a8a" stroke-width="0.8"/>'
    '<g stroke-linecap="round"><path d="M58 29L97 1" stroke="#7a4a26" stroke-width="3"/>'
    '<path d="M64 30L100 6" stroke="#9a6236" stroke-width="3"/></g>'
)
# An egg-shaped virtual-pet toy: the board is its screen, the shell and key ring
# rise above it and three buttons sit below it.
TAMAGOTCHI = (
    '<circle cx="50" cy="4" r="3.5" fill="none" stroke="#9aa3ab" stroke-width="2"/>'
    '<path d="M50 8C80 8 100 26 100 56V100Q100 122 50 122Q0 122 0 100V56C0 26 20 8 50 8Z"'
    ' fill="#8e6cc9" stroke="#4b3378" stroke-width="1.5"/>'
    '<g fill="#b9a1e6"><circle cx="30" cy="16" r="2.5"/><circle cx="44" cy="13" r="2"/>'
    '<circle cx="62" cy="14" r="2.5"/><circle cx="74" cy="19" r="2"/>'
    '<circle cx="4" cy="60" r="1.8"/><circle cx="96" cy="74" r="1.8"/>'
    '<circle cx="4" cy="92" r="1.8"/><circle cx="96" cy="44" r="1.8"/></g>'
    '<g fill="#f6c945" stroke="#7a5b12" stroke-width="1">'
    '<circle cx="34" cy="118.5" r="2.6"/><circle cx="50" cy="119.3" r="2.6"/>'
    '<circle cx="66" cy="118.5" r="2.6"/></g>'
)
# A Vietnamese conical hat (non la) to lie behind a board: the tip rises above it,
# with the brim and woven ribs visible around the board's edges.
NON_LA = (
    '<path d="M50 1C43 20 20 62 1 98Q50 116 99 98C80 62 57 20 50 1Z"'
    ' fill="#ead39a" stroke="#8a6a32"'
    ' stroke-width="1.5" stroke-linejoin="round"/>'
    '<g fill="none" stroke="#b8975a" stroke-width="1">'
    '<path d="M50 1L14 90M50 1L34 93M50 1V95M50 1L66 93M50 1L86 90"/>'
    '<path d="M42 16Q50 18 58 16M33 34Q50 38 67 34M23 56Q50 61 77 56M13 80Q50 87 87 80"/>'
    "</g>"
    '<path d="M37 23Q50 27 63 23L66 29Q50 33 34 29Z" fill="#b28a4b"'
    ' stroke="#8a6a32" stroke-width="1"/>'
    '<path d="M1 98Q50 116 99 98Q50 110 1 98Z" fill="#c9ad6c"/>'
)
# A fried spring roll on a lettuce leaf, drawn because no emoji shows one.
LOEMPIA = (
    '<path d="M10 74Q22 50 52 56Q84 60 90 80Q60 94 28 90Q12 86 10 74Z" fill="#7cc35a"'
    ' stroke="#3f7a2c" stroke-width="3" stroke-linejoin="round"/>'
    '<g transform="rotate(-24 50 60)">'
    '<rect x="14" y="44" width="72" height="28" rx="14" fill="#e3a23e" stroke="#7a4a14"'
    ' stroke-width="4"/>'
    '<path d="M30 46Q26 58 30 70M46 45Q42 58 46 71M62 45Q58 58 62 71M76 47Q72 58 76 69"'
    ' fill="none" stroke="#b86e1c" stroke-width="3" stroke-linecap="round"/>'
    '<path d="M22 52Q40 48 70 50" fill="none" stroke="#f6d48a" stroke-width="3"'
    ' stroke-linecap="round"/>'
    "</g>"
)
# A tunnel seen from above: two camouflaged holes joined by a passage underground.
TUNNEL = (
    '<rect x="4" y="22" width="192" height="56" rx="26" fill="#b98a55" stroke="#6b4a26"'
    ' stroke-width="3"/>'
    '<path d="M50 50H150" fill="none" stroke="#5a3d1e" stroke-width="5"'
    ' stroke-dasharray="10 8" stroke-linecap="round"/>'
    '<g fill="#5f9e3c" stroke="#2f5e1c" stroke-width="1.5">'
    '<ellipse cx="22" cy="32" rx="10" ry="5" transform="rotate(-30 22 32)"/>'
    '<ellipse cx="74" cy="68" rx="10" ry="5" transform="rotate(25 74 68)"/>'
    '<ellipse cx="126" cy="32" rx="10" ry="5" transform="rotate(-25 126 32)"/>'
    '<ellipse cx="178" cy="68" rx="10" ry="5" transform="rotate(30 178 68)"/>'
    "</g>"
    '<g fill="#2b1d10" stroke="#6b4a26" stroke-width="3">'
    '<rect x="26" y="33" width="34" height="34" rx="4"/>'
    '<rect x="140" y="33" width="34" height="34" rx="4"/>'
    "</g>"
)
BATHROBE = (
    '<path d="M31 12L15 25L22 40L29 36V87H71V36L78 40L85 25L69 12L60 23H40Z"'
    ' fill="#ffffff" stroke="#5a6670" stroke-width="4" stroke-linejoin="round"/>'
    '<path d="M40 23L50 40L60 23M50 40V86M35 55H65" fill="none" stroke="#5a6670"'
    ' stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>'
    '<path d="M43 40L50 47L57 40" fill="#f2f2f2" stroke="#5a6670" stroke-width="2"/>'
)
SLIPPERS = (
    '<g stroke="#594936" stroke-width="4" stroke-linejoin="round">'
    '<path d="M18 18Q38 11 43 32L47 77Q48 88 38 90L21 88Q12 86 13 76Z" fill="#e6bb65"/>'
    '<path d="M57 18Q77 11 82 32L86 77Q87 88 77 90L60 88Q51 86 52 76Z" fill="#e6bb65"/>'
    "</g>"
    '<path d="M20 53Q31 43 42 53M59 53Q70 43 81 53" fill="none" stroke="#fff4cf"'
    ' stroke-width="5" stroke-linecap="round"/>'
)
# One unwashed hiking sock: ribbed cuff, brown and green stains and a hole.
# Drawn instead of the clean Noto socks so the drying-room joke reads; two
# single sock cells together look like a pair on the line.
DIRTY_SOCKS = (
    '<g stroke="#3d372c" stroke-width="4" stroke-linejoin="round">'
    '<path d="M26 10H50V58L68 68Q80 74 78 85Q76 96 64 94L36 90Q26 89 26 80Z" fill="#d9d1be"/>'
    "</g>"
    '<g stroke="#aaa08a" stroke-width="2.2">'
    '<path d="M29 17H47M29 24H47"/>'
    "</g>"
    '<ellipse cx="38" cy="48" rx="8" ry="10" fill="#8a6a3a" opacity="0.75"/>'
    '<path d="M30 70Q42 62 54 72Q46 82 34 80Z" fill="#6f7a45" opacity="0.8"/>'
    '<ellipse cx="44" cy="31" rx="3.6" ry="4.6" fill="#3d372c"/>'
    '<g fill="none" stroke="#7c8452" stroke-width="2.8" stroke-linecap="round">'
    '<path d="M60 10Q65 4 70 10"/><path d="M68 18Q73 12 78 18"/>'
    "</g>"
)
# A snow-capped massif with a glacier snout, drawn as a backdrop: the summit
# and snowfield show in the strip around the board, the rock body stays behind it.
SNOW_MOUNTAIN = (
    '<rect width="100" height="100" fill="#dcebf5"/>'
    '<path d="M0 100 L0 55 L16 34 L34 52 L50 8 L66 52 L84 34 L100 55 L100 100 Z"'
    ' fill="#f4f9fc" stroke="#b9cfdd" stroke-width="1"/>'
    '<path d="M20 100 L30 68 L40 78 L50 34 L60 78 L70 68 L80 100 Z"'
    ' fill="#9aa9b7" opacity="0.55"/>'
    '<path d="M50 8 L60 42 L54 39 L50 52 L46 39 L40 42 Z" fill="#ffffff"'
    ' stroke="#c8d8e4" stroke-width="1"/>'
    '<path d="M22 0 L32 12 L40 3 L50 15 L60 3 L68 12 L78 0 Z" fill="#ffffff"'
    ' stroke="#b9cfdd" stroke-width="1" stroke-linejoin="round"/>'
    '<g fill="none" stroke="#8fc0dc" stroke-width="1.4">'
    '<path d="M2 62 L10 58"/><path d="M90 58 L98 62"/>'
    '<path d="M8 96 Q24 88 42 94"/><path d="M58 94 Q76 88 92 96"/>'
    '<path d="M30 86 L34 78"/><path d="M70 86 L66 78"/>'
    "</g>"
)
# Mount Fuji over the sea, drawn as a backdrop for the Japan series: the rising
# sun and the snow-capped summit cross the top strip, the shoulders run down the
# sides and waves fill the bottom strip; the massif itself stays behind the board.
FUJI = (
    '<rect width="100" height="100" fill="#e7f0f6"/>'
    '<circle cx="30" cy="4" r="7" fill="#d9534f"/>'
    '<path d="M0 100 L4 80 Q26 22 50 2 Q74 22 96 80 L100 100 Z"'
    ' fill="#93a7ba" stroke="#7890a5" stroke-width="1"/>'
    '<path d="M50 2 Q44 14 40 25 L45 22 L48 28 L50 21 L52 28 L55 22 L60 25'
    ' Q56 14 50 2 Z" fill="#ffffff" stroke="#c9d8e3" stroke-width="1"/>'
    '<path d="M0 74 L6 62 L11 76 Z" fill="#ffffff" opacity="0.75"/>'
    '<path d="M100 74 L94 62 L89 76 Z" fill="#ffffff" opacity="0.75"/>'
    '<rect y="93" width="100" height="7" fill="#8fc3dd"/>'
    '<g fill="none" stroke="#ffffff" stroke-width="1.3" stroke-linecap="round">'
    '<path d="M0 96 Q8 93 16 96 T32 96"/><path d="M40 96 Q48 93 56 96 T72 96"/>'
    '<path d="M78 96 Q86 93 94 96 T110 96"/>'
    "</g>"
)

# A mattress on the floor seen from above: ticking, two seams and a pillow.
MATTRESS = (
    '<rect x="6" y="10" width="88" height="80" rx="8" fill="#e8e2d2"'
    ' stroke="#8a7f6a" stroke-width="3"/>'
    '<path d="M6 38H94M6 62H94" stroke="#c9bda4" stroke-width="3"/>'
    '<rect x="14" y="18" width="34" height="18" rx="6" fill="#f7f3e8"'
    ' stroke="#8a7f6a" stroke-width="2"/>'
)
# A steel gear locker: vents, a handle and a kick plate.
LOCKER = (
    '<rect x="18" y="8" width="64" height="84" rx="4" fill="#9fb0bd"'
    ' stroke="#47535d" stroke-width="3"/>'
    '<g stroke="#6c7d8a" stroke-width="2">'
    '<path d="M28 20H72M28 28H72M28 36H72"/>'
    "</g>"
    '<rect x="62" y="46" width="5" height="14" rx="2" fill="#47535d"/>'
    '<rect x="24" y="76" width="52" height="8" rx="2" fill="#6c7d8a"/>'
)
# A wooden shelf with book spines, for a hut reading corner.
BOOKSHELF = (
    '<rect x="8" y="8" width="84" height="84" rx="3" fill="#a9743f"'
    ' stroke="#5a3b1e" stroke-width="3"/>'
    '<rect x="14" y="14" width="72" height="30" fill="#e8dcc3"/>'
    '<rect x="14" y="50" width="72" height="30" fill="#e8dcc3"/>'
    '<g stroke="#5a3b1e" stroke-width="1">'
    '<rect x="18" y="18" width="6" height="22" fill="#b84a3c"/>'
    '<rect x="25" y="20" width="5" height="20" fill="#3f6f8f"/>'
    '<rect x="31" y="17" width="7" height="23" fill="#d9a441"/>'
    '<rect x="39" y="21" width="5" height="19" fill="#5c7a4a"/>'
    '<rect x="45" y="18" width="6" height="22" fill="#7a4a6a"/>'
    '<rect x="52" y="22" width="5" height="18" fill="#b84a3c"/>'
    '<rect x="58" y="19" width="6" height="21" fill="#3f6f8f"/>'
    '<rect x="65" y="21" width="5" height="19" fill="#d9a441"/>'
    '<rect x="71" y="18" width="6" height="22" fill="#5c7a4a"/>'
    '<rect x="18" y="54" width="6" height="22" fill="#3f6f8f"/>'
    '<rect x="25" y="56" width="5" height="20" fill="#d9a441"/>'
    '<rect x="31" y="53" width="7" height="23" fill="#b84a3c"/>'
    '<rect x="39" y="55" width="5" height="21" fill="#7a4a6a"/>'
    '<rect x="45" y="54" width="6" height="22" fill="#5c7a4a"/>'
    '<rect x="52" y="57" width="5" height="19" fill="#3f6f8f"/>'
    '<rect x="58" y="54" width="6" height="22" fill="#b84a3c"/>'
    '<rect x="65" y="56" width="5" height="20" fill="#d9a441"/>'
    '<rect x="71" y="54" width="6" height="22" fill="#7a4a6a"/>'
    "</g>"
    '<path d="M8 46H92" stroke="#5a3b1e" stroke-width="3"/>'
)
ROUND_TABLE = (
    '<circle cx="50" cy="50" r="40" fill="#c98d52" stroke="#6b4423" stroke-width="4"/>'
    '<circle cx="50" cy="50" r="30" fill="none" stroke="#a9743f" stroke-width="2"/>'
    '<path d="M22 50H78M50 22V78" stroke="#a9743f" stroke-width="2" opacity="0.6"/>'
)
TONGUE = "#e86a7e"
STAIRCASE = (
    '<path d="M12 84h19V66h19V48h19V30h19V12" fill="none" stroke="currentColor"'
    ' stroke-width="11" stroke-linejoin="round"/>'
    '<path d="M12 84h76" fill="none" stroke="currentColor" stroke-width="6"/>'
)
COUNTER = (
    '<path d="M8 29h84v19H8z" fill="#8b5a37" stroke="#4c3524" stroke-width="4"/>'
    '<path d="M15 48h70v38H15z" fill="#b98552" stroke="#4c3524" stroke-width="4"/>'
    '<path d="M26 57h48v21H26z" fill="#e4c391" stroke="#785333" stroke-width="3"/>'
)
TABLE = (
    '<rect x="13" y="15" width="74" height="70" rx="7" fill="#8b5a37" stroke="#4c3524"'
    ' stroke-width="5"/>'
    '<rect x="22" y="24" width="56" height="52" rx="3" fill="#e4c391" stroke="#785333"'
    ' stroke-width="3"/>'
    '<path d="M26 50h48M50 28v44" stroke="#a87949" stroke-width="2"/>'
)
# A sushi bar: a noren curtain over a wooden counter with sushi on a board.
SUSHI_BAR = (
    '<path d="M6 8h88v14H6z" fill="#2c4a7a" stroke="#1c3358" stroke-width="2"/>'
    '<path d="M24 8v14M42 8v14M60 8v14M78 8v14" stroke="#1c3358" stroke-width="2"/>'
    '<circle cx="50" cy="15" r="4" fill="#f4f1e7"/>'
    '<rect x="6" y="56" width="88" height="11" rx="3" fill="#d7a15a" stroke="#6b4423"'
    ' stroke-width="3"/>'
    '<rect x="12" y="67" width="76" height="27" rx="3" fill="#b97a3f" stroke="#6b4423"'
    ' stroke-width="3"/>'
    '<path d="M22 67v27M34 67v27M46 67v27M58 67v27M70 67v27M82 67v27" stroke="#8f5a2d"'
    ' stroke-width="2"/>'
    '<rect x="20" y="44" width="60" height="12" rx="3" fill="#efd6a4" stroke="#8a5b2f"'
    ' stroke-width="2"/>'
    '<g stroke="#8a5b2f" stroke-width="1.5">'
    '<ellipse cx="34" cy="44" rx="10" ry="4.5" fill="#fff"/>'
    '<path d="M24 44Q34 36 44 44Z" fill="#ef8a5a"/>'
    '<ellipse cx="55" cy="44" rx="10" ry="4.5" fill="#fff"/>'
    '<path d="M45 44Q55 36 65 44Z" fill="#e26d4e"/>'
    "</g>"
    '<circle cx="74" cy="44" r="5" fill="#2f3b4c"/>'
    '<circle cx="74" cy="44" r="2" fill="#f4f1e7"/>'
)
ELEVATOR = (
    '<rect x="12" y="7" width="76" height="86" rx="6" fill="#c6d0d5" stroke="#43545d"'
    ' stroke-width="5"/>'
    '<rect x="21" y="16" width="58" height="68" rx="3" fill="#f2f5f5" stroke="#65777f"'
    ' stroke-width="3"/>'
    '<path d="M50 17v66M44 50h2m8 0h2" stroke="#65777f" stroke-width="3"/>'
)
# A dog has pointed, upright ears; a puppy a rounder head, floppy ears and a tongue.
DOG = (
    '<g fill="currentColor"><polygon points="42,34 30,8 19,40"/>'
    '<polygon points="58,34 70,8 81,40"/>'
    '<ellipse cx="50" cy="56" rx="26" ry="25"/></g>'
    '<ellipse cx="50" cy="70" rx="14" ry="10" fill="#fff"/>'
    '<ellipse cx="50" cy="65" rx="6" ry="4" fill="currentColor"/>'
    '<g fill="#fff"><circle cx="38" cy="50" r="4.5"/><circle cx="62" cy="50" r="4.5"/></g>'
    '<g fill="currentColor"><circle cx="38" cy="50" r="2.25"/>'
    '<circle cx="62" cy="50" r="2.25"/></g>'
)
PUPPY = (
    '<g fill="currentColor"><ellipse cx="20" cy="45" rx="10" ry="21"/>'
    '<ellipse cx="80" cy="45" rx="10" ry="21"/><circle cx="50" cy="52" r="27"/></g>'
    '<ellipse cx="50" cy="70" rx="15" ry="11" fill="#fff"/>'
    f'<ellipse cx="50" cy="82" rx="5" ry="7.5" fill="{TONGUE}"/>'
    '<ellipse cx="50" cy="66" rx="5.5" ry="4" fill="currentColor"/>'
    '<g fill="#fff"><circle cx="37" cy="46" r="5"/><circle cx="63" cy="46" r="5"/></g>'
    '<g fill="currentColor"><circle cx="37" cy="46" r="2.5"/><circle cx="63" cy="46" r="2.5"/></g>'
)
# A tatami mat with its dark cloth edges, seen from above.
TATAMI = (
    '<rect x="6" y="4" width="88" height="92" rx="3" fill="#d6cf8f" stroke="#8a8450"'
    ' stroke-width="2"/>'
    '<g stroke="#bdb571" stroke-width="1.5">'
    + "".join(f'<line x1="18" y1="{y}" x2="82" y2="{y}"/>' for y in range(12, 92, 8))
    + "</g>"
    '<g fill="#2f3b4c"><rect x="6" y="4" width="10" height="92"/>'
    '<rect x="84" y="4" width="10" height="92"/></g>'
)
# A round Japanese plate with an indigo rim and two pieces of nigiri.
PLATE = (
    '<circle cx="50" cy="52" r="44" fill="#f6f1e7" stroke="#2c4a7a" stroke-width="4"/>'
    '<circle cx="50" cy="52" r="35" fill="none" stroke="#2c4a7a" stroke-width="2"'
    ' stroke-dasharray="5 4"/>'
    '<g fill="#fff" stroke="#a0a0a0" stroke-width="1.5">'
    '<rect x="28" y="34" width="20" height="36" rx="9"/>'
    '<rect x="52" y="34" width="20" height="36" rx="9"/></g>'
    '<g fill="#f08a5d"><rect x="30" y="31" width="16" height="34" rx="7"/>'
    '<rect x="54" y="31" width="16" height="34" rx="7"/></g>'
    '<g stroke="#fde3d5" stroke-width="2">'
    '<path d="M32 42L44 38M32 52L44 48M56 42L68 38M56 52L68 48"/></g>'
)
# A zaisu: the legless Japanese floor chair, with a red cushion.
ZAISU = (
    '<ellipse cx="54" cy="90" rx="38" ry="5" fill="#000" opacity="0.15"/>'
    '<path d="M16 14Q22 10 30 14L36 80H22Z" fill="#8b5a2b"/>'
    '<rect x="20" y="70" width="70" height="16" rx="4" fill="#8b5a2b"/>'
    '<rect x="34" y="58" width="56" height="15" rx="7" fill="#c0392b"/>'
    '<path d="M21 22Q25 19 29 22L32 58H25Z" fill="#c0392b"/>'
)
# Savanna trees: the flat-topped acacia and the thick-trunked baobab.
ACACIA = (
    '<ellipse cx="50" cy="94" rx="22" ry="3.5" fill="#000" opacity="0.15"/>'
    '<path d="M50 94L50 56L34 38M50 62L68 38" stroke="#6b4a2b" stroke-width="6" fill="none"'
    ' stroke-linecap="round" stroke-linejoin="round"/>'
    '<ellipse cx="50" cy="32" rx="45" ry="13" fill="#5f8a22"/>'
    '<ellipse cx="50" cy="26" rx="36" ry="9" fill="#7fa83a"/>'
)
BAOBAB = (
    '<ellipse cx="50" cy="94" rx="22" ry="3.5" fill="#000" opacity="0.15"/>'
    '<path d="M40 40L26 20M50 38V12M60 40L76 20" stroke="#9b7653" stroke-width="7"'
    ' stroke-linecap="round"/>'
    '<path d="M34 94Q28 62 38 36H62Q72 62 66 94Z" fill="#a9825c"/>'
    '<path d="M44 46Q42 70 44 90" stroke="#8a6644" stroke-width="2.5" fill="none"/>'
    '<g fill="#6b8e23"><circle cx="24" cy="18" r="10"/><circle cx="50" cy="11" r="10"/>'
    '<circle cx="78" cy="18" r="10"/></g>'
)
# A waterfall between two grey cliffs, falling into a pool.
WATERFALL = (
    '<rect x="6" y="8" width="32" height="84" rx="6" fill="#8d8f93"/>'
    '<rect x="62" y="8" width="32" height="84" rx="6" fill="#7b7d81"/>'
    '<rect x="36" y="6" width="28" height="80" fill="#5dade2"/>'
    '<g stroke="#d6eaf8" stroke-width="3"><path d="M42 10V82M50 10V82M58 10V82"/></g>'
    '<ellipse cx="50" cy="88" rx="34" ry="8" fill="#aed6f1"/>'
)


# A bonsai: a squat pot, a curved trunk and layered, asymmetric canopy pads.
BONSAI = (
    '<ellipse cx="50" cy="94" rx="26" ry="4" fill="#000" opacity="0.12"/>'
    '<path d="M32 78H68L63 92H37Z" fill="#b96a45" stroke="#7d4429" stroke-width="2"/>'
    '<rect x="28" y="72" width="44" height="8" rx="2" fill="#cf8057" stroke="#7d4429"'
    ' stroke-width="2"/>'
    '<path d="M38 72Q40 67 45 67H55Q60 67 62 72Z" fill="#5a3a22"/>'
    '<path d="M50 72C48 60 52 54 48 44C45 36 35 34 28 28" fill="none" stroke="#5b3a25"'
    ' stroke-width="7" stroke-linecap="round"/>'
    '<path d="M48 52C57 49 61 44 68 40" fill="none" stroke="#5b3a25" stroke-width="5"'
    ' stroke-linecap="round"/>'
    '<path d="M44 42C38 40 35 36 32 31" fill="none" stroke="#5b3a25" stroke-width="4"'
    ' stroke-linecap="round"/>'
    '<g fill="#3f7d3a" stroke="#2b5a28" stroke-width="2">'
    '<ellipse cx="28" cy="26" rx="17" ry="10"/>'
    '<ellipse cx="50" cy="20" rx="20" ry="11"/>'
    '<ellipse cx="70" cy="28" rx="18" ry="10"/>'
    '<ellipse cx="54" cy="36" rx="15" ry="9" fill="#4f9448"/>'
    "</g>"
    '<g fill="#6cae5a">'
    '<ellipse cx="46" cy="15" rx="11" ry="4"/>'
    '<ellipse cx="25" cy="22" rx="8" ry="3"/>'
    '<ellipse cx="67" cy="24" rx="9" ry="3"/>'
    "</g>"
)
# A train bench seen from above: a faint red cushion split into seats, a backrest
# along one long side and an armrest at each end.
TRAIN_BENCH = (
    '<g stroke="#a65a52" stroke-width="2.5" stroke-linejoin="round">'
    '<rect x="4" y="30" width="92" height="54" rx="8" fill="#f2c4be"/>'
    '<rect x="4" y="8" width="92" height="22" rx="6" fill="#dd9a92"/>'
    '<rect x="4" y="8" width="10" height="76" rx="4" fill="#dd9a92"/>'
    '<rect x="86" y="8" width="10" height="76" rx="4" fill="#dd9a92"/>'
    '<path d="M38 34V80M62 34V80" fill="none" stroke="#c4786f" stroke-width="2"/>'
    "</g>"
)
# A modern locomotive control panel, viewed from above, with a display and buttons.
CONTROL_PANEL = (
    '<rect x="7" y="12" width="86" height="76" rx="8" fill="#697783" stroke="#303b44"'
    ' stroke-width="3"/>'
    '<rect x="13" y="18" width="74" height="64" rx="5" fill="#d7dde2" stroke="#56636d"'
    ' stroke-width="2"/>'
    '<rect x="20" y="25" width="36" height="20" rx="2" fill="#263d4b"/>'
    '<path d="M24 39L31 34L37 37L44 29L52 31" fill="none" stroke="#67c6b4" stroke-width="2"/>'
    '<g stroke="#47545d" stroke-width="1"><circle cx="66" cy="30" r="4" fill="#d9574f"/>'
    '<circle cx="77" cy="30" r="4" fill="#e3b94f"/><circle cx="66" cy="41" r="4"'
    ' fill="#69a86d"/><circle cx="77" cy="41" r="4" fill="#6b9ac2"/></g>'
    '<g stroke="#8a3434" stroke-width="1"><circle cx="26" cy="61" r="5" fill="#e35b51"/>'
    '<circle cx="42" cy="61" r="5" fill="#e5b84c"/></g>'
    '<g stroke="#45654b" stroke-width="1"><circle cx="58" cy="61" r="5" fill="#74ad77"/>'
    '<circle cx="74" cy="61" r="5" fill="#78a4ca"/></g>'
    '<g fill="none" stroke="#46535c" stroke-width="2"><circle cx="34" cy="75" r="4"/>'
    '<circle cx="66" cy="75" r="4"/></g>'
)
# A small round wooden stool with no back.
STOOL = (
    '<ellipse cx="50" cy="86" rx="28" ry="6" fill="#000" opacity="0.16"/>'
    '<g fill="#80552f" stroke="#57391f" stroke-width="3" stroke-linejoin="round">'
    '<path d="M31 49L20 83L29 86L42 53Z"/><path d="M61 50L72 84L81 81L70 47Z"/>'
    '<path d="M45 57L46 91L55 91L54 57Z"/></g>'
    '<circle cx="50" cy="43" r="34" fill="#bd8954" stroke="#654426" stroke-width="4"/>'
    '<circle cx="50" cy="43" r="26" fill="#d9ad78" stroke="#94653d" stroke-width="2"/>'
    '<path d="M35 43H65M50 28V58" fill="none" stroke="#c79560" stroke-width="2"/>'
)
# A simple platform bench with visible slats and a low back, typical for railway stations.
PLATFORM_BENCH = (
    '<g fill="#cfaa75" stroke="#6f4a2d" stroke-width="2" stroke-linecap="round">'
    '<path d="M12 34H88V40H12Z"/>'
    '<path d="M10 52H90V60H10Z"/>'
    '<path d="M10 70H90V78H10Z"/>'
    '<path d="M14 18H86V30H14Z"/>'
    '<path d="M18 78V92M82 78V92M35 78V92M65 78V92" fill="none"/>'
    "</g>"
    '<g fill="none" stroke="#7c5638" stroke-width="2">'
    '<line x1="20" y1="18" x2="20" y2="78"/>'
    '<line x1="80" y1="18" x2="80" y2="78"/>'
    "</g>"
)
# A wooden sauna bench: pine slats running along the length, a thick front edge,
# two plain wooden legs and a stretcher. No back, arms or cushion: a sauna bench
# is bare wood, so nothing lies on it.
SAUNA_BENCH = (
    '<rect x="4" y="6" width="92" height="20" rx="4" fill="#dda868" stroke="#4e2f10"'
    ' stroke-width="2.5"/>'
    '<path d="M6 11.5H94M6 16.5H94M6 21.5H94" stroke="#8a5a26" stroke-width="2.2"/>'
    '<rect x="4" y="26" width="92" height="8" rx="2" fill="#b8823f" stroke="#4e2f10"'
    ' stroke-width="2.5"/>'
    '<g fill="#7d4a1c" stroke="#4e2f10" stroke-width="2.5">'
    '<rect x="14" y="34" width="14" height="14" rx="2"/>'
    '<rect x="72" y="34" width="14" height="14" rx="2"/>'
    "</g>"
    '<rect x="26" y="40" width="48" height="5" rx="2" fill="#a9712f" stroke="#4e2f10"'
    ' stroke-width="1.8"/>'
)
# One square of railway track seen from above, running left to right: it tiles into a line.
RAILS = (
    '<rect width="100" height="100" fill="#b9b2a5"/>'
    '<g fill="#7a5a3c" stroke="#5b3f27" stroke-width="1.5">'
    '<rect x="6" y="14" width="14" height="72" rx="2"/>'
    '<rect x="43" y="14" width="14" height="72" rx="2"/>'
    '<rect x="80" y="14" width="14" height="72" rx="2"/></g>'
    '<g fill="#8d9399" stroke="#4d5359" stroke-width="1.5">'
    '<rect x="-1" y="26" width="102" height="8"/>'
    '<rect x="-1" y="66" width="102" height="8"/></g>'
)
# A wooden gangplank seen from above, bridging the gap from top to bottom.
GANGPLANK = (
    '<g stroke="#6f4a2d" stroke-width="2">'
    '<rect x="22" y="0" width="56" height="100" fill="#d2a46a"/>'
    '<path d="M40.7 0V100M59.3 0V100" fill="none"/>'
    '<path d="M22 22H78M22 50H78M22 78H78" fill="none" stroke="#8a6040" stroke-width="3"/>'
    '<path d="M18 0V100M82 0V100" fill="none" stroke="#5b3f27" stroke-width="4"/></g>'
)
# A wooden park bench on cast-iron legs, wider than it is tall.
BENCH = (
    '<g stroke="#3d3d3d" stroke-width="4" stroke-linecap="round" fill="none">'
    '<path d="M14 4V52M86 4V52M8 52L14 34M92 52L86 34"/></g>'
    '<g fill="#b07a43" stroke="#7a5230" stroke-width="1.5">'
    '<rect x="6" y="5" width="88" height="8" rx="2"/>'
    '<rect x="6" y="16" width="88" height="8" rx="2"/>'
    '<rect x="3" y="30" width="94" height="10" rx="2"/></g>'
)
# A museum gallery bench: an upholstered seat on short wooden legs, without a back or arms.
MUSEUM_BENCH = (
    '<g fill="#6b4a2f" stroke="#4a3220" stroke-width="1.5">'
    '<rect x="10" y="24" width="7" height="20" rx="1.5"/>'
    '<rect x="83" y="24" width="7" height="20" rx="1.5"/>'
    '<rect x="5" y="20" width="90" height="7" rx="2"/></g>'
    '<rect x="4" y="6" width="92" height="16" rx="6" fill="#8e2f3a" stroke="#5e1c24" '
    'stroke-width="1.5"/>'
    '<path d="M27 9V19M50 9V19M73 9V19" stroke="#6f2430" stroke-width="1.5"/>'
    '<path d="M10 10H90" stroke="#b55a64" stroke-width="2" stroke-linecap="round"/>'
)
CORPSE = (
    '<g fill="#d7d7d7" stroke="#2d2d2d" stroke-width="2.2" '
    'stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M28 84L34 54C40 33 57 28 68 39L78 54L75 90H32Z"/>'
    '<path d="M42 28L50 16L59 28L57 41H44Z" fill="#d6b88d"/>'
    '<circle cx="58" cy="27" r="11" fill="#d7d7d7"/>'
    '<path d="M40 47C48 57 57 60 66 58" fill="none" stroke="#232323" stroke-width="3"/>'
    '<path d="M36 57L47 68M50 61L61 74" fill="none" stroke="#7b1d1d" stroke-width="4"/>'
    '<path d="M62 52L70 56M65 60L74 64M51 77L58 85" fill="none" stroke="#7b1d1d" stroke-width="3"/>'
    '<path d="M26 82L32 74L38 83" fill="none" stroke="#7b1d1d" stroke-width="3"/>'
    "</g>"
)
INFO_BOARD = (
    '<g fill="#d9c79a" stroke="#5a3e2a" stroke-width="2.5" '
    'stroke-linecap="round" stroke-linejoin="round">'
    '<rect x="18" y="18" width="64" height="58" rx="4"/>'
    '<path d="M24 30H76M24 42H76M24 54H64" fill="none" stroke="#5a3e2a" stroke-width="2"/>'
    '<path d="M30 22V12H70V22" fill="none"/>'
    '<g fill="#c2a46d"><rect x="30" y="66" width="8" height="18"/>'
    '<rect x="62" y="66" width="8" height="18"/></g>'
    '<g fill="#4d4d4d"><rect x="40" y="24" width="20" height="12"/>'
    '<rect x="36" y="42" width="28" height="8"/></g>'
    '<g fill="none" stroke="#5a3e2a" stroke-width="2"><path d="M20 82H80"/></g>'
    "</g>"
)
# A patterned rug and a stone well, drawn here because Noto Emoji has neither.
CARPET = (
    '<rect x="10" y="10" width="101" height="101" rx="10" fill="#9c3a2d"/>'
    '<rect x="12.5" y="12.5" width="96" height="96" rx="7.5" fill="none" stroke="#4f2d2b"'
    ' stroke-width="5"/>'
    '<rect x="17.5" y="17.5" width="86" height="86" fill="none" stroke="#e7be59" stroke-width="5"/>'
    '<polygon points="60.5,36.5 84.5,60.5 60.5,84.5 36.5,60.5" fill="#e7be59" stroke="#4f2d2b"/>'
    '<circle cx="60.5" cy="60.5" r="8.5" fill="#9c3a2d"/>'
)
WELL = (
    '<ellipse cx="60.5" cy="85.5" rx="48" ry="23" fill="#898b84" stroke="#373937"'
    ' stroke-width="5"/>'
    '<ellipse cx="60.5" cy="85.5" rx="25" ry="7" fill="#2d4146" stroke="#373937"'
    ' stroke-width="3"/>'
    '<g fill="#6f4830" stroke="#373937" stroke-width="2">'
    '<rect x="31" y="16" width="9" height="64"/><rect x="81" y="16" width="9" height="64"/>'
    '<rect x="26" y="21" width="69" height="9"/></g>'
    '<line x1="60.5" y1="31" x2="60.5" y2="92.5" stroke="#e1cf9b" stroke-width="3"/>'
)
# A portable radio: an aerial, a speaker grille and two knobs.
RADIO = (
    '<line x1="70" y1="34" x2="92" y2="8" stroke="#4a3f33" stroke-width="5"'
    ' stroke-linecap="round"/>'
    '<rect x="8" y="34" width="84" height="54" rx="6" fill="#cbb99f" stroke="#4a3f33"'
    ' stroke-width="4"/>'
    '<rect x="15" y="42" width="40" height="38" rx="3" fill="#f6f1e6" stroke="#4a3f33"'
    ' stroke-width="2"/>'
    '<g stroke="#4a3f33" stroke-width="3" stroke-linecap="round">'
    '<line x1="21" y1="50" x2="49" y2="50"/><line x1="21" y1="61" x2="49" y2="61"/>'
    '<line x1="21" y1="72" x2="49" y2="72"/></g>'
    '<circle cx="70" cy="55" r="11" fill="#f6f1e6" stroke="#4a3f33" stroke-width="3"/>'
    '<line x1="70" y1="55" x2="77" y2="48" stroke="#4a3f33" stroke-width="3"/>'
    '<circle cx="76" cy="79" r="5" fill="#4a3f33"/>'
)
# A bowl of pepernoten: brown spiced sweets heaped on a small ceramic bowl.
PEPERNOTEN = (
    '<path d="M14 58Q14 94 50 94Q86 94 86 58Z" fill="#e3e9ed" stroke="#6b7a86"'
    ' stroke-width="3"/>'
    '<path d="M24 70Q26 84 42 87" fill="none" stroke="#f7fafb" stroke-width="3"'
    ' stroke-linecap="round"/>'
    '<ellipse cx="50" cy="58" rx="36" ry="9" fill="#f4f8fa" stroke="#6b7a86"'
    ' stroke-width="3"/>'
    '<g fill="#a9713c" stroke="#6d4520" stroke-width="2">'
    '<circle cx="30" cy="48" r="9"/><circle cx="50" cy="42" r="10"/>'
    '<circle cx="69" cy="49" r="9"/><circle cx="40" cy="56" r="8"/>'
    '<circle cx="60" cy="57" r="8"/><circle cx="50" cy="53" r="7"/></g>'
    '<g fill="#c98f54">'
    '<circle cx="27" cy="45" r="2.6"/><circle cx="47" cy="38" r="2.8"/>'
    '<circle cx="66" cy="46" r="2.6"/><circle cx="37" cy="53" r="2.2"/>'
    '<circle cx="57" cy="54" r="2.2"/></g>'
)
# A punch bowl: a red bowl with a gold rim, a ladle and a small foot.
PUNCH_BOWL = (
    '<path d="M12 52h76c0 22-16 36-38 36S12 74 12 52Z" fill="#b83232" stroke="#5e1f1f"'
    ' stroke-width="4"/>'
    '<ellipse cx="50" cy="52" rx="38" ry="10" fill="#e04b4b" stroke="#5e1f1f"'
    ' stroke-width="3"/>'
    '<path d="M18 48h64" stroke="#c9a227" stroke-width="4" stroke-linecap="round"/>'
    '<path d="M58 38c8-14 20-18 26-10" fill="none" stroke="#c9a227" stroke-width="4"'
    ' stroke-linecap="round"/>'
    '<circle cx="86" cy="27" r="6" fill="#c9a227"/>'
    '<path d="M30 88h40" stroke="#5e1f1f" stroke-width="5" stroke-linecap="round"/>'
)
# A wooden keg of mulled wine: staves, two iron hoops, a tap and one red drip.
MULLED_WINE_KEG = (
    '<path d="M24 14h52c10 22 10 50 0 72H24c-10-22-10-50 0-72Z" fill="#a8692f" stroke="#4a2c14"'
    ' stroke-width="4"/>'
    '<path d="M38 14c-5 24-5 48 0 72M50 14v72M62 14c5 24 5 48 0 72" fill="none" stroke="#6f421b"'
    ' stroke-width="2.5"/>'
    '<path d="M19 30h62M19 70h62" stroke="#4d5258" stroke-width="7"/>'
    '<ellipse cx="50" cy="14" rx="26" ry="5" fill="#c98a4b" stroke="#4a2c14" stroke-width="3"/>'
    '<path d="M50 46v12M43 46h14" stroke="#c9a227" stroke-width="6" stroke-linecap="round"/>'
    '<path d="M50 62c-5 7-5 11 0 11s5-4 0-11Z" fill="#b0182b"/>'
)
# A crumpled white bed sheet with two eye holes: whoever stands on it wears it.
BED_SHEET = (
    '<path d="M14 88C16 50 26 16 50 16s34 34 36 72c-6 5-10-6-17-3s-10 7-19 3-12-6-19-2-11 6-17 2Z"'
    ' fill="#fbfbf7" stroke="#6a6f78" stroke-width="4" stroke-linejoin="round"/>'
    '<g fill="none" stroke="#b9bec8" stroke-width="3" stroke-linecap="round">'
    '<path d="M33 54c-4 10-5 18-6 27M50 60v22M67 54c4 10 5 18 6 27"/></g>'
    '<g fill="#33363c"><ellipse cx="41" cy="40" rx="5" ry="7"/>'
    '<ellipse cx="59" cy="40" rx="5" ry="7"/></g>'
)
# A wooden rocking chair seen from the side.
ROCKING_CHAIR = (
    '<g fill="none" stroke="#7a4a22" stroke-width="7" stroke-linecap="round"'
    ' stroke-linejoin="round">'
    '<path d="M24 10l10 46h42"/><path d="M34 56l-6 28M74 56l6 28"/><path d="M30 38h40v18"/>'
    '<path d="M10 78c22 16 58 16 80 0" stroke="#5a3416"/></g>'
    '<path d="M34 52h42v9H36Z" fill="#b83232" stroke="#5e1f1f" stroke-width="3"/>'
)
# A bound bale of hay.
HAY_BALE = (
    '<rect x="10" y="28" width="80" height="52" rx="8" fill="#e3b94a" stroke="#7d5a14"'
    ' stroke-width="4"/>'
    '<g stroke="#b98a22" stroke-width="3" stroke-linecap="round">'
    '<path d="M18 40h14M42 38h18M72 42h12M20 54h20M50 52h16M74 58h10M18 68h16M44 68h20M72 70h10"/>'
    '<path d="M14 28l-6-9M30 28l3-11M52 28l-4-10M70 28l5-11M86 30l7-8" stroke="#d1a233"/></g>'
    '<path d="M32 28v52M68 28v52" stroke="#a03a2a" stroke-width="5"/>'
)
# A puddle of melted ice with two drops falling into it.
PUDDLE = (
    '<path d="M8 70c0-12 16-12 24-17s24-7 34-1 26 5 26 17-20 19-44 19S8 82 8 70Z" fill="#5fb0dd"'
    ' stroke="#25638c" stroke-width="4"/>'
    '<path d="M26 70c8-7 20-8 28-7M60 77c8 0 14-2 18-5" fill="none" stroke="#dff2fc"'
    ' stroke-width="4" stroke-linecap="round"/>'
    '<g fill="#5fb0dd" stroke="#25638c" stroke-width="3">'
    '<path d="M38 14c-8 12-9 20 0 20s8-8 0-20Z"/><path d="M62 24c-6 9-7 15 0 15s6-6 0-15Z"/></g>'
)
# A throne cut from ice.
ICE_THRONE = (
    '<path d="M22 90V30l10 10 6-28 12 16 12-16 6 28 10-10v60H66V72H34v18Z" fill="#a9dcf2"'
    ' stroke="#2f6f94" stroke-width="4" stroke-linejoin="round"/>'
    '<path d="M34 56h32v16H34Z" fill="#e4f6fd" stroke="#2f6f94" stroke-width="3"/>'
    '<path d="M42 32l-3 14M58 32l3 14M28 50v26M72 50v26" stroke="#f4fcff" stroke-width="4"'
    ' stroke-linecap="round"/>'
)
# An iron fire basket on three legs with a wood fire in it.
FIRE_BASKET = (
    '<path d="M50 6c4 14 22 20 20 40H30c-2-14 8-16 8-28 6 4 8 8 8 12 4-6 6-14 4-24Z"'
    ' fill="#f28c28" stroke="#a8431a" stroke-width="3" stroke-linejoin="round"/>'
    '<path d="M50 28c2 7 10 10 9 18H41c0-7 8-9 9-18Z" fill="#ffd65a"/>'
    '<path d="M20 46h60l-9 28H29Z" fill="none" stroke="#33363c" stroke-width="5"'
    ' stroke-linejoin="round"/>'
    '<path d="M35 46l3 28M50 46v28M65 46l-3 28M25 60h50M31 74l-7 18M69 74l7 18M50 74v18"'
    ' stroke="#33363c" stroke-width="5" stroke-linecap="round"/>'
)
# A firework rocket on its stick, the fuse already lit.
FIREWORK_ROCKET = (
    '<path d="M50 56v38" stroke="#a8692f" stroke-width="5" stroke-linecap="round"/>'
    '<rect x="37" y="28" width="26" height="42" rx="3" fill="#c8322f" stroke="#5e1f1f"'
    ' stroke-width="4"/>'
    '<path d="M37 44l26-10M37 58l26-10" stroke="#ffd65a" stroke-width="5"/>'
    '<path d="M32 30L50 6l18 24Z" fill="#2c5fa8" stroke="#1c3558" stroke-width="4"'
    ' stroke-linejoin="round"/>'
    '<path d="M60 70c8 2 4 10 12 10" fill="none" stroke="#33363c" stroke-width="3"/>'
    '<path d="M76 72l3 6 6 1-5 4 1 7-5-4-6 3 2-6-4-5h6Z" fill="#ffb52e"/>'
)
# A round wall clock, stopped at midnight: a cream face, a gold ring and two hands.
WALL_CLOCK = (
    '<circle cx="50" cy="54" r="34" fill="#f7f1e3" stroke="#4a3f33" stroke-width="5"/>'
    '<circle cx="50" cy="54" r="27" fill="none" stroke="#c9a227" stroke-width="2"/>'
    '<g stroke="#4a3f33" stroke-linecap="round">'
    '<line x1="50" y1="54" x2="50" y2="36" stroke-width="4"/>'
    '<line x1="50" y1="54" x2="50" y2="28" stroke-width="3"/>'
    "</g>"
    '<circle cx="50" cy="54" r="4" fill="#c9a227"/>'
    '<path d="M50 20v6M50 82v6M16 54h6M78 54h6" stroke="#4a3f33" stroke-width="3"'
    ' stroke-linecap="round"/>'
)
# Five small brown pellets: the reindeer droppings the guests track inside.
REINDEER_DROPPINGS = (
    '<g stroke="#3f2a1a" stroke-width="2.5">'
    '<ellipse cx="30" cy="68" rx="8" ry="6" fill="#6b4423"/>'
    '<ellipse cx="48" cy="70" rx="9" ry="6.5" fill="#7d4f28"/>'
    '<ellipse cx="64" cy="60" rx="8.5" ry="6" fill="#6b4423"/>'
    '<ellipse cx="38" cy="52" rx="9" ry="6.5" fill="#8b5a2b"/>'
    '<ellipse cx="55" cy="44" rx="8" ry="6" fill="#7d4f28"/>'
    "</g>"
    '<g fill="#a9743f" opacity="0.8">'
    '<ellipse cx="27" cy="66" rx="2.5" ry="1.5"/>'
    '<ellipse cx="45" cy="68" rx="2.5" ry="1.5"/>'
    '<ellipse cx="61" cy="58" rx="2.5" ry="1.5"/>'
    '<ellipse cx="35" cy="50" rx="2.5" ry="1.5"/>'
    '<ellipse cx="52" cy="42" rx="2.5" ry="1.5"/>'
    "</g>"
)

# A claw hammer, for a room with tools.
HAMMER = (
    '<rect x="44" y="26" width="13" height="66" rx="5" fill="#a9773f" stroke="#4f3a24"'
    ' stroke-width="3"/>'
    '<path d="M14 22h50a10 10 0 0 1 0 20H42L14 40z" fill="#9aa3ab" stroke="#3f464c"'
    ' stroke-width="4"/>'
    '<path d="M64 20l22 4v20l-22 4z" fill="#7d868e" stroke="#3f464c" stroke-width="4"/>'
)
# An ornamental onion (allium): a purple ball of florets on a long stem.
ALLIUM = (
    '<path d="M50 60V96" stroke="#4c8c3a" stroke-width="5" stroke-linecap="round"/>'
    '<path d="M50 92Q30 84 24 66Q40 72 50 86Z" fill="#6aa84f"/>'
    '<circle cx="50" cy="36" r="27" fill="#7d3c98"/>'
    '<g fill="#c39bd3">'
    + "".join(
        f'<circle cx="{50 + r * math.cos(a):.1f}" cy="{36 + r * math.sin(a):.1f}" r="3.6"/>'
        for r, n, turn in ((0, 1, 0), (9, 6, 0.3), (18, 11, 0.6))
        for a in (turn + 2 * math.pi * k / n for k in range(n))
    )
    + "</g>"
)
# A katana at rest: a long blade with a bright edge, a small oval guard and a
# wrapped hilt with red lacing. Hanzo steel, and no blood on it.
KATANA = (
    '<path d="M38 64C56 48 74 30 90 14L94 20C78 36 60 54 42 70Z" fill="#dfe6ee"'
    ' stroke="#8b98a6" stroke-width="2" stroke-linejoin="round"/>'
    '<path d="M40 62C57 46 75 28 90 14L89 25C74 40 57 57 42 68Z" fill="#ffffff"'
    ' opacity="0.75"/>'
    '<ellipse cx="36" cy="72" rx="12" ry="4.5" fill="#3a4048" stroke="#20242a"'
    ' stroke-width="2" transform="rotate(-42 36 72)"/>'
    '<path d="M33 76L14 92" stroke="#20242a" stroke-width="10" stroke-linecap="round"/>'
    '<path d="M30 79L11 95" stroke="#c0392b" stroke-width="3" stroke-dasharray="5 5"/>'
)
# The yellow jumpsuit: sleeves, a zip down the front and a black racing stripe
# down each side.
JUMPSUIT = (
    '<path d="M36 10L18 24L26 42L33 37V90H67V37L74 42L82 24L64 10L50 24Z"'
    ' fill="#f5c542" stroke="#a8862a" stroke-width="3" stroke-linejoin="round"/>'
    '<path d="M33 37V90M67 37V90" stroke="#2b2b2b" stroke-width="6"/>'
    '<path d="M50 24V90" stroke="#a8862a" stroke-width="2"/>'
    '<path d="M40 10L50 26L60 10" fill="none" stroke="#a8862a" stroke-width="2.5"'
    ' stroke-linejoin="round"/>'
    '<circle cx="50" cy="40" r="3" fill="#a8862a"/>'
)
# The yellow van from the side: a long bonnet, a dark window band, a black
# stripe along the flank and two wheels.
VAN = (
    '<path d="M6 40H48L62 22H80L92 40V72H6Z" fill="#f5c542" stroke="#a8862a"'
    ' stroke-width="3" stroke-linejoin="round"/>'
    '<path d="M52 26H78L86 38H52Z" fill="#9dc4d8" stroke="#a8862a" stroke-width="2"/>'
    '<path d="M6 54H92" stroke="#2b2b2b" stroke-width="5"/>'
    '<circle cx="26" cy="74" r="10" fill="#2b2b2b"/>'
    '<circle cx="26" cy="74" r="4" fill="#cfcfcf"/>'
    '<circle cx="72" cy="74" r="10" fill="#2b2b2b"/>'
    '<circle cx="72" cy="74" r="4" fill="#cfcfcf"/>'
)
# A neon sign over the street: kanji-like glyphs glowing in a dark frame.
NEON_SIGN = (
    '<rect x="26" y="4" width="48" height="92" rx="7" fill="#1b222c" stroke="#0e131a"'
    ' stroke-width="3"/>'
    '<g fill="none" stroke="#ff5fa2" stroke-width="5" stroke-linecap="round">'
    '<path d="M37 22H63M50 22V44M37 44H63M38 44V66H62V44"/>'
    "</g>"
    '<g fill="none" stroke="#6fe3ff" stroke-width="4" stroke-linecap="round">'
    '<path d="M38 74H62M50 74V88"/>'
    "</g>"
    '<g fill="none" stroke="#ffd166" stroke-width="3" opacity="0.85">'
    '<path d="M26 4v92M74 4v92"/>'
    "</g>"
)
# A hanging signboard: a warm white panel with kanji-like strokes in a red frame,
# the shop signs that hang over a Tokyo street.
SIGNBOARD = (
    '<rect x="30" y="8" width="40" height="80" rx="4" fill="#f3ead6" stroke="#8d2b1f"'
    ' stroke-width="5"/>'
    '<g fill="none" stroke="#8d2b1f" stroke-width="5" stroke-linecap="round">'
    '<path d="M40 24H60M50 24V40M40 40H60M41 40V58H59V40"/>'
    '<path d="M40 68H60M50 68V80"/>'
    "</g>"
    '<path d="M50 8V0" stroke="#4c4c4c" stroke-width="3"/>'
)
LINE = 'fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round"'

FILL = 'fill="currentColor"'
SHAPES = {
    "wall": f'<rect width="100" height="100" {FILL}/>',
    "filled": f'<rect x="14" y="14" width="72" height="72" rx="4" {FILL}/>',
    "square_black": f'<rect x="6" y="6" width="88" height="88" rx="14" {FILL}/>',
    "square_white": '<rect x="6" y="6" width="88" height="88" rx="14" fill="#fff"'
    ' stroke="currentColor" stroke-width="8"/>',
    "water": f'<path d="M14 50q9-12 18 0t18 0t18 0t18 0" {LINE} stroke-width="7"/>',
    "ship_single": f'<circle cx="50" cy="50" r="36" {FILL}/>',
    "ship_middle": f'<rect x="14" y="14" width="72" height="72" {FILL}/>',
    "ship_north": f'<path d="M14 86V50a36 36 0 0 1 72 0v36z" {FILL}/>',
    "ship_south": f'<path d="M14 14v36a36 36 0 0 0 72 0V14z" {FILL}/>',
    "ship_west": f'<path d="M86 14H50a36 36 0 0 0 0 72h36z" {FILL}/>',
    "ship_east": f'<path d="M14 14h36a36 36 0 0 1 0 72H14z" {FILL}/>',
    "disc_black": f'<circle cx="50" cy="50" r="34" {FILL}/>',
    "disc_white": '<circle cx="50" cy="50" r="31" fill="#fff" stroke="currentColor"'
    ' stroke-width="6"/>',
    "equal": f'<g {FILL}><rect x="24" y="33" width="52" height="10"/>'
    '<rect x="24" y="57" width="52" height="10"/></g>',
    "different": f'<path d="M28 28L72 72M72 28L28 72" {LINE} stroke-width="10"/>',
    "less": f'<polyline points="68,14 32,50 68,86" {LINE} stroke-width="13"/>',
    "dot_white": '<circle cx="50" cy="50" r="42" fill="#fff" stroke="currentColor"'
    ' stroke-width="10"/>',
    "dot_black": f'<circle cx="50" cy="50" r="47" {FILL}/>',
    "check": f'<polyline points="18,52 40,74 82,28" {LINE} stroke-width="12"/>',
    "cross": f'<path d="M24 24L76 76M76 24L24 76" {LINE} stroke-width="12"/>',
    # A castle tower with battlements and a doorway; used for Towers edge clues.
    "tower": f'<path {FILL} fill-rule="evenodd" d="M22 94V22h12v14h10V22h12v14h10V22h12v72z'
    'M44 94V74a6 6 0 0 1 12 0v20z"/>',
}

# name, Unicode fallback, label, and either a vendored emoji or the drawing.
BEANIE_PORTRAIT = (
    '<path d="M17 94c2-15 15-24 33-24s31 9 33 24" fill="#34526d"/>'
    '<ellipse cx="50" cy="55" rx="26" ry="31" fill="#edb982"/>'
    '<path d="M24 49c-2-26 8-38 26-38s28 12 26 38H24Z" fill="#277b84"/>'
    '<circle cx="50" cy="12" r="8" fill="#277b84"/>'
    '<rect x="21" y="38" width="58" height="14" rx="5" fill="#19545f"/>'
    '<path d="M32 42v6m12-6v6m12-6v6m12-6v6" stroke="#55a3a6" stroke-width="2"/>'
    '<path d="M34 57l10-2m12 0l10 2" stroke="#82644d" stroke-width="3" stroke-linecap="round"/>'
    '<g fill="#322a27"><circle cx="40" cy="62" r="2.5"/><circle cx="60" cy="62" r="2.5"/></g>'
    '<path d="M37 73c6 4 20 4 26 0" fill="none" stroke="#fff1df" stroke-width="5"'
    ' stroke-linecap="round"/>'
)

CLIMBING_HELMET_PORTRAIT = (
    '<path d="M14 94c4-16 17-24 36-24s32 8 36 24" fill="#38745e"/>'
    '<ellipse cx="50" cy="55" rx="27" ry="32" fill="#d89c67"/>'
    '<path d="M23 45l5 23 10 14m39-37-5 23-10 14" fill="none" stroke="#343641"'
    ' stroke-width="5" stroke-linecap="round"/>'
    '<path d="M26 64c8 2 12 5 24 5s16-3 24-5c0 14-9 24-24 24S26 78 26 64Z"'
    ' fill="#5a382b"/>'
    '<path d="M17 44C17 24 30 10 50 10s33 14 33 34c-19 6-47 6-66 0Z" fill="#d63131"/>'
    '<path d="M30 28l7-5m13-4h5m8 4l7 5" stroke="#782029" stroke-width="4"'
    ' stroke-linecap="round"/>'
    '<path d="M16 43c22 5 46 5 68 0" fill="none" stroke="#a51f29" stroke-width="7"'
    ' stroke-linecap="round"/>'
    '<g fill="#322a27"><circle cx="40" cy="57" r="2.5"/><circle cx="60" cy="57" r="2.5"/></g>'
    '<path d="M44 76q6 4 12 0" fill="none" stroke="#f4c18c" stroke-width="3"'
    ' stroke-linecap="round"/>'
)

SINTERKLAAS_PORTRAIT = (
    '<path d="M14 96c4-18 18-27 36-27s32 9 36 27" fill="#b83232"/>'
    '<ellipse cx="50" cy="58" rx="27" ry="31" fill="#f0c9a0"/>'
    '<path d="M24 50c-2-26 8-40 26-40s28 14 26 40H24Z" fill="#b83232"/>'
    '<path d="M50 8l6 11 12 2-9 9 2 12-11-6-11 6 2-12-9-9 12-2Z" fill="#c9a227"/>'
    '<path d="M27 66c4 22 42 22 46 0" fill="#f7f3ea"/>'
    '<path d="M38 56l8-2m8 0l8 2" stroke="#6b4423" stroke-width="3" stroke-linecap="round"/>'
    '<g fill="#322a27"><circle cx="40" cy="60" r="2.5"/><circle cx="60" cy="60" r="2.5"/></g>'
    '<path d="M44 82c4 3 8 3 12 0" fill="none" stroke="#c98a6a" stroke-width="3"'
    ' stroke-linecap="round"/>'
    '<path d="M12 96h76" stroke="#c9a227" stroke-width="4" stroke-linecap="round"/>'
)

REGISTRY: dict[str, Icon] = {
    icon.name: icon
    for icon in (
        Icon("star", "\u2605", "star", markup=_star()),
        Icon("bridge_single", "─", "single bridge", markup=_bridge_icon(1)),
        Icon("bridge_double", "═", "double bridge", markup=_bridge_icon(2)),
        Icon("queen", "\u265b", "queen", markup=CROWN),
        Icon("dog", "\U0001f415", "dog", markup=DOG),
        Icon("puppy", "\U0001f436", "puppy", markup=PUPPY),
        Icon("tent", "\u25b2", "tent", emoji="26fa"),
        Icon("tree", "\u2663", "tree", emoji="1f332"),
        Icon("bonsai", "\u2663", "bonsai", markup=BONSAI),
        Icon("sushi_bar", "\u25a4", "sushi bar", markup=SUSHI_BAR),
        Icon("mine", "\u2731", "mine", emoji="1f4a3"),
        Icon("flag", "\u2691", "flag", emoji="1f6a9"),
        Icon("bulb", "\u25cf", "bulb", emoji="1f4a1"),
        Icon("wall", "\u25a0", "wall", markup=SHAPES["wall"]),
        Icon("filled", "\u25a0", "filled", markup=SHAPES["filled"]),
        Icon("tower", "\u2656", "tower", markup=SHAPES["tower"]),
        Icon("ghost", "\U0001f47b", "ghost", emoji="1f47b"),
        Icon("vampire", "\U0001f9db", "vampire", emoji="1f9db"),
        Icon("zombie", "\U0001f9df", "zombie", emoji="1f9df"),
        Icon("mirror_slash", "/", "mirror /", markup=_mirror(True)),
        Icon("mirror_backslash", "\\", "mirror \\", markup=_mirror(False)),
        Icon("magnet_plus", "+", "plus pole", markup=MAGNET_PLUS),
        Icon("magnet_minus", "-", "minus pole", markup=MAGNET_MINUS),
        Icon("magnet_neutral", "o", "neutral", markup=MAGNET_NEUTRAL),
        Icon("mercury", "●", "mercury", markup=MERCURY_DROP),
        Icon("domino_left", "\u258c", "left half of a domino", markup=_domino_half(0)),
        Icon("domino_top", "\u2580", "top half of a domino", markup=_domino_half(90)),
        Icon("domino_right", "\u2590", "right half of a domino", markup=_domino_half(180)),
        Icon("domino_bottom", "\u2584", "bottom half of a domino", markup=_domino_half(270)),
        Icon("water", "\u00b7", "water", markup=SHAPES["water"]),
        *(
            Icon(name, fallback, label, markup=SHAPES[name])
            for name, fallback, label in (
                ("ship_single", "O", "single-cell ship"),
                ("ship_middle", "M", "ship middle"),
                ("ship_north", "N", "north ship end"),
                ("ship_south", "S", "south ship end"),
                ("ship_west", "W", "west ship end"),
                ("ship_east", "E", "east ship end"),
            )
        ),
        Icon("disc_black", "\u25cf", "one", markup=SHAPES["disc_black"]),
        Icon("disc_white", "\u25cb", "zero", markup=SHAPES["disc_white"]),
        Icon("square_black", "\u25a0", "filled square", markup=SHAPES["square_black"]),
        Icon("square_white", "\u25a1", "outlined square", markup=SHAPES["square_white"]),
        Icon("equal", "=", "equal", markup=SHAPES["equal"]),
        Icon("different", "\u00d7", "different", markup=SHAPES["different"]),
        Icon("less", "<", "smaller than", markup=SHAPES["less"]),
        Icon("dot_white", "\u25cb", "white dot", markup=SHAPES["dot_white"]),
        Icon("dot_black", "\u25cf", "black dot", markup=SHAPES["dot_black"]),
        Icon("check", "\u2713", "yes", markup=SHAPES["check"]),
        Icon("cross", "\u2717", "no", markup=SHAPES["cross"]),
        Icon("carpet", "\u25a6", "carpet", markup=CARPET, view=(0, 0, 121, 121)),
        Icon("well", "\u25ce", "well", markup=WELL, view=(0, 0, 121, 121)),
        Icon("radio", "\u266b", "radio", markup=RADIO),
        Icon("hammer", "\u2692", "hammer", markup=HAMMER),
        Icon("pepernoten", "\u25cf", "pepernoten", markup=PEPERNOTEN),
        Icon("punch_bowl", "\u25cb", "punch bowl", markup=PUNCH_BOWL),
        Icon("mulled_wine_keg", "\\u25ae", "keg of mulled wine", markup=MULLED_WINE_KEG),
        Icon("bed_sheet", "\u25a4", "bed sheet with eye holes", markup=BED_SHEET),
        Icon("rocking_chair", "\u25a4", "rocking chair", markup=ROCKING_CHAIR),
        Icon("hay_bale", "\u25a4", "bale of hay", markup=HAY_BALE),
        Icon("puddle", "\u25a4", "puddle", markup=PUDDLE),
        Icon("ice_throne", "\u25a4", "ice throne", markup=ICE_THRONE),
        Icon("fire_basket", "\u25a4", "fire basket", markup=FIRE_BASKET),
        Icon("firework_rocket", "\u25a4", "firework rocket", markup=FIREWORK_ROCKET),
        Icon("wall_clock", "\u25f4", "wall clock", markup=WALL_CLOCK),
        Icon("reindeer_droppings", "\u25cf", "reindeer droppings", markup=REINDEER_DROPPINGS),
        Icon("staircase", "\u21d7", "staircase", markup=STAIRCASE),
        Icon("counter", "\u25a4", "reception counter", markup=COUNTER),
        Icon("table", "\u25a4", "table", markup=TABLE),
        Icon("elevator", "\u21f5", "elevator", markup=ELEVATOR),
        Icon("allium", "\u273f", "allium", markup=ALLIUM),
        Icon("bench", "\u2b0c", "park bench", markup=BENCH, view=(0, 0, 100, 56)),
        Icon("museum_bench", "\u2b0c", "museum bench", markup=MUSEUM_BENCH, view=(0, 0, 100, 46)),
        Icon("train_bench", "\u2b0c", "train bench", markup=TRAIN_BENCH, view=(0, 0, 100, 92)),
        Icon("control_panel", "\u25a6", "control panel", markup=CONTROL_PANEL),
        Icon("stool", "\u25cf", "stool", markup=STOOL),
        Icon("sauna_bench", "\u2b0c", "sauna bench", markup=SAUNA_BENCH, view=(0, 0, 100, 52)),
        Icon(
            "platform_bench",
            "\u2b0c",
            "platform bench",
            markup=PLATFORM_BENCH,
            view=(0, 0, 100, 92),
        ),
        Icon("rails", "\u2550", "railway track", markup=RAILS, view=(0, 0, 100, 100)),
        Icon("gangplank", "\u2551", "gangplank", markup=GANGPLANK, view=(0, 0, 100, 100)),
        Icon("info_board", "\u2139", "information board", markup=INFO_BOARD, view=(0, 0, 100, 100)),
        Icon("corpse", "\u2620", "corpse", markup=CORPSE, view=(0, 0, 100, 100)),
        Icon("tatami", "\u25a5", "tatami mat", markup=TATAMI),
        Icon("plate", "\u25cd", "Japanese plate", markup=PLATE),
        Icon("zaisu", "\u2441", "Japanese chair", markup=ZAISU),
        Icon("acacia", "\u2663", "acacia", markup=ACACIA),
        Icon("baobab", "\u2660", "baobab", markup=BAOBAB),
        Icon("waterfall", "\u2307", "waterfall", markup=WATERFALL),
        Icon("double_bed", "\U0001f6cf", "double bed", markup=DOUBLE_BED),
        Icon("bathrobe", "\U0001f9ba", "bathrobe", markup=BATHROBE),
        Icon(
            "ramen_bowl",
            "\U0001f35c",
            "ramen bowl",
            markup=RAMEN_BOWL,
            view=(0, 0, 100, 122),
            bounds=(0, 22, 100, 122),
        ),
        Icon(
            "tamagotchi",
            "\U0001f95a",
            "virtual pet toy",
            markup=TAMAGOTCHI,
            view=(0, 0, 100, 122),
            bounds=(0, 22, 100, 122),
        ),
        Icon(
            "tortie_cat",
            "\U0001f408",
            "tortoiseshell cat",
            markup=TORTIE_CAT,
            view=(0, 0, 100, 128),
            bounds=(0, 22, 100, 122),
        ),
        Icon("slippers", "\U0001f97e", "slippers", markup=SLIPPERS),
        Icon("dirty_socks", "\U0001f9e6", "dirty socks", markup=DIRTY_SOCKS),
        Icon("snow_mountain", "\U0001f3d4", "snow mountain", markup=SNOW_MOUNTAIN),
        Icon(
            "snowy_inn",
            "\U0001f3e0",
            "snowed-in inn",
            markup=SNOWY_INN,
            view=(0, 0, 100, 124),
            bounds=(0, 24, 100, 124),
        ),
        Icon("mount_fuji", "\U0001f5fb", "Mount Fuji over the sea", markup=FUJI),
        Icon("beanie_portrait", "\U0001f474", "person in a beanie", markup=BEANIE_PORTRAIT),
        Icon(
            "climbing_helmet_portrait",
            "\U0001f9d4",
            "person in a red climbing helmet",
            markup=CLIMBING_HELMET_PORTRAIT,
        ),
        Icon("sinterklaas_portrait", "\u265d", "Sinterklaas", markup=SINTERKLAAS_PORTRAIT),
        Icon("mattress", "\U0001f6cf", "mattress", markup=MATTRESS),
        Icon("locker", "\U0001f5c4", "locker", markup=LOCKER),
        Icon("round_table", "\u25cb", "round table", markup=ROUND_TABLE),
        Icon("bookshelf", "\U0001f4da", "bookshelf", markup=BOOKSHELF),
        Icon(
            "non_la",
            "\U0001f452",
            "Vietnamese conical hat",
            markup=NON_LA,
            view=(0, 0, 100, 124),
            bounds=(10, 30, 90, 110),
        ),
        Icon("loempia", "\U0001f32f", "spring roll", markup=LOEMPIA),
        Icon("tunnel", "\U0001f573", "tunnel", markup=TUNNEL, view=(0, 0, 200, 100)),
        Icon("katana", "\u2694", "katana", markup=KATANA),
        Icon("jumpsuit", "\U0001f455", "jumpsuit", markup=JUMPSUIT),
        Icon("van", "\U0001f699", "yellow van", markup=VAN),
        Icon("neon", "\U0001f506", "neon sign", markup=NEON_SIGN),
        Icon("signboard", "\U0001f3ee", "kanji signboard", markup=SIGNBOARD),
    )
}

# Murdoku object names drawn with a registry icon rather than an emoji.
OBJECT_ICONS = {"bench": "bench", "bankje": "bench", "parkbank": "bench",
                "train_bench": "train_bench", "trein_bank": "train_bench",
                "museum_bench": "museum_bench", "museumbank": "museum_bench",
                "bedieningspaneel": "control_panel", "control_panel": "control_panel",
                "controlpanel": "control_panel",
                "kruk": "stool", "stool": "stool",
                "platform_bench": "platform_bench", "perron_bank": "platform_bench",
                "saunabank": "sauna_bench", "sauna_bench": "sauna_bench",
                "tapijt": "carpet", "carpet": "carpet", "rug": "carpet",
                "tatami": "tatami", "plate": "plate", "sara": "plate",
                "zaisu": "zaisu", "japanese_chair": "zaisu",
                "acacia": "acacia", "baobab": "baobab",
                "bonsai": "bonsai",
                "sushibar": "sushi_bar", "sushi_bar": "sushi_bar",
                "waterval": "waterfall", "waterfall": "waterfall",
                "water": "water",
                "waterput": "well", "well": "well",
                "tweepersoonsbed": "double_bed", "double_bed": "double_bed",
                "badjas": "bathrobe", "bathrobe": "bathrobe",
                "lapjeskat": "tortie_cat", "tortie_cat": "tortie_cat",
                "ramenkom": "ramen_bowl", "ramen_bowl": "ramen_bowl",
                "tamagotchi": "tamagotchi",
                "non_la": "non_la", "nonla": "non_la", "conical_hat": "non_la",
                "loempia": "loempia", "spring_roll": "loempia",
                "tunnel": "tunnel",
                "sloffen": "slippers", "slippers": "slippers",
                "stinksokken": "dirty_socks", "sokken": "dirty_socks", "socks": "dirty_socks",
                "sneeuwberg": "snow_mountain", "snow_mountain": "snow_mountain",
                "herberg": "snowy_inn", "snowy_inn": "snowy_inn",
                "fuji": "mount_fuji", "fujisan": "mount_fuji", "mount_fuji": "mount_fuji",
                "fuji_meer": "mount_fuji", "fuji_zee": "mount_fuji",
                "beanie_portrait": "beanie_portrait",
                "climbing_helmet_portrait": "climbing_helmet_portrait",
                "sinterklaas_portrait": "sinterklaas_portrait",
                "matras": "mattress", "mattress": "mattress",
                "locker": "locker", "kluis": "locker",
                "rondetafel": "round_table", "round_table": "round_table",
                "boekenkast": "bookshelf", "bookshelf": "bookshelf",
                "sierui": "allium", "allium": "allium",
                "info_bord": "info_board", "info_board": "info_board",
                "lijk": "corpse", "corpse": "corpse",
                "staircase": "staircase", "stairs": "staircase",
                "reception_counter": "counter", "counter": "counter",
                "aanrecht": "counter", "kitchen_counter": "counter",
                "table": "table", "tafel": "table",
                "elevator_car": "elevator", "wall": "wall",
                "rails": "rails", "spoor": "rails", "track": "rails",
                "loopplank": "gangplank", "gangplank": "gangplank",
                "katana": "katana", "zwaard": "katana", "sword": "katana",
                "radio": "radio",
                "pepernoten": "pepernoten", "pepernoot": "pepernoten",
                "kruidnoten": "pepernoten", "kruidnoot": "pepernoten",
                "hamer": "hammer", "hammer": "hammer",
                "gereedschap": "hammer", "tools": "hammer", "toolbox": "hammer",
                "jumpsuit": "jumpsuit", "overall": "jumpsuit",
                "wagen": "van", "busje": "van", "van": "van",
                "neon": "neon", "neonbord": "neon", "uithangbord": "signboard",
                "punchkom": "punch_bowl", "punch_bowl": "punch_bowl",
                "vat": "mulled_wine_keg", "keg": "mulled_wine_keg",
                "laken": "bed_sheet", "bed_sheet": "bed_sheet",
                "schommelstoel": "rocking_chair", "rocking_chair": "rocking_chair",
                "hooibaal": "hay_bale", "hay_bale": "hay_bale",
                "plas": "puddle", "puddle": "puddle",
                "ijstroon": "ice_throne", "ice_throne": "ice_throne",
                "vuurkorf": "fire_basket", "fire_basket": "fire_basket",
                "vuurpijl": "firework_rocket", "firework_rocket": "firework_rocket",
                "wandklok": "wall_clock", "wall_clock": "wall_clock",
                "rendierpoep": "reindeer_droppings",
                "reindeer_droppings": "reindeer_droppings",
                "drol": "reindeer_droppings", "poep": "reindeer_droppings",
                "poop": "reindeer_droppings"}  # fmt: skip

# Dutch names as used in the puzzles, plus English synonyms.
CATALOGUE: dict[str, str] = {
    # outdoors
    "boom": "1f333", "tree": "1f333",
    "den": "1f332", "dennenboom": "1f332", "pine": "1f332",
    "palm": "1f334", "palmboom": "1f334", "palm_tree": "1f334",
    "cactus": "1f335",
    "gras": "1f33e", "helmgras": "1f33e", "grass": "1f33e", "riet": "1f33e", "reeds": "1f33e",
    "boomstam": "1fab5", "stam": "1fab5", "log": "1fab5",
    "waterlelie": "1fab7", "lotus": "1fab7",
    "hut": "1f6d6", "berghut": "1f6d6",
    "berg": "1f3d4", "mountain": "1f3d4",
    "leeuw": "1f981", "lion": "1f981",
    "struik": "1f33f", "bush": "1f33f",
    "bloem": "1f337", "flower": "1f337", "tulp": "1f337", "tulip": "1f337",
    "zonnebloem": "1f33b", "sunflower": "1f33b",
    "roos": "1f339", "rose": "1f339",
    "madeliefje": "1f33c", "daisy": "1f33c",
    "hibiscus": "1f33a",
    "paddenstoel": "1f344", "mushroom": "1f344",
    "boulder": "1faa8", "rots": "1faa8", "rock": "1faa8",
    "paard": "1f40e", "horse": "1f40e",
    "muis": "1f401", "mouse": "1f401",
    "kat": "1f408", "cat": "1f408",
    "graan": "1f33e", "grain": "1f33e", "koren": "1f33e", "tarwe": "1f33e", "wheat": "1f33e",
    "vuurtje": "1f525", "kampvuur": "1f525", "campfire": "1f525", "fire": "1f525",
    "vuurkist": "1f525", "firebox": "1f525",
    "tent": "26fa",
    "parasol": "26f1", "umbrella": "26f1",
    "fontein": "26f2", "fountain": "26f2",
    "vijver": "1fab7", "pond": "1fab7",
    "ton": "1f6e2", "barrel": "1f6e2",
    "standbeeld": "1f5ff", "statue": "1f5ff",
    "glijbaan": "1f6dd", "slide": "1f6dd",
    "klimwand": "1f9d7", "climbing_wall": "1f9d7",
    "kas": "1fab4", "plant": "1fab4", "greenhouse": "1fab4",
    "lantaarn": "1f3ee", "lantern": "1f3ee",
    "fiets": "1f6b2", "bicycle": "1f6b2",
    "auto": "1f697", "car": "1f697",
    "boot": "26f5", "boat": "26f5",
    "brug": "1f309", "bridge": "1f309",
    # Japanese
    "sakura": "1f338", "cherry_blossom": "1f338",
    "shrine": "26e9", "torii": "26e9",
    "castle": "1f3ef", "fuji": "1f5fb", "tokyo_tower": "1f5fc",
    "tempel": "1f3ef", "temple": "1f3ef",
    "sushi": "1f363", "sushibar": "1f363", "sushi_bar": "1f363",
    "taiko": "1f941", "drum": "1f941",
    "carp": "1f38f", "koinobori": "1f38f",
    "bonsai": "1f38d", "tanabata": "1f38b",
    "tea": "1f375", "sake": "1f376",
    "scroll": "1f4dc", "hanafuda": "1f3b4",
    # Vietnamese dishes
    "buncha": "1f356", "bun_cha": "1f356",
    "thitkho": "1f953", "thit_kho": "1f953",
    "chaolong": "1f963", "chao_long": "1f963",
    "phalau": "1f372", "pha_lau": "1f372",
    "doi": "1f32d", "blood_sausage": "1f32d",
    "pho": "1f35c", "rau_muong": "1f96c", "morning_glory": "1f96c",
    # indoors
    "bank": "1f6cb", "couch": "1f6cb", "sofa": "1f6cb", "bankstel": "1f6cb",
    "stoel": "1fa91", "chair": "1fa91",
    "raam": "1fa9f", "window": "1fa9f",
    "bed": "1f6cf", "tweepersoonsbed": "1f6cf", "double_bed": "1f6cf",
    "bad": "1f6c1", "bathtub": "1f6c1",
    "douche": "1f6bf", "shower": "1f6bf",
    "toilet": "1f6bd",
    "kast": "1f5c4", "cabinet": "1f5c4",
    "boekenkast": "1f4da", "boeken": "1f4da", "books": "1f4da",
    "fossiel": "1f9b4", "fossielen": "1f9b4", "fossils": "1f9b4",
    "keuken": "1f373", "kitchen": "1f373",
    "buiten": "1f333", "outside": "1f333",
    "muizenplek": "1f401", "muizen": "1f401", "mice": "1f401",
    "tv": "1f4fa", "televisie": "1f4fa",
    "piano": "1f3b9",
    "gitaar": "1f3b8", "guitar": "1f3b8",
    "lamp": "1f4a1",
    "klok": "1f570", "clock": "1f570",
    "schilderij": "1f5bc", "painting": "1f5bc",
    "spiegel": "1fa9e", "mirror": "1fa9e",
    "ladder": "1fa9c",
    "tafel": "1f37d", "table": "1f37d",
    "bento": "1f371", "lunchbox": "1f371",
    "kaas": "1f9c0", "cheese": "1f9c0",
    "bureau": "1f5a5", "desk": "1f5a5", "computer": "1f5a5",
    "kookeiland": "1f373", "fornuis": "1f373", "stove": "1f373", "oven": "1f373",
    "kombuis": "1f372", "galley": "1f372",
    "koffer": "1f9f3", "suitcase": "1f9f3",
    "bril": "1f453", "glasses": "1f453",
    "zonnebril": "1f576", "sunglasses": "1f576",
    "kruik": "1f3fa", "amphora": "1f3fa", "vase": "1f3fa",
    "taart": "1f370", "cake": "1f370",
    "koffiebar": "2615", "koffie": "2615", "coffee": "2615", "coffee_bar": "2615",
    "mand": "1f9fa", "basket": "1f9fa",
    "schooltas": "1f392", "backpack": "1f392", "schoolbag": "1f392",
    "arcade": "1f579", "joystick": "1f579",
    "microfoon": "1f3a4", "microphone": "1f3a4",
    "knuffel": "1f9f8", "teddy": "1f9f8", "teddy_bear": "1f9f8",
    "bal": "26bd", "ball": "26bd", "voetbal": "26bd", "football": "26bd",
    "emmer": "1faa3", "bucket": "1faa3",
    # Christmas inn
    "kerstboom": "1f384", "christmas_tree": "1f384",
    "dronken": "1f974", "drunk": "1f974", "kater": "1f974", "hangover": "1f974",
    "sneeuwpop": "26c4", "snowman": "26c4",
    "snertpan": "1f372", "soup_pot": "1f372",
    # Alpine hut
    "buitendouche": "1f6bf", "outdoor_shower": "1f6bf",
    "terrasbank": "1f6cb", "terrace_bench": "1f6cb",
    "houtstapel": "1fab5", "woodpile": "1fab5", "hout": "1fab5", "wood": "1fab5",
    "kachel": "1f525", "heater": "1f525", "masonry_heater": "1f525",
    "pan": "1f372", "cooking_pot": "1f372",
    "krat": "1f9fa", "crate": "1f9fa",
    "rugzak": "1f392", "hiking_backpack": "1f392",
    "bergschoen": "1f97e", "bergschoenen": "1f97e", "hiking_boot": "1f97e",
    "helm": "26d1", "helmet": "26d1", "rescue_helmet": "26d1",
    "touw": "1faa2", "rope": "1faa2", "knot": "1faa2",
    # museum and Halloween
    "sarcofaag": "26b0", "sarcophagus": "26b0", "doodskist": "26b0", "coffin": "26b0",
    "dinosaurus": "1f996", "dinosaur": "1f996", "t_rex": "1f996", "trex": "1f996",
    "sauropod": "1f995", "brontosaurus": "1f995", "diplodocus": "1f995",
    "harnas": "1f6e1", "armour": "1f6e1", "armor": "1f6e1", "schild": "1f6e1",
    "shield": "1f6e1",
    "zwaarden": "2694", "swords": "2694", "weapons": "2694",
    "pompoen": "1f383", "pumpkin": "1f383", "jack_o_lantern": "1f383",
    "spook": "1f47b", "ghost": "1f47b",
    "vleermuis": "1f987", "bat": "1f987",
    "spinnenweb": "1f578", "cobweb": "1f578", "spider_web": "1f578",
    "spin": "1f577", "spider": "1f577",
    "grafsteen": "1faa6", "headstone": "1faa6", "gravestone": "1faa6",
    "glazen_bol": "1f52e", "kristallen_bol": "1f52e", "crystal_ball": "1f52e",
    "kaars": "1f56f", "candle": "1f56f",
    "dolk": "1f5e1", "dagger": "1f5e1", "kruisboog": "1f3f9", "crossbow": "1f3f9",
    "kandelaar": "1f56f", "candlestick": "1f56f",
    "juweel": "1f48e", "gem": "1f48e", "jewel": "1f48e", "diamond": "1f48e",
    "scarabee": "1fab2", "scarab": "1fab2", "beetle": "1fab2",
    "bot": "1f9b4", "bone": "1f9b4", "fossil": "1f9b4",
    "schedel": "1f480", "skull": "1f480",
    "souvenirs": "1f6cd", "souvenir": "1f6cd", "shopping_bags": "1f6cd",
    "ezel": "1f3a8", "easel": "1f3a8", "palet": "1f3a8", "palette": "1f3a8",
}  # fmt: skip


def _base(name: str) -> str:
    return name.lower().rstrip("0123456789").rstrip("_")


def code_for(name: str) -> str | None:
    """The emoji code point for an object name; 'boom2' finds 'boom'.

    A literal code point or sequence such as 'U+1F35C' or 'U+1F475-1F3FF' is
    accepted too.
    """
    literal = re.fullmatch(r"[Uu]\+([0-9a-fA-F]{4,6}(?:[-_][0-9a-fA-F]{4,6})*)", name)
    if literal:
        return literal[1].lower().replace("-", "_")
    return CATALOGUE.get(_base(name))


def lookup(name: str) -> Icon | None:
    """The registry icon a puzzle family names, such as "star" or "tent"."""
    return REGISTRY.get(name)


def object_icon(name: str) -> Icon | None:
    """The icon for a Murdoku object or a figure's `icon=`, if one is vendored.

    These names mean what the catalogue says ("tree" is a deciduous tree), so
    they are looked up apart from the family registry.
    """
    if _base(name) in OBJECT_ICONS:
        return REGISTRY[OBJECT_ICONS[_base(name)]]
    code = code_for(name)
    if code is None or svg.emoji_markup(code) is None:
        return None
    symbol = "".join(chr(int(point, 16)) for point in code.split("_"))
    return Icon(name, symbol, name.replace("_", " "), emoji=code)


def symbol(name: str) -> str:
    """The Unicode fallback for registry icon `name`."""
    return REGISTRY[name].unicode


def draw(
    canvas: svg.Canvas,
    name: str | Icon,
    box: Box,
    *,
    tint: svg.Colour | None = None,
    crop: bool = False,
    stretch: bool = False,
    rotate: float = 0,
) -> bool:
    """Draw icon `name` (a registry name, or an `Icon`) into `box`; False if there is none.

    `crop` fits a picture's visible part rather than its whole square, `stretch`
    fills the box exactly, and `rotate` turns it counter-clockwise (degrees).
    """
    icon = lookup(name) if isinstance(name, str) else name
    if icon is None:
        return False
    if icon.emoji is not None:
        return canvas.emoji(icon.emoji, box, crop=crop, stretch=stretch, rotate=rotate)
    assert icon.markup is not None
    overflow = crop and icon.bounds is not None
    view = icon.bounds if overflow and icon.bounds is not None else icon.view
    canvas.place(
        f"icon-{icon.name}",
        icon.markup,
        view,
        box,
        stretch=stretch,
        rotate=rotate,
        tint=tint,
        overflow=overflow,
    )
    return True


def to_svg(name: str | Icon, size: int = 64, tint: svg.Colour = (26, 26, 26)) -> str | None:
    """A standalone square SVG of icon `name` on a transparent background."""
    canvas = svg.Canvas(size, size, background="none")
    if not draw(canvas, name, (0, 0, size, size), tint=tint):
        return None
    return canvas.to_svg()


def png(name: str | Icon, size: int = 64) -> bytes | None:
    """A square PNG of icon `name`, or None if there is no such icon."""
    picture = to_svg(name, size)
    return None if picture is None else svg.rasterise(picture)

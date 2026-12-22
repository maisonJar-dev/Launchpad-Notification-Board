"""A 4-pixel-tall font and a scrolling window over text, for 4-row areas of the grid."""

# Each glyph: 4 rows, '#' = lit. Most are 3 wide; M, N, W need more.
GLYPHS = {
    "A": [".#.", "#.#", "###", "#.#"],
    "B": ["##.", "###", "#.#", "##."],
    "C": ["###", "#..", "#..", "###"],
    "D": ["##.", "#.#", "#.#", "##."],
    "E": ["###", "##.", "#..", "###"],
    "F": ["###", "#..", "##.", "#.."],
    "G": ["###", "#..", "#.#", "###"],
    "H": ["#.#", "###", "#.#", "#.#"],
    "I": ["###", ".#.", ".#.", "###"],
    "J": ["..#", "..#", "#.#", "###"],
    "K": ["#.#", "##.", "#.#", "#.#"],
    "L": ["#..", "#..", "#..", "###"],
    "M": ["#...#", "##.##", "#.#.#", "#...#"],
    "N": ["#..#", "##.#", "#.##", "#..#"],
    "O": ["###", "#.#", "#.#", "###"],
    "P": ["###", "#.#", "###", "#.."],
    "Q": ["###", "#.#", "###", "..#"],
    "R": ["###", "#.#", "##.", "#.#"],
    "S": [".##", "#..", "..#", "##."],
    "T": ["###", ".#.", ".#.", ".#."],
    "U": ["#.#", "#.#", "#.#", "###"],
    "V": ["#.#", "#.#", "#.#", ".#."],
    "W": ["#...#", "#.#.#", "#.#.#", ".#.#."],
    "X": ["#.#", ".#.", ".#.", "#.#"],
    "Y": ["#.#", "#.#", ".#.", ".#."],
    "Z": ["###", "..#", "#..", "###"],
    "0": ["###", "#.#", "#.#", "###"],
    "1": [".#.", "##.", ".#.", "###"],
    "2": ["##.", "..#", ".#.", "###"],
    "3": ["###", ".##", "..#", "###"],
    "4": ["#.#", "#.#", "###", "..#"],
    "5": ["###", "##.", "..#", "##."],
    "6": ["#..", "###", "#.#", "###"],
    "7": ["###", "..#", ".#.", ".#."],
    "8": ["###", "###", "#.#", "###"],
    "9": ["###", "#.#", "###", "..#"],
    " ": ["..", "..", "..", ".."],
}
HEIGHT = 4


def columns(text: str):
    """Text as a list of pixel columns (each a list of 4 bools), 1 blank column between letters."""
    cols = []
    for ch in text.upper():
        glyph = GLYPHS.get(ch, GLYPHS[" "])
        cols += [[row[x] == "#" for row in glyph] for x in range(len(glyph[0]))]
        cols.append([False] * HEIGHT)
    return cols


SCROLL_SPEED = 4.0  # columns per second


def _strip(text, width):
    return [[False] * HEIGHT] * width + columns(text)


def scroll_window(text: str, width: int, t: float):
    """The `width` columns visible `t` seconds into scrolling `text` right-to-left, looping.
    Each pass starts with the area blank and the text entering from the right."""
    strip = _strip(text, width)
    offset = int(t * SCROLL_SPEED) % len(strip)
    return [strip[(offset + i) % len(strip)] for i in range(width)]


def enter_seconds() -> float:
    """Time into a pass at which the text's first column is at the right edge
    (one step in, since each pass opens with the area blank)."""
    return 1 / SCROLL_SPEED


def pass_seconds(text: str, width: int) -> float:
    """How long one full pass takes (blank -> text enters -> text has left)."""
    return len(_strip(text, width)) / SCROLL_SPEED

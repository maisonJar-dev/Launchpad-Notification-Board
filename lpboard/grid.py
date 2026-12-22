"""Coordinate mapping between the board's layout and Launchpad Mini MK3 LED ids.

Board coordinates (all 1-indexed except the top row):
  row 0       -> the top row of round buttons (col 1 = up arrow, col 2 = down arrow, ...)
  rows 1..8   -> the 8x8 grid, row 1 at the top
  cols 1..8   -> grid columns, col 1 at the left
  col 9       -> the right-hand column of buttons (rows 1..8)

Programmer-mode ids: grid pads are 11..88 (row 1 = bottom), right column is
19..89, top row is 91..98.
"""

GRID = [(r, c) for r in range(1, 9) for c in range(1, 9)]
TOP_ROW = [(0, c) for c in range(1, 9)]
RIGHT_COL = [(r, 9) for r in range(1, 9)]
ALL = TOP_ROW + [(r, c) for r in range(1, 9) for c in range(1, 10)]


def led_id(row: int, col: int) -> int:
    if row == 0:
        return 90 + col
    return (9 - row) * 10 + col


def from_id(i: int):
    if i >= 91:
        return (0, i - 90)
    return (9 - i // 10, i % 10)


def block(top: int, left: int, height: int, width: int):
    return [(r, c) for r in range(top, top + height) for c in range(left, left + width)]

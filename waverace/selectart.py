"""The frames of Game Select, drawn for the engine (its half is in src/engine.asm, "Game Select").

Each picture has a frame in its own colors and the class lists one in theirs. The selection frame
is the game's sprites, which are see-through where the picture's colors go: under them the frame
gives way to rings that are the same on all four sides.

Every tile is in VRAM bank 1, with the color indexes below."""

from scene_model import DesignError
from rombuild import tile_bytes

OUTSIDE, LINE, PAPER, LIGHT = 0, 1, 2, 3  # around the frame, its two colors, the picture's paper
IN_BANK_1 = 8  # of an attribute

PICTURE = (80, 64)  # both pictures with their frames, in pixels
LISTS = (160, 120)  # the class lists, from map row 3 on
# What the see-through rings of the selection frame show, counted from its outer edge. With the
# world series open its sprites trade their dark and white lines, and these trade places too.
RINGS = {2: LINE, 3: LIGHT, 5: PAPER}
RINGS_WORLD = {2: LIGHT, 3: LINE, 5: PAPER}

# The top left corner of the selection frame, with its gold line square like the others.
SELECTION_CORNER = {
    0x88: [
        "22222222", "22111111", "21100000", "21000000",
        "21003333", "21003000", "21003011", "21003012",
    ]
}

FIRST_TILE = 0x10  # of the tiles that stay; those before it change with the selection
# In step with common.inc
LIST_LEFT, LIST_RIGHT = FIRST_TILE + 3, FIRST_TILE + 5
TILES = 34


def canvas(size):
    return [[OUTSIDE] * size[0] for _ in range(size[1])]


def draw_frame(px, x0, y0, x1, y1, inside=None):
    """a dark line between two light ones; inside: what to fill it with"""
    if inside is not None:
        for y in range(y0, y1 + 1):
            px[y][x0 : x1 + 1] = [inside] * (x1 + 1 - x0)
    for inset, color in ((0, LIGHT), (2, LIGHT), (1, LINE)):
        left, top, right, bottom = x0 + inset, y0 + inset, x1 - inset, y1 - inset
        for x in range(left, right + 1):
            px[top][x] = px[bottom][x] = color
        for y in range(top, bottom + 1):
            px[y][left] = px[y][right] = color


def picture(top):
    """a picture's own frame, with its upper edge on this line"""
    px = canvas(PICTURE)
    draw_frame(px, 2, top, 76, 60, PAPER)
    return px


def under_selection(rings):
    width, height = PICTURE
    return [
        [rings.get(min(x, y, width - 1 - x, height - 1 - y), PAPER) for x in range(width)]
        for y in range(height)
    ]


def cell(px, x, y):
    return tile_bytes([row[8 * x : 8 * x + 8] for row in px[8 * y : 8 * y + 8]])


def row(px, y):
    """the three tiles a picture's frame needs in a row of cells: left, between, right"""
    return [cell(px, 0, y), cell(px, 1, y), cell(px, 9, y)]


def changing_tiles(circuit, slalom):
    """the tiles of both frames that only their own picture's selection changes: circuit's rows but
    its last, slalom's but its first (those two are in the seam)"""
    sides = lambda px: [cell(px, 0, 1), cell(px, 9, 1)]
    return b"".join(row(circuit, 0) + sides(circuit) + sides(slalom) + row(slalom, 7))


def halves(lists, circuit, slalom):
    """-> the data the engine needs for the scene, given the numbers of its three frame palettes.
    The offsets are in common.inc."""
    lists, circuit, slalom = (n | IN_BANK_1 for n in (lists, circuit, slalom))
    plain, below = picture(3), picture(2)
    picked, picked_world = under_selection(RINGS), under_selection(RINGS_WORLD)

    changing = b"".join(
        changing_tiles(*pair)
        for pair in (
            (plain, plain),
            (picked, plain),
            (plain, picked),
            (picked_world, plain),
            (plain, picked_world),
        )
    )

    around = canvas(LISTS)
    draw_frame(around, 2, 3, 156, 60)
    draw_frame(around, 2, 58, 156, 116)
    for line in around[4:116]:  # the outer dark line goes past the one in the middle
        line[3] = line[155] = LINE
    tiles = []

    def add(new):
        first = FIRST_TILE + len(tiles)
        tiles.extend(new)
        return list(range(first, first + len(new)))

    list_rows = {
        y: add([cell(around, 0, y), cell(around, 1, y), cell(around, 19, y)]) for y in (0, 1, 7, 14)
    }
    blank = add([cell(canvas(PICTURE), 0, 0)])[0]
    seam_rows = [  # attribute, then left, between, right; in the order of the STAMP constants
        [circuit, *add(row(plain, 7))],
        [slalom, *add(row(below, 0))],
        [slalom, *add(row(picture(5), 0))],
        [lists, blank, blank, blank],
        [circuit, *add(row(picked, 7))],
        [slalom, *add(row(picked, 0))],
        [circuit, *add(row(picked_world, 7))],
        [slalom, *add(row(picked_world, 0))],
    ]

    def map_row(y, between):
        """a row of the lists' frame, with the three tiles of a picture's between them"""
        left, middle, right = list_rows[y]
        a, b, c = between
        return bytes(
            [left] + [middle] * 9 + [a] + [b] * 8 + [c] + [middle] * 9 + [right] + [blank] * 2
        )

    seam = map_row(7, (blank,) * 3) * 2 + bytes([lists]) * 64
    data = b"".join(
        (
            changing,
            seam,
            map_row(0, (0, 1, 2)),
            map_row(14, (7, 8, 9)),
            bytes(sum(seam_rows, [])),
            *tiles,
        )
    )
    sides = (list_rows[1][0], list_rows[1][2])
    if sides != (LIST_LEFT, LIST_RIGHT) or len(tiles) != TILES:
        raise DesignError("Game Select's frame tiles are not where common.inc has them")
    return data

"""Tiles of a race's map drawn again from the game's own graphics, for objects that need the water
of the place they are in.

Everything here is in DMG shades (0 white, 1 light, 2 dark, 3 black) until indexes() makes the color
indexes of it that Scene.tile_art() takes. The map is made of metatiles, squares of 2 x 2 tiles that
are listed at 4:$4000; chunks of 8 x 8 metatiles at 3:$4000 make up the courses."""

import scene_model
import render

# Where the ROM has the race's tiles, by the first number of each run
GRAPHICS = {
    "circuit": {0x04: 0x19D80, 0x1B: 0x1AFA0, 0x4C: 0x1FD10},
    "slalom": {0x04: 0x19D80, 0x1B: 0x1DC60, 0x36: 0x1A600, 0x4C: 0x1FD10},
}
PLAIN_TILES = (2, 1, 3, 0)  # tiles $00-$03 are one shade each
METATILES = 4 * 0x4000
CHUNKS = 3 * 0x4000
COURSES = METATILES + 0x400  # the chunks of each, the eight circuits first
COURSE_SIZE = 24 * 16
HANDLERS = 0x6BC8  # what a racer over a metatile does, a byte for each
SHADE = (0, 3, 2, 1)  # of each color index in a race (BGP $6C), and the index of each shade

# The deep water's fill is dark with light ripples, the shallows' is white with light ones
FOAM_IN_THE_DEEP = (2, 1, 1, 0)
MARKS_IN_THE_DEEP = (2, 1, 2, 3)

SHALLOW_TILES = range(0x0B, 0x0F)

# The smiling face that the game draws into a circuit's turn marker when the player passes it
FACE = 4 * 0x4000 + 0x2788
FACE_TILES = 4

WHIRLPOOL = 0xF4
WHIRLPOOL_TILES = range(0x64, 0x68)
# In the deep it is a metatile of its own, on numbers the game doesn't use
DEEP_WHIRLPOOL = 0x64
DEEP_WHIRLPOOL_TILES = range(0x80, 0x84)
# {chunk: (row, column) of its whirlpools that are in the deep}
WHIRLPOOLS_IN_THE_DEEP = {
    149: [(3, 6), (5, 2)],
    150: [(2, 1), (4, 4)],
    157: [(4, 7)],
    159: [(2, 1)],
    164: [(0, 4), (5, 4)],
    166: [(0, 5), (1, 3), (6, 3)],
    174: [(3, 2)],
}

# The rows of chevrons, and the metatiles that have them beside deep water
CHEVRON_TILES = range(0x46, 0x4A)
DEEP_CHEVRON_TILES = range(0x84, 0x88)
DEEP_CHEVRONS = (0xF6, 0xF8, 0xFA, 0xFC)

# The racers' places on the small map, sprites: the player's square and the others' dot
PLACE_TILES = (0xB7, 0xB8)
PLACE_GRAPHICS = 0x1CB70
BLACK, WHITE, LIGHT = 1, 2, 3  # the indexes of a race's sprites (OBP0 $4E)

BUOY = {0x40: "NESW"}  # metatiles of an object, and the sides where each meets the water
ROPE_TILES = range(0x2E, 0x31)
BEAMS = {
    0x34: "NW", 0x35: "SW", 0x38: "NW", 0x39: "SE", 0x3A: "SW", 0x3B: "NE", 0x3C: "NE", 0x3D: "SE",
    0xD8: "N", 0xDB: "S", 0xDC: "N", 0xDF: "S",
}
RAMPS = {
    0xCC: "NW", 0xCD: "N", 0xCE: "NE", 0xCF: "SW", 0xD0: "S", 0xD1: "SE",
    0xD2: "NW", 0xD3: "NE", 0xD4: "W", 0xD5: "E", 0xD6: "SW", 0xD7: "SE",
}
TURN_MARKERS = {0x60: "NW", 0x61: "SW", 0x62: "SE", 0x63: "NE"}
GATES = {0xC4: "NW", 0xC5: "SW", 0xC6: "SE", 0xC7: "NE"}
# The palettes of an orange thing's edges, which stand in plain pale water: what the object's shades
# turn into in each, None for one the palette hasn't
EDGES = {"orange edge": (None, 1, 2, 3), "cream edge": (1, None, 2, 3)}


def tile(kind, number):
    """8 rows of shades of a tile on the circuits or the slaloms"""
    if number < len(PLAIN_TILES):
        return [[PLAIN_TILES[number]] * 8] * 8
    first = max(n for n in GRAPHICS[kind] if n <= number)
    return [[SHADE[v] for v in row] for row in rom_tile(GRAPHICS[kind][first], number - first)]


def rom_tile(address, number):
    """8 rows of color indexes of a tile in the graphics at a ROM address"""
    at = address + 16 * number
    return render.tile_px(scene_model.original()[at : at + 16])


def indexes(rows, shades=range(4)):
    """rows of shades as color indexes; shades: what each of the four turns into"""
    return [[SHADE[shades[v]] for v in row] for row in rows]


def places():
    """the places on the small map in the light color of their palette and white: in black they are
    lost on the map's own lines"""
    return {
        number: [
            [{0: 0, BLACK: LIGHT}.get(v, WHITE) for v in row]
            for row in rom_tile(PLACE_GRAPHICS, i)
        ]
        for i, number in enumerate(PLACE_TILES)
    }


def in_the_water(kind, metatiles):
    """{tile: (rows, mask)} for the tiles of these metatiles that hold a part of the object and
    water; the mask is set where the water is, which is all that its sides reach without crossing
    the object's black outline"""
    rom = scene_model.original()
    found = {}
    for metatile, sides in metatiles.items():
        at = METATILES + 4 * metatile
        numbers = rom[at : at + 4]
        tiles = [tile(kind, n) for n in numbers]
        rows = [tiles[y // 8 * 2][y % 8] + tiles[y // 8 * 2 + 1][y % 8] for y in range(16)]
        edge = {
            "N": [(0, i) for i in range(16)],
            "S": [(15, i) for i in range(16)],
            "W": [(i, 0) for i in range(16)],
            "E": [(i, 15) for i in range(16)],
        }
        todo = [at for side in sides for at in edge[side]]
        water = set()

        while todo:
            y, x = todo.pop()
            if (y, x) in water or not (0 <= y < 16 and 0 <= x < 16) or rows[y][x] == 3:
                continue
            water.add((y, x))
            todo += [(y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)]

        for i, number in enumerate(numbers):
            top, left = i // 2 * 8, i % 2 * 8
            mask = [[(top + y, left + x) in water for x in range(8)] for y in range(8)]
            if any(map(any, mask)) and not all(map(all, mask)):
                found[number] = tiles[i], mask

    return found


def in_plain_water(rows, mask, shades=range(4), water=0):
    """rows as color indexes with all the water in one shade; shades: what the object's four turn
    into"""
    return [
        [SHADE[water if wet else shades[v]] for v, wet in zip(row, line)]
        for row, line in zip(rows, mask)
    ]


def buoys():
    """the balls on plain pale water: the light ripples would need a fifth color"""
    return {
        number: in_plain_water(rows, mask)
        for number, (rows, mask) in in_the_water("circuit", BUOY).items()
    }


def rope():
    """the slaloms' rope on the same plain water, for the courses without a palette for it"""
    return {number: indexes(tile("slalom", number), (0, 0, 2, 3)) for number in ROPE_TILES}


def shallows():
    """the slaloms' plain pale sea with its ripples in the last color of the deep water's palette"""
    return {n: indexes(tile("slalom", n), (0, 3, 2, 3)) for n in SHALLOW_TILES}


def edges():
    """{palette: {tile: rows}} for the slaloms' beams and ramps, each edge in the palette that has
    all its colors"""
    art = {name: {} for name in EDGES}
    for number, (rows, mask) in in_the_water("slalom", {**BEAMS, **RAMPS}).items():
        shades = {v for row, line in zip(rows, mask) for v, w in zip(row, line) if not w}
        for name, inside in EDGES.items():
            if all(inside[v] is not None for v in shades):
                art[name][number] = in_plain_water(rows, mask, inside)
                break
    return art


def cream_rims():
    """the circuits' ramps and turn markers, with the palette's own white where the water is: no
    palette is free there for one with the water's colors"""
    return {
        number: in_plain_water(rows, mask)
        for number, (rows, mask) in in_the_water("circuit", {**RAMPS, **TURN_MARKERS}).items()
    }


def gates():
    """the slaloms' gate markers, which stand in the deep: its fill takes the palette's place of
    their dark orange, so what they have of that is orange"""
    rom = scene_model.original()
    dry = [[False] * 8] * 8
    parts = {n: (tile("slalom", n), dry) for m in GATES for n in rom[METATILES + 4 * m :][:4]}
    parts.update(in_the_water("slalom", GATES))
    return {n: in_plain_water(*part, (0, 1, 1, 3), water=2) for n, part in parts.items()}


def deep_whirlpool():
    """a whirl of foam on the deep water"""
    return {
        new: indexes(tile("circuit", old), FOAM_IN_THE_DEEP)
        for old, new in zip(WHIRLPOOL_TILES, DEEP_WHIRLPOOL_TILES)
    }


def deep_chevrons():
    """dark marks on the deep water"""
    return {
        new: indexes(tile("circuit", old), MARKS_IN_THE_DEEP)
        for old, new in zip(CHEVRON_TILES, DEEP_CHEVRON_TILES)
    }


def circuit_tiles():
    """the tile numbers that the game puts on the circuits' maps"""
    rom = scene_model.original()
    chunks = set(rom[COURSES : COURSES + 8 * COURSE_SIZE])
    metatiles = {m for c in chunks for m in rom[CHUNKS + 64 * c :][:64]}
    tiles = {t for m in metatiles for t in rom[METATILES + 4 * m :][:4]}
    return tiles | set(rom[FACE : FACE + FACE_TILES])


def map_edits():
    """{ROM address: bytes} for the metatiles of our own, and those that take tiles of our own"""
    rom = scene_model.original()
    used = set(rom[CHUNKS : CHUNKS + 0x4000])
    if DEEP_WHIRLPOOL in used:
        raise scene_model.DesignError("metatile $%02X is on a map" % DEEP_WHIRLPOOL)
    taken = circuit_tiles().intersection([*DEEP_WHIRLPOOL_TILES, *DEEP_CHEVRON_TILES])
    if taken:
        numbers = " ".join("$%02X" % t for t in sorted(taken))
        raise scene_model.DesignError("the game draws tiles of our own: %s" % numbers)
    edits = {
        METATILES + 4 * DEEP_WHIRLPOOL: bytes(DEEP_WHIRLPOOL_TILES),
        HANDLERS + DEEP_WHIRLPOOL: rom[HANDLERS + WHIRLPOOL : HANDLERS + WHIRLPOOL + 1],
    }
    for chunk, places in WHIRLPOOLS_IN_THE_DEEP.items():
        for row, column in places:
            at = CHUNKS + 64 * chunk + 8 * row + column
            if rom[at] != WHIRLPOOL:
                raise scene_model.DesignError(
                    "no whirlpool at %d,%d of chunk %d" % (row, column, chunk)
                )
            edits[at] = bytes([DEEP_WHIRLPOOL])

    deep = dict(zip(CHEVRON_TILES, DEEP_CHEVRON_TILES))
    for metatile in DEEP_CHEVRONS:
        at = METATILES + 4 * metatile
        edits[at] = bytes(deep.get(t, t) for t in rom[at : at + 4])
    return edits

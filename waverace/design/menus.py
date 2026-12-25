"""The screens that are drawn once: title, menus, the course intro, the grid, the results."""

import scene_model
from scene_model import Scene
import colors as c
import dxmark
import rankart
import selectart
import titlerider

# The title scrolls map rows 21-28 onto its upper eight rows, where the logo is.
LOGO_ROW, LOGO_ROWS = 21, 8
TITLE_BGP = 0x6C
# The insides of the letters as bounding boxes in the logo's own pixels: W, A, V, E, the joined
# R and A, C, E. Counters and the gaps between letters are not listed and stay sea.
LOGO_BODIES = [
    (8, 15, 29, 57),
    (27, 20, 41, 58),
    (39, 18, 54, 57),
    (56, 17, 66, 56),
    (73, 3, 108, 57),
    (108, 3, 126, 58),
    (129, 2, 145, 57),
]
LOGO_FILL, LOGO_SPRAY = 3, 2  # color indexes in the logo's filled cells
# The title draws the spray's cells a second time about a second in: map row 28, columns 8-14.
SPRAY_ROW, SPRAY_COLUMNS = 28, range(8, 15)
# The dome of the rider's helmet is two sprites with a see-through inside. These pixels of the
# logo's last row show through it, {y: columns}, and are white like the letters.
HELMET_INSIDE = {
    57: (108, 109, 110),
    58: (106, 107, 108, 109, 111),
    59: (106, 107, 108, 109, 110, 112),
    60: (106, 110, 111, 112),
}
HELMET_TILES = (0xCA, 0xCB)  # of the seven sprites over those cells, the two with his head
# The sprite left of them is the top of his arm, an outline over dithered skin. Its see-through
# pixels show the logo's last row, where they are white like a highlight.
ARM_TILES = (0xC9,)
ARM_INSIDE = {61: (101, 102), 62: (99, 100), 63: (97, 98)}


def header_bar(s, first=0):
    """the top rows every menu screen has: flags and the screen's name"""
    s.paint("header", rect=(0, first, 31, first + 2))


def cursor_sprites(s, cover=c.CURSOR[0]):
    """cover: the paper under text the game blinks. It hides the text with white OBP1 blocks,
    which would show on a tinted paper."""
    s.obj("cursor", *c.CURSOR)
    s.obj("cursor1", cover, *c.CURSOR[1:], obp=1)


def rider_sprites(s):
    """the people of the pictures after a series are sprites, through either palette register"""
    s.obj("rider", *c.RIDER)
    s.obj("rider1", *c.RIDER, obp=1)


def filled_logo():
    """-> {(cell x, map row): (tile number, pixel rows)} for the logo cells a letter crosses"""
    dump = scene_model.recorded("title")
    cells = dump.bgmap()
    tiles = [[dump.tile(cells[LOGO_ROW + y][x]) for x in range(20)] for y in range(LOGO_ROWS)]
    height = LOGO_ROWS * 8
    px = [[tiles[y // 8][x // 8][y % 8][x % 8] for x in range(160)] for y in range(height)]

    inside, seen, found = set(), set(), 0
    for start in ((x, y) for y in range(height) for x in range(160)):
        if px[start[1]][start[0]] or start in seen:
            continue
        region, todo = [], [start]
        seen.add(start)
        while todo:
            x, y = todo.pop()
            region.append((x, y))
            for q in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if 0 <= q[0] < 160 and 0 <= q[1] < height and q not in seen and not px[q[1]][q[0]]:
                    seen.add(q)
                    todo.append(q)

        xs, ys = zip(*region)
        if (min(xs), min(ys), max(xs), max(ys)) in LOGO_BODIES:
            inside.update(region)
            found += 1

    if found != len(LOGO_BODIES):
        raise scene_model.DesignError("title: %d of the logo's letters found" % found)
    for seen_through in (HELMET_INSIDE, ARM_INSIDE):
        inside.update((x, y) for y, columns in seen_through.items() for x in columns)

    filled = {}
    for cy in range(LOGO_ROWS):
        for cx in range(20):
            spots = [(cx * 8 + i, cy * 8 + j) for j in range(8) for i in range(8)]
            if inside.intersection(spots):
                # the spray's two indexes are never seen under the rider's sprites: one is enough
                new = [LOGO_FILL if p in inside else min(px[p[1]][p[0]], LOGO_SPRAY) for p in spots]
                rows = [new[j * 8 : j * 8 + 8] for j in range(8)]
                filled[cx, LOGO_ROW + cy] = (cells[LOGO_ROW + cy][cx], rows)

    return filled


def title():
    s = Scene("title", dict(loader=0, state=0x00, substate=0x00))
    # Sea is first, so the blank rows the screen's first scanline starts on show it too.
    s.bg("sea", *c.WATER)

    # The rider and the menu stand on the sea too: one blue screen. His picture is drawn again
    # so that he keeps his colors to the last pixel and the spray around him is the sea's.
    named = dict(zip(("white", "peach", "orange", "dark"), c.RIDER))
    named.update(zip(("pale", "lblue", "blue"), c.WATER))
    for name, colors in titlerider.PALETTES.items():
        s.bg_indexed(name, [named[color] for color in colors], bgp=TITLE_BGP)
    cells = scene_model.recorded("title").bgmap()
    for (x, y), (palette, rows) in titlerider.CELLS.items():
        s.retile(x, y, cells[y][x], rows, palette)
    s.bg("menu", *c.WATER[:3], c.INK)
    s.paint("menu", window=True)

    # The letters' insides, in the logo's own cells: sea, the logo's ink, the hidden spray, white.
    ink = s.color_of("sea", 3)
    s.bg_indexed("fill", [s.color_of("sea"), ink, c.WATER[1], c.LOGO_FILL], bgp=TITLE_BGP)
    filled = filled_logo()
    for y in range(LOGO_ROW, LOGO_ROW + LOGO_ROWS):
        run = []
        for x in range(21):
            again = y == SPRAY_ROW and x in SPRAY_COLUMNS
            if (x, y) in filled and again:
                s.retile(x, y, *filled[x, y], "fill")
            if (x, y) in filled and not again:
                run.append(filled[x, y][1])
            elif run:
                s.stamp(
                    x - len(run), y, [sum((art[j] for art in run), []) for j in range(8)], "fill"
                )
                run = []

    # Under the W of WAVE: map cells 1-4 x 8-9 are blank and only the loader writes them.
    s.bg_indexed("dx", [s.color_of("sea"), c.DX_CREST, c.DX_WATER, c.DX_OUTLINE], bgp=TITLE_BGP)
    s.stamp(1, 8, dxmark.wave(), "dx")

    # Over the logo's foot the game draws seven sprites with OBP0: spray, the top of his arm, and
    # in the last two the top of his helmet. The menu cursor uses OBP1.
    s.obj("spray", *c.WATER)
    s.obj("helmet", c.RIDER[0], c.RIDER[0], c.RIDER[3], c.RIDER[3])
    s.sprites("helmet", HELMET_TILES)
    s.obj("arm", c.RIDER[0], c.RIDER[1], c.RIDER[3], c.RIDER[3])
    s.sprites("arm", ARM_TILES)
    s.obj("cursor1", *c.CURSOR, obp=1)

    return s


def record():
    s = Scene("record", dict(loader=0, state=0x00, substate=0x0C))
    s.bg("header", *c.HEADER)
    s.bg("body", *c.BODY)
    s.bg("minimap", *c.MINIMAP)
    s.bg("records", *c.RECORDS)
    header_bar(s)
    s.paint("body", rect=(0, 3, 31, 12))
    s.paint("minimap", rect=(8, 6, 11, 11))
    s.paint("records", rect=(0, 13, 31, 31))
    cursor_sprites(s)
    return s


def rider_entry():
    s = Scene("rider_entry", dict(loader=1, state=0x01))
    s.copy_oam = True
    s.bg("header", *c.HEADER)
    s.bg("list", *c.BODY)
    s.bg("box", *c.BOX)
    header_bar(s)
    s.paint("list", rect=(0, 3, 31, 8))
    s.paint("box", window=True)
    cursor_sprites(s, cover=c.BODY[0])  # the row being named is in the list

    # PUSH START is on a box's paper, so its covers got tiles of their own (hooks.asm): one for the
    # name box in the window, one for RIDERS LINKED on the map, whose cells are in the first palette
    covers = (("name cover", c.BOX[0], 0x7F), ("linked cover", c.HEADER[0], 0x7C))
    for name, paper, tile in covers:
        s.obj(name, paper, *c.CURSOR[1:], obp=1)
        s.sprites(name, (tile,))
        s.redraw_sprites({tile: ["33333333"] * 8})
    return s


def select(name, dark):
    """Game Select. The upper half shows map rows 3-10 from column 0 or 10 on, the lower half rows
    11-18, the engine's copy of rows 10-17: the two pictures are in columns 10-19 and the class
    lists on both sides. The game shows it again when a series opens the next class.

    dark: both world series are open. The game then draws the whole screen in negative."""
    bgp = 0x63 if dark else 0x6C
    keys = dict(upper_bgp=bgp, lower_bgp=bgp) if dark else {}
    s = Scene(
        name,
        [dict(loader=0, state=0x07, **keys), dict(loader=0, state=0x12, statmode=0x05, **keys)],
    )
    s.copy_oam = True
    s.bg("header", *c.HEADER)
    s.bg("list", *c.BODY)

    for picture, colors in (("circuit", c.WATER), ("slalom", c.PICTURE)):
        white, light, gray, black = colors
        s.bg(picture, *colors)
        if not dark:
            # with one world series open, the tiles of that picture are in negative
            s.bg(picture + " negative", black, light, gray, white)
        paper, line = (black, white) if dark else (white, black)
        outside = c.BODY[3 if dark else 0]
        s.bg_indexed(picture + " frame", [outside, line, paper, light], bgp)

    header_bar(s)
    header_bar(s, first=19)  # WORLD-SERIES
    s.paint("list", rect=(0, 3, 31, 18))
    s.paint("list", rect=(0, 3, 31, 3), new_art=True)
    s.paint("list", rect=(0, 18, 31, 18), new_art=True)
    for x in (0, 29):
        s.paint("list", rect=(x, 3, x, 18), new_art=True)
    for picture, first in (("circuit", 3), ("slalom", 11)):
        s.paint(picture + " frame", rect=(10, first, 19, first + 7), new_art=True)
    s.paint("circuit", rect=(11, 4, 18, 9))
    s.paint("slalom", rect=(11, 12, 18, 17))
    s.halves = selectart.halves(
        *(s.index(n, s.bgpals) for n in ("list", "circuit frame", "slalom frame"))
    )
    s.redraw_sprites(selectart.SELECTION_CORNER)

    # The engine gives the selection frame the second palette on a picture whose world series is
    # open; the arrow of the class lists always reads on the paper.
    white, light, gray, black = c.CURSOR
    s.obj("cursor", *c.CURSOR)
    s.obj("cursor negative", black, light, gray, white)

    # The class that has just opened blinks in OBP1 sprites, all of them in one color. The game
    # turns it white with the picture's world series open, for a black list; on the paper it stays
    # ink.
    s.obj("cursor1", white if dark else c.INK, light, gray, black, obp=1)
    if dark:
        s.sprites("cursor negative", (0x9E,))
    return s


def course():
    """the practice course select: the course's records on top, eight small course maps below"""
    s = Scene("course", dict(loader=0, state=0x08))
    s.bg("header", *c.HEADER)
    s.bg("records", *c.BODY)
    s.bg("maps", *c.MINIMAP)
    header_bar(s)
    s.paint("records", rect=(0, 3, 31, 4))
    s.paint("maps", rect=(0, 5, 31, 31))
    cursor_sprites(s)
    return s


def intro(name, gametype):
    s = Scene(name, dict(loader=0, state=0x09, gametype=gametype))
    s.bg("header", *c.HEADER)
    s.bg("body", *c.BODY)
    s.bg("minimap", *c.MINIMAP)
    s.bg("records", *c.RECORDS)
    header_bar(s)
    s.paint("body", rect=(0, 3, 31, 11))
    s.paint("minimap", rect=(15, 5, 18, 10))
    s.paint("records", rect=(0, 12, 31, 31))
    cursor_sprites(s)
    return s


def grid():
    s = Scene("grid", dict(loader=0, state=0x0A))
    s.copy_oam = True
    s.bg("header", *c.HEADER)
    s.bg("body", *c.BODY)
    s.bg("footer", *c.BOX)
    header_bar(s)
    s.paint("body", rect=(0, 3, 31, 12))
    s.paint("footer", rect=(0, 13, 31, 31))
    cursor_sprites(s, cover=c.BOX[0])
    return s


def results():
    """the results of a race and the point ranking. Both pages are in the window; the map behind it
    is blank and shows below the pages while one slides into the other."""
    s = Scene("results", dict(loader=0, state=0x0E, statmode=0x03))
    s.bg("page", *c.HEADER)
    cursor_sprites(s)
    s.obj("rider", *c.RIDER)
    s.sprites("rider", range(0x00, 0x34))
    s.obj("wake", *c.WAKE)
    s.sprites("wake", rankart.SPLASH)
    s.redraw_sprites(rankart.STERN)
    s.sprites_behind("wake", rankart.STERN_SPLASH, obp=0)
    s.copy_oam = True
    return s


def next_round():
    """NEXT ROUND / END GAME after a series race, and the pages that end a practice run: its lap
    times (circuit only) and TRY AGAIN / CHANGE COURSE"""
    s = Scene(
        "next_round",
        [
            dict(loader=1, state=0x12),
            dict(loader=0, state=0x0E, statmode=0x02),
            dict(loader=0, state=0x12, statmode=0x02),
        ],
    )
    s.bg("header", *c.HEADER)
    s.bg("body", *c.BODY)
    header_bar(s)
    s.paint("body", rect=(0, 3, 31, 31))

    # NEXT ROUND / END GAME shows the window over its lower half
    s.paint("body", window=True)
    cursor_sprites(s)
    return s


def class_picture(name, **keys):
    """the picture after a class's last round, with the rank below it"""
    s = Scene(name, dict(loader=0, state=0x19, **keys))
    s.copy_oam = True
    s.bg("picture", *c.PODIUM)
    s.bg("text", *c.BODY)
    s.paint("text", rect=(0, 12, 31, 31))
    rider_sprites(s)
    return s


def podium():
    """first place. The words of the sign that he covers or jumps over are sprites with him."""
    s = class_picture("podium", rank=0)
    s.first_tiles = {12: 0x01, 13: 0x02}  # the loader leaves an I and an O in front of his helmet
    s.obj("letters", *c.PODIUM)  # fading like the letters in the map
    s.sprites("letters", (0xE0, 0xE2, 0xEB, 0xEC, 0xED, 0xEF, 0xF2))
    s.obj("beside letters", c.RIDER[0], c.RIDER[1], c.INK, c.RIDER[3])
    s.sprites("beside letters", rankart.PODIUM)
    s.redraw_sprites(rankart.PODIUM)
    s.obj("shadow", c.RIDER[0], c.RIDER[1], c.HUD[2], c.RIDER[3])
    s.sprites("shadow", (0x79, 0x7A))
    s.redraw_sprites(rankart.PODIUM_FEET)
    s.sprites_behind("shadow", rankart.PODIUM_SHADOW, obp=0)
    return s


def ranking():
    """any other place: the view from the crowd, with the winner on the podium behind a hedge"""
    s = class_picture("ranking")
    white, skin, red, dark = c.RIDER
    s.obj("skin for dark", white, skin, skin, dark, obp=1)
    s.sprites("skin for dark", rankart.SPARE_DARK)
    s.obj("skin for white", skin, skin, red, dark, obp=1)
    s.sprites("skin for white", rankart.SPARE_WHITE)
    s.redraw_sprites(rankart.FILLED)
    s.sprites_behind("rider", rankart.BEHIND)

    # The sign: the winner's tiles have its letters while his arms are down. With them up his
    # trophy needs all three colors, so the letters are in the map.
    s.obj("sign", white, skin, c.PODIUM[2], dark)
    s.sprites("sign", range(0x60, 0x64))
    s.stamp(7, 2, rankart.SIGN, "picture")
    s.redraw_sprites(rankart.RAISED)

    # his shadow is the green of the grass he stands on
    s.obj("shadow", c.PODIUM[2], skin, red, dark, obp=1)
    s.sprites("shadow", rankart.SHADOW)
    s.redraw_sprites(rankart.SHADOW)
    s.redraw_sprites(rankart.FEET)
    s.sprites_behind("sign", rankart.FEET_SHADOW)

    return s


def points():
    """YOU GOT nn POINTS: the jet ski on its trailer, and whether the next class opens"""
    s = Scene("points", dict(loader=0, state=0x16))
    s.bg("header", *c.HEADER)
    s.bg("picture", *c.HUD)
    s.bg("text", *c.BODY)
    header_bar(s)
    s.paint("picture", rect=(0, 3, 31, 12))
    s.paint("text", rect=(0, 13, 31, 31))
    rider_sprites(s)
    s.obj("shadow", c.HUD[2], *c.RIDER[1:])
    s.sprites("shadow", rankart.TRAILER_SHADOW)
    s.redraw_sprites(rankart.TRAILER_SHADOW)
    return s


def champion():
    """YOU ARE THE NATIONAL-CHAMP: a rider (sprites) passes a row of buoys"""
    s = Scene("champion", dict(loader=0, state=0x0E, statmode=0x01))
    s.bg("sky", *c.HEADER)
    s.bg("buoys", c.HEADER[0], c.WATER[1], *c.BUOY[2:])  # the light one is only in the ripples
    s.bg("water", *c.WATER)
    s.bg("text", *c.BODY)
    s.paint("buoys", rect=(0, 9, 31, 10))
    s.paint("water", rect=(0, 11, 31, 11))
    s.paint("text", rect=(0, 12, 31, 31))
    rider_sprites(s)
    s.redraw_sprites(rankart.CHAMPION_SPLASH)
    return s


def ending_text():
    """the two pages of text that open the ending"""
    s = Scene("ending_text", dict(loader=0, state=0x1B))
    s.bg("page", *c.HEADER)
    return s


def notice():
    """a few words on the title's sea: SAVE CLEAR (UP, SELECT and START on the title), and what the
    four-player adapter shows a console that picks MULTI while the others race. Its key matches any
    screen, because the engine's search has to end on a match."""
    s = Scene("notice", {})
    s.bg("sea", *c.WATER[:3], c.INK)
    s.obj("cursor", *c.CURSOR)
    return s


SCENES = [
    title(),
    record(),
    rider_entry(),
    select("select_dark", dark=True),
    select("select", dark=False),
    course(),
    intro("intro_circuit", 0),
    intro("intro_slalom", 1),
    grid(),
    results(),
    next_round(),
    podium(),
    ranking(),
    points(),
    champion(),
    ending_text(),
    notice(),
]

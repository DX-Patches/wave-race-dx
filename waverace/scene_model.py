"""Scene model of the Wave Race DX color design.

A scene is one look of the game: the title, the course select, a race. The engine picks it when
a loader turns the LCD on, from the game's state variables (the `when` keys below).

Palettes hold four colors, one per DMG shade (white, light, dark, black). What the game's own
BGP/OBP0/OBP1 registers make of a color index decides which of the four shows, so a screen keeps
the same look whatever the game does with its registers, and fades keep working.

Tiles are given palettes in two ways:
  paint(...)          cells of the $9800 map and, with window=True, of the $9C00 map. For screens
                      that are drawn once. Later rules win; unpainted cells use the first palette.
  tile_palette(...)   by tile number, for a map that scrolls (the race). The engine looks the
                      tile up whenever the game writes one, so attributes arrive with their tiles.
Sprites get their palette from their tile number: sprites(...), except the racers' own: riders(...)
gives the player's racer and each computer rider a palette. New art (the DX mark, the logo's
filled letters) is added with stamp(...) and retile(...): its tiles go into VRAM bank 1, so the
tiles the game drew in bank 0 stay as they are.

Colors are '#rrggbb' strings.
"""

import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools", "dx"))
import pal, render
from rombuild import tile_bytes

# level n blends every color n/6 of the way to white; the engine picks it from how far the screen's
# shades have faded
FADE_LEVELS = 7
MAX_PALETTES = 8
WILDCARD = 0xFF
# what identifies a scene, in the order the engine compares it
KEYS = (
    "loader",
    "state",
    "statmode",
    "substate",
    "gametype",
    "rank",
    "upper_bgp",
    "lower_bgp",
    "course",
)
GAME_OAM = 0xC000  # the sprite page of the menus and pictures
SCREENS = os.path.join(HERE, "..", "project-data", "wr", "screens")


class DesignError(Exception):
    pass


rom_path = os.path.join(HERE, "..", "project-data", "wr.gb")
_roms = {}


def original():
    """the bytes of the original ROM (rom_path), for art made from its own"""
    if rom_path not in _roms:
        with open(rom_path, "rb") as f:
            _roms[rom_path] = f.read()
    return _roms[rom_path]


def recorded(name):
    """a screen of the original game as tools/survey.py recorded it, for art made from its own"""
    path = os.path.join(SCREENS, name + ".bin")
    if not os.path.exists(path):
        raise DesignError("recording %s is missing; run waverace/tools/survey.py" % path)
    return render.Dump(path)


class Palette:
    def __init__(self, name, colors, obp):
        self.name = name
        self.colors = [pal.rgb555(c) for c in colors]
        self.obp = obp
        self.by_index = None  # the colors by hardware color index, for a palette made by bg_indexed


def blend_to_white(color, level):
    """15-bit color moved level/6 of the way to white"""
    out = 0
    for shift in (0, 5, 10):
        c = (color >> shift) & 31
        out |= (c + ((31 - c) * level + 3) // 6) << shift
    return out


def bg_tile_address(number):
    """where a screen with $8800 addressing has the data of a BG tile number"""
    return 0x9000 + 16 * number if number < 128 else 0x8800 + 16 * (number - 128)


class Scene:
    def __init__(self, name, when):
        """when: dict of the game variables that identify the scene, any of
        loader (0 = the common LCD-on routine, 1 = rider entry's), state, statmode, substate,
        gametype, rank (the place in a class, 0 = first), upper_bgp, lower_bgp (Game Select's two
        halves), course (0-7 the circuits, 8-15 the slaloms). Missing keys match anything; of two
        scenes that match, the one designed first is used. A list of such dicts gives one look to
        several screens."""
        self.when = when if isinstance(when, list) else [when]
        for keys in self.when:
            unknown = set(keys) - set(KEYS)
            if unknown:
                raise DesignError("scene %s: unknown key %s" % (name, ", ".join(sorted(unknown))))
        self.name = name
        self.bgpals = []
        self.objpals = []
        self.band_palette = None
        self.paints = []  # (map, palette name, bank bit, rect)
        self.fades = {}  # {(palette name, fade level, shade): the shade or color instead}
        self.fade_colors = {}  # the same, for colors that are shown as they are
        self.tile_rules = []  # (palette name, tiles)
        self.map_art = {}  # {tile number of the scrolling map: 8 rows of color indexes}
        self.sprite_rules = []  # (palette name, tiles)
        self.halves = None  # Game Select: its frames, from selectart.halves()
        self.copy_oam = False  # show finished copies of the game's one sprite page (menus only)
        self.first_tiles = {}  # {OAM entry: tile number} until the game's first pass
        self.sprite_art = []  # (VRAM bank, tile number, 8 rows of color indexes)
        self.behind = []  # (tile, palette of the second sprite behind it, OBP of the one in front)
        self.rider_names = None  # palette names of the player and the three COM riders
        self.stamps = []  # (cell x, cell y, rows of color indexes, palette name, first tile)
        self.retiles = []  # (cell x, cell y, 8 rows of color indexes, palette name, tile number)

    # --- palettes ---
    def bg(self, name, white, light, dark, black):
        self._add(self.bgpals, Palette(name, (white, light, dark, black), 0), "BG")

    def bg_indexed(self, name, colors, bgp):
        """A BG palette given as the colors of hardware color indexes 0-3 on a screen that runs with
        BGP = bgp, for art whose pixels are written as indexes. bgp has to give the four indexes
        four different shades; the fades then treat it like every other palette."""
        shades = [(bgp >> 2 * i) & 3 for i in range(4)]
        if sorted(shades) != [0, 1, 2, 3]:
            raise DesignError(
                "scene %s: palette %s: BGP $%02X does not give four different shades"
                % (self.name, name, bgp)
            )
        by_shade = [None] * 4
        for i, shade in enumerate(shades):
            by_shade[shade] = colors[i]
        palette = Palette(name, by_shade, 0)
        palette.by_index = [pal.rgb555(c) for c in colors]
        self._add(self.bgpals, palette, "BG")

    def band(self, white, light, dark, black):
        """The colors of a race's small map, which wears the panel's palette: the engine puts them
        there on the lines of the map (SCENE_BANDS)."""
        self.band_palette = Palette("band", (white, light, dark, black), 0)

    def has_bg(self, name):
        return any(p.name == name for p in self.bgpals)

    def color_of(self, palette, shade=0):
        """'#rrggbb' of a BG palette's color for a DMG shade (0 = white): what blank cells painted
        with it show"""
        v = self.bgpals[self.index(palette, self.bgpals)].colors[shade]
        return "#%02x%02x%02x" % pal.rgb888(v)

    def obj(self, name, white, light, dark, black, obp=0):
        """white is never drawn (color index 0 is transparent) but still part of the palette.
        obp: the DMG palette register (0 or 1) of the sprites this palette is for."""
        if obp not in (0, 1):
            raise DesignError("scene %s: palette %s: obp must be 0 or 1" % (self.name, name))
        self._add(self.objpals, Palette(name, (white, light, dark, black), obp), "OBJ")

    def fade_as(self, palette, level, shade, other):
        """In this level of a fade, a palette has another color for one shade: what it has for the
        shade other, or other itself as '#rrggbb'. For a color that is not as dark as the shade it
        stands for, or that has to fade like another palette's."""
        self.fades[palette, level, shade] = other

    def fade_to(self, palette, level, shade, color):
        """In this level of a fade, a palette has exactly this color for one shade. For what has to
        stay readable in a level that turns every color nearly white."""
        self.fade_colors[palette, level, shade] = color

    def _add(self, pals, palette, kind):
        if len(pals) == MAX_PALETTES:
            raise DesignError(
                "scene %s: more than %d %s palettes" % (self.name, MAX_PALETTES, kind)
            )
        if any(p.name == palette.name for p in self.bgpals + self.objpals):
            raise DesignError("scene %s: palette name %s used twice" % (self.name, palette.name))
        pals.append(palette)

    # --- background ---
    def paint(self, palette, rect=(0, 0, 31, 31), window=False, new_art=False):
        """Gives cells of the $9800 map (window=True: the $9C00 map) a palette.
        rect=(x0, y0, x1, y1) inclusive in map cells. new_art: the cells' tiles are in VRAM
        bank 1."""
        x0, y0, x1, y1 = rect
        if not (0 <= x0 <= x1 < 32 and 0 <= y0 <= y1 < 32):
            raise DesignError("scene %s: paint: %s does not fit the map" % (self.name, rect))
        self.paints.append((1 if window else 0, palette, 8 if new_art else 0, rect))

    def tile_palette(self, palette, tiles):
        """The palette of these tile numbers in the scrolling $9800 map. Later rules win; other
        tiles use the first palette."""
        self.tile_rules.append((palette, list(tiles)))

    def tile_art(self, palette, art):
        """Other pixels for tile numbers of the scrolling map, in this palette: {tile number: 8 rows
        of color indexes}. They go into VRAM bank 1 under the same numbers ($8800 addressing), where
        no scene with such a map has sprite art."""
        self.tile_palette(palette, art)
        self.map_art.update(art)

    def stamp(self, x, y, rows, palette):
        """New art at cell x,y of the $9800 map: rows of digits 0-3 (hardware color indexes), 8
        pixels per cell, whole cells. The tiles are written into VRAM bank 1 and the cells' tile
        numbers and attributes (this palette, bank 1) at the start of the scene. The game must
        not redraw the cells once its loader has run."""
        grid = [[int(ch) for ch in row] for row in rows]
        if (
            not grid
            or len(grid) % 8
            or any(len(row) != len(grid[0]) or len(row) % 8 for row in grid)
        ):
            raise DesignError(
                "scene %s: stamp: the art must be whole cells, 8 x 8 pixels each" % self.name
            )

        if any(v not in range(4) for row in grid for v in row):
            raise DesignError("scene %s: stamp: pixels are the digits 0-3" % self.name)

        w, h = len(grid[0]) // 8, len(grid) // 8
        if not (0 <= x and x + w <= 32 and 0 <= y and y + h <= 32):
            raise DesignError("scene %s: stamp at %d,%d does not fit the map" % (self.name, x, y))
        first = self.stamped_tiles()
        if first + w * h > 256:
            raise DesignError("scene %s: more than 256 stamped tiles" % self.name)
        self.stamps.append((x, y, grid, palette, first))

    def stamped_tiles(self):
        return sum((len(grid) // 8) * (len(grid[0]) // 8) for _, _, grid, _, _ in self.stamps)

    def retile(self, x, y, tile, rows, palette):
        """New art for a cell of the $9800 map that the game draws again while the scene runs,
        always with the same tile: the art goes into VRAM bank 1 under that tile's own number
        ($8800 addressing), and only the cell's attribute is written."""
        grid = [[int(v) for v in row] for row in rows]
        if len(grid) != 8 or any(len(row) != 8 or set(row) - {0, 1, 2, 3} for row in grid):
            raise DesignError("scene %s: retile: one cell, 8 x 8 pixels of 0-3" % self.name)
        for _, _, other, _, number in self.retiles:
            if number == tile and other != grid:
                raise DesignError("scene %s: tile $%02X retiled two ways" % (self.name, tile))
        self.retiles.append((x, y, grid, palette, tile))

    # --- sprites ---
    def sprites(self, palette, tiles):
        """Sprites showing these tile numbers use this OBJ palette, for the DMG palette register
        the OBJ palette was declared for."""
        self.sprite_rules.append((palette, list(tiles)))

    def redraw_sprites(self, art):
        """Other pixels for sprite tiles the game has loaded: {tile number: 8 rows of digits 0-3}"""
        self.sprite_art += [(0, tile, rows) for tile, rows in art.items()]

    def sprites_behind(self, palette, art, obp=1):
        """A second sprite in this palette behind every sprite with these tile numbers, with art as
        in redraw_sprites(). obp: the register of the sprites in front. The second ones take OAM
        entries 34-39, which the game must not use."""
        self.sprite_art += [(1, tile, rows) for tile, rows in art.items()]
        self.behind += [(tile, palette, obp) for tile in art]

    def riders(self, player, com_a, com_b, com_c):
        """The sprites in a racer's slots of the OAM (a race's boats and riders) use the palette of
        their racer, not of their tile: `player` for the racer the player steers, the three COM
        riders' palettes for the other racers in racer order. OBP0 palettes only, the race's
        riders are OBP0 sprites. Other sprites keep the palette of their tile."""
        self.rider_names = (player, com_a, com_b, com_c)

    # --- compiling ---
    def overlay(self):
        """-> list of (VRAM bank, address, bytes) the engine writes after the scene's attributes"""
        writes = []
        for x, y, grid, palette, first in self.stamps:
            attr = self.index(palette, self.bgpals) | 8
            w, h = len(grid[0]) // 8, len(grid) // 8
            for ty in range(h):
                for tx in range(w):
                    rows = grid[ty * 8 : ty * 8 + 8]
                    tile = tile_bytes([row[tx * 8 : tx * 8 + 8] for row in rows])
                    address = bg_tile_address(first + ty * w + tx)
                    if (
                        writes
                        and writes[-1][0] == 1
                        and writes[-1][1] + len(writes[-1][2]) == address
                        and len(writes[-1][2]) < 240
                    ):
                        writes[-1] = (1, writes[-1][1], writes[-1][2] + tile)
                    else:
                        writes.append((1, address, tile))

            for ty in range(h):
                row_address = 0x9800 + (y + ty) * 32 + x
                writes.append(
                    (0, row_address, bytes((first + ty * w + tx) & 255 for tx in range(w)))
                )
                writes.append((1, row_address, bytes([attr]) * w))

        stamped = self.stamped_tiles()
        for x, y, grid, palette, tile in self.retiles:
            if tile < stamped:
                raise DesignError(
                    "scene %s: tile $%02X is retiled and stamped over" % (self.name, tile)
                )
            writes.append((1, bg_tile_address(tile), tile_bytes(grid)))
            attr = self.index(palette, self.bgpals) | 8
            writes.append((1, 0x9800 + y * 32 + x, bytes([attr])))

        for bank, tile, rows in self.sprite_art:
            grid = [[int(v) for v in row] for row in rows]
            writes.append((bank, 0x8000 + 16 * tile, tile_bytes(grid)))
        for entry, tile in self.first_tiles.items():
            writes.append((0, GAME_OAM + 4 * entry + 2, bytes([tile])))
        return writes

    def tile_blocks(self):
        """-> [(VRAM address, bytes)] of the map's own art, a block for the numbers below $80 and
        one for the others, each from the first number that has some to the last"""
        blank = [[0] * 8] * 8
        blocks = []
        for numbers in (range(0x80), range(0x80, 0x100)):
            own = [t for t in numbers if t in self.map_art]
            if own:
                art = [self.map_art.get(t, blank) for t in range(own[0], own[-1] + 1)]
                blocks.append((bg_tile_address(own[0]), b"".join(map(tile_bytes, art))))
        return blocks

    def index(self, palette, pals):
        for i, p in enumerate(pals):
            if p.name == palette:
                return i
        raise DesignError(
            "scene %s: no %s palette %s"
            % (self.name, "BG" if pals is self.bgpals else "OBJ", palette)
        )

    def compile(self):
        """-> dict with everything the data emitter needs"""
        if not self.bgpals:
            raise DesignError("scene %s has no BG palette" % self.name)
        if self.tile_rules and any(map_id == 0 for map_id, *_ in self.paints):
            raise DesignError(
                "scene %s: the $9800 map gets its attributes from tile_palette(), "
                "paint() would be ignored" % self.name
            )

        maps = []
        for which in (0, 1):
            attr = [[0] * 32 for _ in range(32)]
            for map_id, palette, bank, (x0, y0, x1, y1) in self.paints:
                if map_id != which:
                    continue
                n = self.index(palette, self.bgpals) | bank
                for y in range(y0, y1 + 1):
                    attr[y][x0 : x1 + 1] = [n] * (x1 + 1 - x0)
            maps.append(bytes(v for row in attr for v in row))

        overlay = self.overlay()
        tile_table = None
        if self.tile_rules:
            table = [0] * 256
            for palette, tiles in self.tile_rules:
                n = self.index(palette, self.bgpals)
                for t in tiles:
                    table[t] = n
            for t in self.map_art:
                table[t] |= 8
            tile_table = bytes(table)

        default = {
            0: next((i for i, p in enumerate(self.objpals) if p.obp == 0), 0),
            1: next((i for i, p in enumerate(self.objpals) if p.obp == 1), None),
        }
        if default[1] is None:
            default[1] = default[0]
        spr = [default[0] | default[1] << 4] * 256
        for palette, tiles in self.sprite_rules:
            n = self.index(palette, self.objpals)
            obp = self.objpals[n].obp
            for t in tiles:
                spr[t] = (spr[t] & 0xF0 | n) if obp == 0 else (spr[t] & 0x0F | n << 4)

        for t, palette, obp in self.behind:  # in the half of the entry that the front leaves free
            n = self.index(palette, self.objpals)
            spr[t] = (spr[t] & 0xF0 | n if obp else spr[t] & 0x0F | n << 4) | 0x80

        riders = bytes([0xFF] * 4)
        if self.rider_names:
            numbers = [self.index(name, self.objpals) for name in self.rider_names]
            if any(self.objpals[n].obp != 0 for n in numbers):
                raise DesignError("scene %s: the rider palettes must be OBP0 palettes" % self.name)
            riders = bytes(numbers)

        palettes = self.bgpals + self.objpals
        if not self.objpals:
            palettes = palettes + [
                Palette("plain", ("#ffffff", "#aaaaaa", "#555555", "#000000"), 0)
            ]
            obj_count = 1
        else:
            obj_count = len(self.objpals)

        if self.band_palette:
            if len(palettes) != 2 * MAX_PALETTES:
                raise DesignError("scene %s: band() needs all palettes in use" % self.name)
            palettes = palettes + [self.band_palette]

        levels = bytearray()
        for level in range(FADE_LEVELS):
            for p in palettes:
                for shade in range(4):
                    other = self.fades.get((p.name, level, shade), shade)
                    color = pal.rgb555(other) if isinstance(other, str) else p.colors[other]
                    v = blend_to_white(color, level)
                    if (p.name, level, shade) in self.fade_colors:
                        v = pal.rgb555(self.fade_colors[p.name, level, shade])
                    levels += bytes((v & 255, v >> 8))

        mask = sum(1 << i for i, p in enumerate(self.objpals) if p.obp == 1)
        return dict(
            name=self.name,
            when=self.when,
            bg_count=len(self.bgpals),
            pal_count=len(self.bgpals) + obj_count,
            obp1_mask=mask,
            levels=bytes(levels),
            bg_map=maps[0],
            win_map=maps[1],
            tile_table=tile_table,
            tile_blocks=self.tile_blocks(),
            sprite_table=bytes(spr),
            riders=riders,
            halves=self.halves,
            behind=bool(self.behind),
            copy_oam=self.copy_oam,
            band=self.band_palette is not None,
            overlay=overlay,
        )

"""The race: scrolling water and land, the window HUD, riders, spray and the arrow over the player.

Every BG tile number of the scrolling map belongs to exactly one class, per game type: the graphics
of a tile number are the same on all 8 circuits and on all 8 slalom courses, but circuits and
slaloms differ in the numbers $1B-$4B (tools/coursemap.py makes the table of what each number looks
like and where it appears). The palettes: water (the shallows beside the course), channel (the
deep water the race is run in, with its edges), jelly (the jellyfish; the dolphin is in the
water's blues), buoy, ramp (ramps, bridges, waterfalls and tunnels), minimap, rock. The hud palette
is for the window, all but the small map in it. raceart.py has the tiles that are drawn again.

Sprites: the racers' own (the player's boat and the three computer riders) get a palette each,
by racer, not by tile (Scene.riders); every other sprite has the palette of its tile number. The
first OBJ palette is the spray's: the game's spray emitter rewrites a sprite's attribute byte with
palette 0 every time it moves it.
"""

from scene_model import Scene, DesignError
import colors as c
import raceart


def span(first, last):
    return list(range(first, last + 1))


# the same graphics on circuits and slaloms
COMMON = {
    "water": span(0x04, 0x06) + span(0x0B, 0x0E),
    "buoy": span(0x07, 0x0A),
    # its fill, the start's fill and edge, and the checks drawn into it
    "channel": span(0x0F, 0x12) + span(0x17, 0x1A) + span(0xB9, 0xBC),
    # The two creatures of the block table at 4:$42E0, two cells by two each. Races place
    # them, practice never does.
    "jelly": span(0xBD, 0xC0),
    "dolphin": span(0xC1, 0xC4),
    "ramp": span(0x00, 0x03) + span(0x13, 0x16) + span(0x4C, 0x5F),
    "rock": span(0x60, 0x63),
    "whirlpool": span(0x64, 0x67),
    "minimap": span(0x68, 0x7F),
    # the ending writes its credits on a bar of ramp tile $02; no race was seen to show a letter
    "letters": span(0xC5, 0xFF),
    # the sprites' graphics share this VRAM; no map has been seen to use them
    "water too": span(0x88, 0xB8),
}
CIRCUIT = {
    "whirlpool in the deep": list(raceart.DEEP_WHIRLPOOL_TILES),
    "chevrons": list(raceart.CHEVRON_TILES),  # of the currents
    "chevrons in the deep": list(raceart.DEEP_CHEVRON_TILES),
    "ramp": span(0x1B, 0x22) + span(0x37, 0x3E) + span(0x42, 0x45) + span(0x4A, 0x4B),
    "under the billboards": span(0x3F, 0x41),  # their posts, in pale water
    "channel": span(0x23, 0x36),  # the edges between the channel and the shallows
}
SLALOM = {
    "ramp": span(0x1B, 0x2D) + span(0x31, 0x4B),
    "rope": list(raceart.ROPE_TILES),  # the red one between the gates
    "water too": span(0x80, 0x87),  # the circuits have art of their own there
}

# The sprites' tiles outside the racers' slots, checked against recordings by tools/spritetiles.py.
# SPRAY has the splash around a boat that starts or turns, SOLID the racers' places on the small map
# and a jumping boat's shadow. The position numbers ($C9-$CC) are in OTHER, the player's colors.
SPRAY = span(0x48, 0xB6) + [0xFF]
SOLID = [*raceart.PLACE_TILES, 0xFD]
ARROW = span(0xCD, 0xCF)
OTHER = [t for t in range(256) if t not in SPRAY + SOLID + ARROW]


HUD_PALETTE = 5  # In step with PANEL_PALETTE in common.inc


def owners(extra):
    """{tile number: class} for a game type; refuses a number in two classes or in none"""
    owner = {}
    for classes in (COMMON, extra):
        for name, tiles in classes.items():
            for t in tiles:
                if t in owner:
                    raise DesignError("race tile $%02X is in %s and %s" % (t, owner[t], name))
                owner[t] = name
    missing = [t for t in range(256) if t not in owner]
    if missing:
        raise DesignError("race tiles with no class: %s" % " ".join("$%02X" % t for t in missing))
    return owner


def tile_classes(s, extra):
    """gives every tile number 0-255 the palette of its class"""
    owner = owners(extra)
    for name in ("water", "channel", "jelly", "buoy", "ramp", "minimap", "rock"):
        if s.has_bg(name):  # without a palette of its own, it is on none of the courses
            s.tile_palette(name, [t for t in owner if owner[t] == name])
    water = ("water too", "dolphin", "whirlpool", "chevrons", "under the billboards")
    if s.has_bg("water"):
        s.tile_palette("water", [t for t in owner if owner[t] in water])
    else:
        s.tile_palette("channel", [t for t in owner if owner[t] in ("water", *water)])
    s.tile_palette("ramp", [t for t in owner if owner[t] == "letters"])


def race(name, extra, gametype, courses=None):
    """The slaloms have no creatures, and their deep water has a color to spare for the shallows'
    ripples: that leaves two palettes for the edges of the beams and ramps, which need the water's
    white and their own colors. Their gate markers have the small map's palette; the map shares the
    panel's, line by line (BandsCode in engine.asm). courses: the numbers of those without rocks,
    which leaves one more, for the rope."""
    when = dict(loader=0, state=0x0E, statmode=0, gametype=gametype)
    s = Scene(name, [dict(when, course=n) for n in courses] if courses else when)
    circuit = extra is CIRCUIT
    if circuit:
        s.bg("water", *c.WATER)
        s.bg("channel", *c.CHANNEL)
        s.bg("jelly", *c.JELLY)
    else:
        s.bg("cream edge", c.WATER[0], c.RAMP[0], *c.RAMP[2:])
        s.bg("channel", *c.CHANNEL[:3], c.WATER[1])
        s.bg("orange edge", c.WATER[0], *c.RAMP[1:])

    s.bg("buoy", *c.BUOY)
    s.bg("ramp", *c.RAMP)
    s.bg("hud", *c.HUD)
    if circuit:
        s.bg("minimap", *c.HUD_MAP)
    else:
        s.bg("gate", *c.RAMP[:2], c.CHANNEL[2], c.RAMP[3])
        s.band(*c.HUD_MAP)

    if courses:
        s.bg("rope", *c.WATER[:2], *c.BUOY[2:])
    else:
        s.bg("rock", *c.ROCK)
    if s.index("hud", s.bgpals) != HUD_PALETTE:
        raise DesignError("the window's palette is not where common.inc has it")

    # the scrolling map: attributes come with each tile the game writes
    tile_classes(s, extra)
    s.tile_art("buoy", raceart.buoys())
    if circuit:
        s.tile_art("channel", raceart.deep_whirlpool())
        s.tile_art("channel", raceart.deep_chevrons())
        s.tile_art("ramp", raceart.cream_rims())
    else:
        if courses:
            s.tile_palette("rope", raceart.ROPE_TILES)
        else:
            s.tile_art("buoy", raceart.rope())
        s.tile_art("channel", raceart.shallows())
        # BGP $04 and $18 of a fade show the black shade's ripples as light and dark; as light
        # things they are gone there
        s.fade_as("channel", 5, 1, 0)
        s.fade_as("channel", 3, 2, 0)
        for palette, art in raceart.edges().items():
            s.tile_art(palette, art)
        s.tile_art("gate", raceart.gates())
        # the water around the gates fades with the rest of the deep: BGP $14 and $18 show it light
        s.fade_as("gate", 4, 1, c.CHANNEL[1])
        s.fade_as("gate", 3, 1, c.CHANNEL[1])
        s.fade_as("gate", 3, 2, c.RAMP[2])
        if courses:
            s.fade_as("rope", 4, 1, c.BUOY[1])  # its own light is the ripples' blue

    # the window: the clock bar and the lights panel, and the small map's places while racing and on
    # PAUSE. The engine takes them back when other things stand there.
    s.paint("hud", window=True)
    if circuit:
        for x in (0, 16):
            s.paint("minimap", rect=(x, 3, x + 3, 8), window=True)

    # first, as the game's spray emitter rewrites an attribute byte with palette 0
    s.obj("wake", *c.WAKE)
    s.obj("marker", *c.MARKER)
    s.obj("solid", *c.SOLID)
    s.obj("player", *c.PLAYER)
    s.obj("com1", *c.COM1)
    s.obj("com2", *c.COM2)
    s.obj("com3", *c.COM3)

    # GOAL, the only OBP1 sprites: the game flashes them white and black through the register
    s.obj("goal", *c.GOAL, obp=1)
    # BGP $14, the pale step after a race, shows its ink as light: nearly white, like the sea
    s.fade_to("goal", 4, 1, c.GOAL_FADED)

    # Other things would nearly be gone there too. The places on the small map have only light
    # shades, all white in that step.
    for palette in ("hud", "band" if gametype else "minimap", "wake", "solid"):
        s.fade_as(palette, 4, 1, 3)
    land = ["ramp", "cream edge", "orange edge"] if gametype else ["ramp"]
    if not courses:
        land.append("rock")
    for palette in ("player", "com1", "com2", "com3", *land):
        s.fade_as(palette, 4, 1, 2)
    s.fade_as("solid", 4, 0, 1)
    s.sprites("wake", SPRAY)
    s.sprites("marker", ARROW)
    s.sprites("solid", SOLID)
    s.redraw_sprites(raceart.places())
    s.sprites("player", OTHER)
    s.riders("player", "com1", "com2", "com3")

    return s


SCENES = [
    race("race_circuit", CIRCUIT, gametype=0),
    race("race_slalom_no_rocks", SLALOM, gametype=1, courses=range(8, 13)),
    race("race_slalom", SLALOM, gametype=1),
]

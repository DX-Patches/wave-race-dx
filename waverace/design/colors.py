"""The colors, one set per kind of thing. Each is (white, light, dark, black): the colors for
the four DMG shades. Change one here to recolor everything that uses it, in every fade step."""

# One ink for all text: the game draws some numbers as sprites, and they must match the
# letters beside them whatever paper they stand on.
INK      = "#0a1e50"
HEADER   = ("#e8f4ff", "#8cc8ff", "#3c78c8", INK)
BODY     = ("#fff8e8", "#e8c888", "#a06830", INK)
BOX      = ("#f0ffe8", "#a8e090", "#388840", INK)
PICTURE  = ("#fff0f8", "#f0a0d0", "#a83878", "#380820")
MINIMAP  = ("#e8f0ff", "#90a8e0", "#4860a8", INK)
RECORDS  = ("#fffce0", "#e8d860", "#a08818", INK)

WATER    = ("#d0f0ff", "#58b0f8", "#2070d0", "#0c2c70")
CHANNEL  = ("#d0f0ff", "#3c88e8", "#1c50c8", "#0c2c70")   # the deep water the race is run in
JELLY    = ("#d0f0ff", "#ffa0d8", "#e048a8", "#701058")
BUOY     = ("#d0f0ff", "#ff8080", "#c01818", "#400000")   # its glint is the water's white
RAMP     = ("#fff0d8", "#ffb048", "#d06010", "#481800")
ROCK     = ("#f4f0e8", "#c8c0b0", "#8c8070", "#383028")
HUD      = ("#f8f8f0", "#c0c8d0", "#506080", INK)
HUD_MAP  = ("#f8f8f0", "#90a8e0", "#4860a8", INK)
PODIUM   = ("#fffdf0", "#e8c888", "#3c9048", INK)

CURSOR   = ("#ffffff", "#ffe060", "#d08000", INK)
RIDER    = ("#ffffff", "#ffc080", "#d04010", "#300800")
PLAYER   = ("#ffffff", "#ffb070", "#d04010", "#401000")   # the racers of a race: the player's own,
COM1     = ("#ffffff", "#80e078", "#209030", "#083010")   # then the three computer riders in
COM2     = ("#ffffff", "#ffe060", "#c09000", "#403000")   # racer order
COM3     = ("#ffffff", "#d0a0ff", "#7040c0", "#201040")
WAKE     = ("#ffffff", "#d8f0ff", "#a8e0ff", "#4890c8")
SOLID    = ("#ffffff", "#d04010", "#a8e0ff", INK)         # its light: the places on the small map
GOAL     = ("#ffffff", "#d8f0ff", "#a8e0ff", INK)
GOAL_FADED = "#90a8e0"      # its ink while the picture fades out after a race
MARKER   = ("#ffe860", "#ffe860", "#f0a020", "#583000")

DX_CREST   = "#ffffff"      # the DX mark on the title: the letters' tops and the wave's crest,
DX_WATER   = "#58b0f8"      # the letters' lower part and the water under the crest,
DX_OUTLINE = "#0a1e50"      # and the logo's own outline; the paper is the title's sea there
LOGO_FILL  = "#ffffff"      # the inside of the WAVE RACE letters

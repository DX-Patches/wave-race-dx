; Wave Race DX - color engine, assembled once per data bank (-D DX_BANK=n). The code before
; ENGINE_ROOM is identical in every bank, so a routine can switch to the bank holding the
; scene's data and keep running there.

INCLUDE "common.inc"

DEF KEY_SIZE        EQU 12
DEF LAST_UPDATE_LY  EQU 147     ; the background palettes take about 5 lines
DEF LAST_SEAM_LY    EQU 150     ; Game Select's seam takes under 3
DEF LAST_PANEL_LY   EQU 150     ; the panel's palette takes under one

DEF CYCLES_PER_LINE EQU 114
; Cycles from the hook to an entry's first VRAM write (what follows the last write need not fit
; in VBlank): traces show 330 and 410-426 per entry in all, about 80 of them the return.
DEF TILES_OVERHEAD  EQU 260
DEF ATTRS_OVERHEAD  EQU 340
DEF SAFETY          EQU 30

; Compares the next key byte with a game variable; $FF matches anything.
MACRO MatchKey
    ld a, [hl+]
    cp $FF
    jr z, .matched\@
    ld d, a
    ld a, [\1]
    cp d
    jr nz, .skip
.matched\@:
ENDM

; db: how many tiles of \2 cycles each fit in \1 cycles, from 0 to the 32 of one pass
MACRO TilesFit
    DEF fit = (\1) / (\2)
    IF fit < 0
        DEF fit = 0
    ENDC
    IF fit > 32
        DEF fit = 32
    ENDC
    db fit
ENDM

MACRO LoadHL
    ld a, [\1]
    ld l, a
    ld a, [\1 + 1]
    ld h, a
ENDM

; Writes one palette: each color index gets the color of the shade it has in the register. h and
; e = the palette's shade colors (8-byte aligned), c = the palette data port, \1 = the register's
; four shade offsets, \2 = the first index to write. Leaves h and e 8 further. Keeps d.
MACRO WritePalette
FOR i, \2, 4
    ld a, [\1 + i]
    or e
    ld l, a
    ld a, [hl+]
    ldh [c], a
    ld a, [hl]
    ldh [c], a
ENDR
    ld a, e
    add 8
    ld e, a
    jr nc, @ + 3
    inc h
ENDM

; The same for a sprite palette. Its color 0 is transparent and only skipped: with all four, eight
; palettes don't fit in what is left of VBlank.
MACRO WriteSpritePalette
    ldh [c], a
    ldh [c], a
    WritePalette \1, 1
ENDM

MACRO LoadRow
    ld a, [wRow]
    ld e, a
    ld a, [wRow + 1]
    ld h, a
ENDM

SECTION "dx engine {DX_BANK}", ROMX[$4000], BANK[DX_BANK]

    jp LcdOn
    jp Palettes
    jp Flush
    jp Sprites
    jp Drain
    jp LastPicture


; --- screen change ----------------------------------------------------------------------

; wLoader = which loader is turning the LCD on. Picks the scene for the screen that was just loaded
; and colors it while VRAM is free to write. With the LCD already on nothing was loaded and VRAM is
; closed in part of every frame: the current scene stays.
LcdOn:
    ldh a, [rLCDC]
    rlca
    ret c
    ld a, [wSceneBank]
    and a
    jr nz, .installed           ; since the first screen
    ld hl, BandsCode
    ld de, wBands
    ld b, BandsEnd - BandsCode
    call CopyCode
.installed:
    ld a, [wLoader]
    ld b, a
    ld hl, SceneKeys
    jr .try

.skip:
    pop hl
    ld de, KEY_SIZE
    add hl, de
.try:
    push hl
    ld a, [hl+]
    cp $FF
    jr z, .loaderOk
    cp b
    jr nz, .skip
.loaderOk:
    MatchKey wState
    MatchKey wStatMode
    MatchKey wSubState
    MatchKey wGameType
    MatchKey wRank
    MatchKey wUpperBGP
    MatchKey wLowerBGP
    MatchKey wCourse

    pop de
    ld a, [hl+]
    ld [wSceneBank], a
    ld a, [hl+]
    ld [wScene], a
    ld a, [hl]
    ld [wScene + 1], a
    ld a, [wSceneBank]
    ldh [hROMBank], a
    ld [rROMB], a
    jp ApplyScene               ; the same address in the scene's bank

ApplyScene:
    LoadHL wScene
    ld de, wBGCount
    ld b, SCENE_HEADER
.header:
    ld a, [hl+]
    ld [de], a
    inc de
    dec b
    jr nz, .header

    ld a, [wSceneFlags]
    and 1 << SCENE_BANDS
    rrca                        ; one palette more, 8 bytes
    ld b, a
    ld a, [wPalCount]
    add a
    add a
    add a
    add b
    ld [wLevelSize], a

    ; The title turns its STAT interrupt on some frames after its load, and a request from before
    ; that would run its two splits right after each other.
    ld a, [wState]
    ld hl, wSubState
    or [hl]
    jr nz, .notTitle
    dec a
    ldh [rLYC], a               ; no line; the title sets its own before the interrupt goes on
    ld hl, rIF
    res 1, [hl]

    ; The first picture may show before that, and without a split: the rider is out of sight in it.
    ld a, TITLE_SLIDE
    ldh [rSCX], a

.notTitle:
    ld hl, RamCopyCode
    ld de, wRamCopy
    ld b, RamCopyEnd - RamCopyCode
    call CopyCode
    ld a, BAND_MAP + 2
    ld [wPanelBand], a
    xor a
    ld [wBelowMap], a

    ldh a, [rBGP]
    push af
    ld a, [wSceneFlags]
    bit SCENE_HALVES, a
    jr z, .palettes

    ; one open world series alone does not turn the screen dark
    ld a, [wUpperBGP]
    ld b, a
    ld a, [wLowerBGP]
    cp b
    jr z, .screen
    ld a, $6C
.screen:
    ld [wScreenBGP], a          ; the first frame's split sets it before the next VBlank
    ldh [rBGP], a
.palettes:
    call PalRestart
    pop af
    ldh [rBGP], a
    call WriteBackground
    call WriteObjects

    ; attributes of both tilemaps go to VRAM bank 1
    ld a, 1
    ldh [rVBK], a
    ld a, [wSceneFlags]
    bit SCENE_DERIVE_BG, a
    jr z, .bgRle
    call DeriveBG
    jr .window

.bgRle:
    LoadHL wBgRle
    ld de, $9800
    call RleToVram
.window:
    LoadHL wWinRle
    ld de, $9C00
    call RleToVram
    call ApplyOverlay
    xor a
    ldh [rVBK], a

    ld a, [wSceneFlags]
    bit SCENE_HALVES, a
    call nz, SetUpHalves
    call Sprites                ; the sprites the loader left in the page, before the screen shows
    ld a, [wSceneFlags]
    bit SCENE_HALVES, a
    ret z
    jp SendSeam

; hl = source, de = destination, b = bytes
CopyCode:
    ld a, [hl+]
    ld [de], a
    inc de
    dec b
    jr nz, CopyCode
    ret

; hl = attribute bytes in the game's tilemap RLE: n,value = run; $80|n + n bytes = literal;
; 0 = end. de = destination.
RleToVram:
.next:
    ld a, [hl+]
    and a
    ret z
    bit 7, a
    jr nz, .literal
    ld b, a
    ld a, [hl+]
    push hl
    ld h, d
    ld l, e
    srl b                       ; two cells at a time, an odd one first
    jr nc, .run
    ld [hl+], a
    jr z, .ran
.run:
    ld [hl+], a
    ld [hl+], a
    dec b
    jr nz, .run
.ran:
    ld d, h
    ld e, l
    pop hl
    jr .next

.literal:
    and $7F
    ld b, a
.copy:
    ld a, [hl+]
    ld [de], a
    inc de
    dec b
    jr nz, .copy
    jr .next

; wOverlay's records are count (0 ends the list), VRAM bank, destination (2 bytes), then count
; bytes: tile data in bank 1, tile numbers in bank 0 and attributes in bank 1. A race's tiles are
; blocks for the DMA (DMA_RECORD).
ApplyOverlay:
    LoadHL wOverlay
.record:
    ld a, [hl+]
    and a
    ret z
    ld b, a
    inc a
    jr z, .dma
    ld a, [hl+]
    ldh [rVBK], a
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    ld a, b
    and 7
    jr nz, .copy

.eight:                         ; tile data, most of it: the LCD is off for as long as this takes
REPT 8
    ld a, [hl+]
    ld [de], a
    inc de
ENDR
    ld a, b
    sub 8
    ld b, a
    jr nz, .eight
    jr .record

.copy:
    ld a, [hl+]
    ld [de], a
    inc de
    dec b
    jr nz, .copy
    jr .record

.dma:                           ; bank 1 is still the one that is mapped
    ld a, [hl+]
    ld b, a
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a
    ld a, [hl+]
    push hl
    ld h, [hl]
    ld l, a
    call SendBlocks
    pop hl
    inc hl
    jr .record

; Gives every cell of the $9800 map the attribute its tile has in the scene's tile table. Called
; with VRAM bank 1 selected; reads the tile numbers from bank 0 a row at a time.
DeriveBG:
    ld de, $9800
.row:
    xor a
    ldh [rVBK], a
    ld hl, wDeriveRow
    ld c, 32
    ld a, [wTileTable]
    ld b, a

.look:
    ld a, [de]
    inc de
    push de
    ld e, a
    ld d, b
    ld a, [de]
    pop de
    ld [hl+], a
    dec c
    jr nz, .look
    ld a, e
    sub 32
    ld e, a
    ld a, d
    sbc 0
    ld d, a
    ld a, 1
    ldh [rVBK], a
    ld hl, wDeriveRow
    ld c, 32

.store:
    ld a, [hl+]
    ld [de], a
    inc de
    dec c
    jr nz, .store
    ld a, d
    cp $9C
    jr nz, .row
    ret


; --- Game Select ------------------------------------------------------------------------

; hl = source, de = destination in VRAM, b = 16-byte blocks - 1
SendBlocks:
    ld c, LOW(rHDMA1)
    ld a, h
    ldh [c], a
    inc c
    ld a, l
    ldh [c], a
    inc c
    ld a, d
    ldh [c], a
    inc c
    ld a, e
    ldh [c], a
    inc c
    ld a, b
    ldh [c], a
    ret

; de = offset (HALVES_*) -> hl = that part of the scene's data
HalvesData:
    LoadHL wHalves
    add hl, de
    ret

SetUpHalves:
    ld a, [wHalfSCX]
    ld [wShownSCX], a
    ld a, [wHalfSCX + 1]
    ld [wShownSCX + 1], a

    ; rows 10-17, the last one first, each one row down
    ld hl, $9800 + (SEAM_ROW + 7) * 32
.row:
    ld d, h
    ld e, l
    ld bc, 32
    add hl, bc
    call RowTiles
    ld bc, -3 * 32
    add hl, bc
    ld a, l
    cp LOW($9800 + (SEAM_ROW - 1) * 32)
    jr nz, .row

    ld de, HALVES_TOP
    call HalvesData
    ld de, $9800 + TOP_ROW * 32
    ld b, 1
    call SendBlocks
    ld de, HALVES_BOTTOM
    call HalvesData
    ld de, $9800 + BOTTOM_ROW * 32
    ld b, 1
    call SendBlocks

    ld hl, $9800 + CIRCUIT_ROW * 32
    ld bc, CIRCUIT_SIDES
    call FrameSides
    ld hl, $9800 + SLALOM_ROW * 32
    ld bc, SLALOM_SIDES
    call FrameSides

    ld a, 1
    ldh [rVBK], a
    ld de, HALVES_TILES
    call HalvesData
    ld de, $9000 + FIRST_TILE * 16
    ld b, FRAME_TILES - 1
    call SendBlocks
    ld de, HALVES_STAMPS
    call HalvesData
    ld d, h
    ld e, l
    ld hl, wStamps
    call RowTiles
    ld a, $FF
    ld [wSeamKey], a            ; nothing is built yet

    ; The game keeps the tiles of a picture whose world series is open in negative. On a screen that
    ; is not dark they take the next palette.
    ld a, [wUpperBGP]
    ld b, a
    ld a, [wLowerBGP]
    cp b
    jr z, .done
    ld hl, $9800 + CIRCUIT_ROW * 32 + PICTURE_COLUMN
    jr nc, .negative
    ld hl, $9800 + SLALOM_ROW * 32 + PICTURE_COLUMN
.negative:
    ld a, [hl]
    inc a
    ld de, 32 - 8
    ld b, PICTURE_ROWS

.pictureRow:
REPT 8
    ld [hl+], a
ENDR
    add hl, de
    dec b
    jr nz, .pictureRow

.done:
    xor a
    ldh [rVBK], a
    ret

; hl = the first of six map rows, b, c = the left and right side of a picture's frame. Puts both in,
; and those of the class lists.
FrameSides:
    ld e, 6
.row:
    ld [hl], LIST_LEFT
    ld a, l
    add 10
    ld l, a
    ld [hl], b
    add 9
    ld l, a
    ld [hl], c
    add 10
    ld l, a
    ld [hl], LIST_RIGHT
    add 3
    ld l, a
    jr nc, .next
    inc h
.next:
    dec e
    jr nz, .row
    ret

; a = a sprite page, $C1 or $C2 -> hl = the scrolls that go with it
PageSCX:
    and 2
    add LOW(wPageSCX)
    ld l, a
    ld h, HIGH(wPageSCX)
    ret

; Every VBlank: what goes with the sprite page that is shown now.
HalvesVBlank:
    xor a
    ldh [rSCY], a               ; undoes LowerHalf's, as the game expects 0 between its splits
    ld a, [wDmaPage]
    ld b, a
    call PageSCX
    ld a, [hl+]
    ld [wShownSCX], a
    ld a, [hl]
    ld [wShownSCX + 1], a

    ld a, [wSeamFor]
    cp b
    ret nz
    ldh a, [rLY]
    cp 144
    ret c
    cp LAST_SEAM_LY + 1
    ret nc

; The frame tiles that go with the selection, and the seam.
SendSeam:
    xor a
    ld [wSeamFor], a
    inc a
    ldh [rVBK], a
    LoadHL wFrameTiles
    ld de, $9000
    ld b, CHANGING_TILES - 1
    call SendBlocks

    ld hl, wSeam + 64
    ld de, $9800 + SEAM_ROW * 32
    ld b, 3
    call SendBlocks
    xor a
    ldh [rVBK], a
    ld hl, wSeam
    ld b, 3
    jp SendBlocks

; d = the sprite page in the making -> b = the picture its selection frame is on (PICKED_*). With
; the picture's world series open, the frame's sprites take their second palette.
Picked:
    ld e, 0
    ld a, [de]
    ld b, a
    and a
    ret z                       ; no frame before the game's first pass, nor after a class list
    ld a, [wGameType]
    ld c, a
    inc a
    ld b, a
    ld a, [wMode]
    and a
    ret nz
    ld hl, wOpenClasses
    ld a, l
    add c
    ld l, a
    bit 3, [hl]
    ret z
    inc b
    inc b
    ld h, d
    ld l, 3
    ld c, FRAME_SPRITES

.sprite:
    inc [hl]
    ld a, l
    add 4
    ld l, a
    dec c
    jr nz, .sprite
    ret

; d = the sprite page in the making. Builds the seam for it: the lower edge of circuit's frame, the
; upper edge of slalom's, and over them the edge of the picked one, which reaches into both halves.
BuildSeam:
    push de
    call Picked
    pop de
    ld hl, wSeamKey
    ld a, [hl+]
    cp b
    jr nz, .build
    ld a, [wHalfSCX]
    cp [hl]
    jr nz, .build
    inc hl
    ld a, [wHalfSCX + 1]
    cp [hl]
    jr nz, .build
    ld a, [wSeamFor]
    and a
    ret z                       ; it is in VRAM
    ld a, d
    ld [wSeamFor], a
    ret

.build:
    push de
    xor a
    ld [wSeamFor], a
    ld hl, wSeamKey
    ld a, b
    ld [hl+], a
    ld a, [wHalfSCX]
    ld [hl+], a
    ld c, a
    ld a, [wHalfSCX + 1]
    ld [hl], a
    sub c
    sra a
    sra a
    sra a
    ld c, a                     ; c = how many cells slalom is to the left of circuit
    push bc
    LoadHL wHalves
    ld de, CHANGING_SIZE
    inc b
    jr .picked

.tiles:
    add hl, de
.picked:
    dec b
    jr nz, .tiles
    ld a, l
    ld [wFrameTiles], a
    ld a, h
    ld [wFrameTiles + 1], a

    ld de, HALVES_SEAM
    call HalvesData
    ld d, h
    ld e, l
    ld hl, wSeam
REPT 4
    call RowTiles
ENDR
    pop bc

    ; the upper half
    ld a, PANEL_COLUMN
    sub c
    ld l, a
    ld a, STAMP_SLALOM
    call Stamp
    ld l, PANEL_COLUMN
    ld a, STAMP_CIRCUIT
    call Stamp

    ; the lower half: no list line right below circuit
    ld a, 32 + PANEL_COLUMN
    add c
    ld l, a
    ld a, STAMP_BLANK
    call Stamp
    ld a, c
    and a
    ld a, STAMP_SLALOM
    jr nz, .slalom
    ld a, STAMP_SLALOM_LOW
.slalom:
    ld l, 32 + PANEL_COLUMN
    call Stamp

    ld a, [wSeamKey]
    and a
    jr z, .done
    rra
    jr nc, .slalomPicked
    ld l, PANEL_COLUMN
    call StampPicked
    ld a, 32 + PANEL_COLUMN
    add c
    jr .last

.slalomPicked:
    ld l, 32 + PANEL_COLUMN
    call StampPicked
    ld a, PANEL_COLUMN
    sub c
.last:
    ld l, a
    call StampPicked
.done:
    pop de
    ld a, d
    ld [wSeamFor], a
    ret

StampPicked:
    ld a, [wSeamKey]
    add STAMP_PICKED

; a = STAMP_*, l = the first of a picture's ten cells in wSeam. Keeps c.
Stamp:
    add a
    add a
    add LOW(wStamps)
    ld e, a
    ld d, HIGH(wStamps)
    ld h, HIGH(wSeam)
    ld a, [de]
    ld b, a
    inc e
    ld a, [de]
    ld [hl+], a
    inc e
    ld a, [de]
REPT 8
    ld [hl+], a
ENDR
    inc e
    ld a, [de]
    ld [hl+], a
    ld a, l
    add 2 * 32 - 10
    ld l, a
    ld a, b
REPT 10
    ld [hl+], a
ENDR
    ret


; --- palettes ---------------------------------------------------------------------------

; Called every VBlank. After BGP/OBP0/OBP1 change, the shades are worked out in one VBlank, all
; background palettes written in the next (no frame mixes old and new), the sprite palettes in the
; one after. Each step is long, so it only starts early in VBlank.
Palettes:
    ld a, [wSceneFlags]
    bit SCENE_HALVES, a
    call nz, HalvesVBlank
    ld a, [wState]
    cp STATE_FADE
    call z, FadingPanel

    ldh a, [rLY]
    cp 144
    ret c
    cp LAST_UPDATE_LY + 1
    ret nc
    ld hl, wTarget
    ldh a, [rBGP]
    cp [hl]
    jp nz, PalRestart
    inc hl
    ldh a, [rOBP0]
    cp [hl]
    jp nz, PalRestart
    inc hl
    ldh a, [rOBP1]
    cp [hl]
    jp nz, PalRestart

    ld a, [wCursor]
    and a
    jr z, WriteBackground
    ld hl, wPalCount
    cp [hl]
    ret z                       ; everything is written
    inc a                       ; FADE_READY?
    jp nz, WriteObjects
    ; fall through

; A race and the podium fade out in one step, or the boats would stay bright for a frame on the
; paler water. All palettes from wFadeColors take no longer than the backgrounds from the tables.
WriteFade:
    ld a, $80
    ldh [rBCPS], a
    ldh [rOCPS], a
    ld hl, wFadeColors
    ld a, [wBGCount]
    ld b, a
    ld c, LOW(rBCPD)
    call .palettes
    ld a, [wBGCount]
    ld b, a
    ld a, [wPalCount]
    ld [wCursor], a
    sub b
    ld b, a
    ld c, LOW(rOCPD)
    call .palettes
    jr BandPalettes

.palettes:
REPT 8
    ld a, [hl+]
    ldh [c], a
ENDR
    dec b
    jr nz, .palettes
    ret

; A race fades out. When text has replaced the small map at the left of the window, its cells take
; the panel's palette there too, so a line fades in one color.
FadingPanel:
    ld a, [wSceneFlags]
    ld b, a
    rra
    ret nc                      ; SCENE_DERIVE_BG: only a race has a map of tiles
    ld hl, PANEL_MAP
    ld a, [hl]
    sub MAP_TILES
    cp MAP_TILES_END - MAP_TILES
    ret c
    bit SCENE_BANDS, b
    jp z, PanelPalette
    ld a, BAND_PANEL + 2
    ld [wPanelBand], a
    ret

; Writes every background palette; the cursor then stands at the first sprite palette.
WriteBackground:
    ld a, $80
    ldh [rBCPS], a              ; palette 0, the index counts up by itself
    LoadRow
    ld a, [wBGCount]
    ld b, a
    ld c, LOW(rBCPD)

.palette:
    WritePalette wOffsets, 0
    dec b
    jr nz, .palette
    ld a, [wBGCount]
    ld [wCursor], a
    ld a, e
    ld [wRow], a
    ld a, h
    ld [wRow + 1], a
    ; fall through

; wRow = the first sprite palette's.
BandPalettes:
    ld a, [wSceneFlags]
    bit SCENE_BANDS, a
    ret z

    ; Such a scene has all eight palettes of each kind, and the map's colors after them. This is
    ; not VRAM: it may go on after VBlank.
    ld de, wBandColors
    ld bc, 8 * 8
    call BandColors
    ld bc, (PANEL_PALETTE - 8) * 8

; bc = how far a palette is from wRow. Copies its four background colors to de, by index.
BandColors:
    LoadHL wRow
    add hl, bc
    ld b, h
    ld c, l
    ld hl, wOffsets
    ; fall through

; bc = a palette's row in the fade tables, hl = the shade offsets of its register. Copies its four
; colors to de (8-byte aligned), by index. Leaves bc and de 8 further.
PaletteColors:
    ld a, [hl+]
    push hl
    or c
    ld l, a
    ld h, b
    ld a, [hl+]
    ld [de], a
    inc e
    ld a, [hl]
    ld [de], a
    inc e
    pop hl
    ld a, e
    and 7
    jr nz, PaletteColors
    ld a, c
    add 8
    ld c, a
    ret nc
    inc b
    ret

; Writes every sprite palette, each through the register its sprites use.
WriteObjects:
    ld a, $80
    ldh [rOCPS], a
    LoadRow
    ld a, [wPalCount]
    ld b, a
    ld a, [wBGCount]
    sub b
    cpl
    inc a
    ld b, a                     ; b = sprite palettes
    ld c, LOW(rOCPD)
    ld a, [wObp1Mask]
    ld d, a                     ; one bit per palette, lowest first

.palette:
    srl d
    jr c, .obp1
    WriteSpritePalette wOffsets + 4
    jr .next

.obp1:
    WriteSpritePalette wOffsets + 8
.next:
    dec b
    jr nz, .palette
    ld a, [wPalCount]
    ld [wCursor], a
    ret

; Takes the registers as they are now as the target: works out the shade offsets and the fade
; level, and points wRow at that level's tables.
PalRestart:
    ldh a, [rBGP]
    ld [wTarget], a
    ld hl, wOffsets
    call MakeOffsets
    ld a, 6
    sub c                       ; fade level: how far the shades have fallen below their normal sum
    jr nc, .level
    xor a
.level:
    push af
    ldh a, [rOBP0]
    ld [wTarget + 1], a
    call MakeOffsets
    ldh a, [rOBP1]
    ld [wTarget + 2], a
    call MakeOffsets
    LoadHL wLevels
    pop af
    and a
    jr z, .rowDone
    ld b, a
    ld a, [wLevelSize]
    ld e, a
    ld d, 0

.up:
    add hl, de
    dec b
    jr nz, .up
.rowDone:
    ld a, l
    ld [wRow], a
    ld a, h
    ld [wRow + 1], a
    xor a
    ld [wCursor], a
    ld a, [wState]
    cp STATE_FADE
    ret nz
    ; fall through

; Every color of the scene's palettes, for WriteFade. It takes up to 20 lines, at the end of the
; VBlank handler, so the Timer and a linked console may interrupt it.
FadeColors:
    ei
    ld b, h                     ; hl is wRow still
    ld c, l
    ld de, wFadeColors
    ld a, [wBGCount]

.background:
    push af
    ld hl, wOffsets
    call PaletteColors
    pop af
    dec a
    jr nz, .background
    ld a, c
    ld [wRow], a
    ld a, b
    ld [wRow + 1], a
    ld a, [wObp1Mask]

.sprites:
    ld hl, wOffsets + 4
    rra
    jr nc, .colors
    ld l, LOW(wOffsets + 8)
.colors:
    push af
    call PaletteColors
    ld a, [wPalCount]
    add a
    add a
    add a
    sub e                       ; bytes to go
    ld l, a
    pop af
    inc l
    dec l
    jr nz, .sprites
    ld a, FADE_READY
    ld [wCursor], a
    ret

; a = register value. Stores shade * 2 for each of its four indexes at hl, and returns the sum
; of the four shades in c.
MakeOffsets:
    ld e, a
    ld c, 0
    ld b, 4
.next:
    ld a, e
    and 3
    ld d, a
    add c
    ld c, a
    ld a, d
    add a
    ld [hl+], a
    srl e
    srl e
    dec b
    jr nz, .next
    ret


; --- sprites ----------------------------------------------------------------------------

; The game keeps racer r's six sprites at OAM entries 6r to 6r+5 (the emitter at $1C0B reads the
; addresses from a table at 1:$67C5); which racer is the player varies, see wPlayer.
DEF RACERS          EQU 4
DEF RACER_SPRITES   EQU 6

; wRiderPal = the OBJ palette of each racer: the player's racer gets the scene's first rider
; palette, the others the COM riders' in racer order. First byte $FF: every sprite is colored by
; its tile (a scene without rider palettes).
RiderPalettes:
    ld a, [wRiders]
    inc a
    jr nz, .racers
    ld a, $FF
    ld [wRiderPal], a
    ret

.racers:
    ld a, [wPlayer]
    and 3
    ld c, a
    ld hl, wRiderPal
    ld de, wRiders + 1
    ld b, 0
.racer:
    ld a, b
    cp c
    jr nz, .com
    ld a, [wRiders]
    jr .set

.com:
    ld a, [de]
    inc de
.set:
    ld [hl+], a
    inc b
    ld a, b
    cp RACERS
    jr nz, .racer
    ret

; Colors the OAM page the DMA shows and, when the main loop flips pages, the one it will show next,
; so a page is colored before it is ever shown.
Sprites:
    ld a, [wSceneFlags]
    bit SCENE_COPY_OAM, a
    jp nz, CopySprites
    call RiderPalettes
    ld a, [wDmaPage]
    ld h, a
    call ColorPage
    ld a, [wVBlankFlags]
    rla
    ret nc                      ; the title and menus use one page
    ld a, [wDmaPage]
    inc a
    cp $C3
    jr nz, .next
    ld a, $C0
.next:
    ld h, a

; h = page. The racers' sprites (entries 0-23) get their racer's OBJ palette, the others the one
; their tile has. Bit 3 is cleared and bits 4-7 stay: the game only ever reads bit 4.
ColorPage:
    ld a, [wRiderPal]
    inc a
    ld l, 2                     ; the tile of the first sprite
    jr z, .tiles
    ld l, 3                     ; the attribute of the first sprite
    ld de, wRiderPal
    ld c, RACERS

.racer:
    ld a, [de]
    inc de
    ld b, a
REPT RACER_SPRITES
    ld a, [hl]
    and $F0
    or b
    ld [hl], a
    ld a, l
    add 4
    ld l, a
ENDR
    dec c
    jr nz, .racer
    dec l                       ; the tile of the first sprite that is not a racer's
.tiles:
    ld a, [wSprites]
    ld b, a

.sprite:
    call ColorEntry
    ld a, l
    cp 162
    jr nz, .sprite
    ret

; hl = the tile of an OAM entry, b = high byte of the sprite table. Gives the entry its tile's OBJ
; palette (bit 4 of the attribute picks OBP1, the table's high nibble); hl ends at the next tile.
ColorEntry:
    ld a, [hl+]
    ld c, a
    ld a, [hl]
    and $10
    ld a, [bc]
    jr z, .obp0
    swap a
.obp0:
    and 7
    ld c, a
    ld a, [hl]
    and $F0
    or c
    ld [hl], a
    ld a, l
    add 3
    ld l, a
    ret

; Copies the game's sprites, colored, to the race's second or third page, whichever is not shown,
; and shows it: the DMA never catches the game half way through moving a figure.
CopySprites:
    ld a, [wSprites]
    ld b, a
    ld hl, GAME_OAM
    ld de, GAME_OAM + $100
    ld a, [wDmaPage]
    cp d
    jr nz, .sprite
    inc d
.sprite:
REPT 3
    ld a, [hl+]
    ld [de], a
    inc e
ENDR
    ld c, a
    ld a, [hl]
    and $10
    ld a, [bc]
    jr z, .obp0
    swap a
.obp0:
    and 7
    ld c, a
    ld a, [hl+]
    and $F0
    or c
    ld [de], a
    inc e
    ld a, e
    cp 160
    jr nz, .sprite

    ld a, [wSceneFlags]
    bit SCENE_BEHIND, a
    call nz, SpritesBehind
    ld a, d
    call PageSCX
    ld a, [wHalfSCX]
    ld [hl+], a
    ld a, [wHalfSCX + 1]
    ld [hl], a
    ld a, [wSceneFlags]
    bit SCENE_HALVES, a
    call nz, BuildSeam
    ld a, d
    ld [wDmaPage], a
    ret

; d = page. The game leaves OAM entries 34-39 empty after a class. There they show the VRAM bank 1
; art of a tile, behind the sprite with that tile, for a figure that needs a fourth color.
DEF FIRST_BEHIND    EQU 34 * 4
SpritesBehind:
    ld h, d
    ld l, 2                     ; the tile of the first sprite
    ld e, FIRST_BEHIND
.sprite:
    ld c, [hl]
    ld a, [bc]
    rla
    jr nc, .next
    dec l
    dec l
REPT 3
    ld a, [hl+]
    ld [de], a
    inc e
ENDR
    ld a, [hl]
    ld [de], a                  ; turned like the one in front
    dec l
    and $10
    ld a, [bc]
    jr nz, .palette
    swap a                      ; the half of the entry that the sprite in front does not use
.palette:
    and 7
    or 8
    ld c, a
    ld a, [de]
    and $F0
    or c
    ld [de], a
    inc e

.next:
    ld a, l
    add 4
    ld l, a
    cp FIRST_BEHIND + 2
    jr nz, .sprite
    ret


; --- VRAM queue -------------------------------------------------------------------------

; Replaces the game's flush of the VRAM write queue (the caller has checked it is not empty).
; An entry is [flags|count, src, dst], flags bit 7 = a column (step $20). Writes as many tiles
; (and, in the scrolling map, their attributes) as fit before VBlank ends; the rest stays queued.
Flush:
    call .queue

    ; the original has written the whole queue by the end of a flush: see Drain
    ld a, [wQCount]
    ld [wQDeferred], a
    ret

; On PAUSE and TIME OVER the small map stands at the right of the race's window, and after GOAL a
; board of lamps, which takes the panel's palette just before its first row is written.
.window:
    ld a, l
    cp LOW(PANEL_MAP)
    jr nz, .noAttrs
    ld a, h
    cp HIGH(PANEL_MAP)
    jr nz, .noAttrs
    push hl
    ld hl, BOARD
    add hl, de
    ld a, [hl]
    sub LAMP
    cp LOW(BOARD_DARK + 1 - LAMP)
    call c, LampBoard
    pop hl
    jr .noAttrs

.queue:
.next:
    ld a, [wQCount]
    and a
    ret z
.entry:
    ld hl, wQRing
    ld a, [wQRead]
    add l
    ld l, a                     ; the ring never carries over a page
    ld a, [hl+]
    ld b, a                     ; flags | count
    ld a, [hl+]
    ld e, a
    ld a, [hl+]
    ld d, a                     ; de = source
    ld a, [hl+]
    ld h, [hl]
    ld l, a                     ; hl = destination
    ld a, b
    and $7F
    jp z, .finished             ; an empty entry
    ld c, a                     ; c = tiles in the entry

    ; b = kind of pass: bit 0 = attributes as well (the $9800 map, when the scene has a tile
    ; table), bit 1 = column, bit 2 = the tiles come from the ROM bank window
    ld a, b
    rlca
    ld b, 0
    jr nc, .row
    ld b, 2
.row:
    ld a, h
    sub $98
    cp 4
    jr nc, .window
    ld a, [wTileTable]
    and a
    jr z, .noAttrs
    inc b
.noAttrs:
    ld a, d
    sub $40
    cp $40
    jr nc, .fromRam
    set 2, b
.fromRam:
    ; a = how many tiles to write now: those of the entry, or as many as fit
    ldh a, [rLCDC]
    rlca
    ld a, 32
    jr nc, .counted             ; LCD off: only the size of one pass limits
    ldh a, [rLY]
    sub 144
    ret c                       ; not in VBlank
    rlca
    rlca
    rlca
    or b
    push hl
    ld l, a
    ld h, HIGH(TilesThatFit)
    ld a, [hl]
    pop hl

.counted:
    cp c
    jr c, .count
    ld a, c
.count:
    and a
    ret z
    ld [wFlushNow], a
    ld a, c
    ld [wFlushLeft], a
    ld a, b
    ld [wFlushKind], a
    push de                     ; the source, for queuing what is left
    bit 2, b
    jr z, .tiles

    ; a string in ROM is copied first, out of the bank the game had mapped, since the code
    ; and tables of this one are in the way
    push hl
    ld h, d
    ld l, e
    ld de, wRomBuf
    ld a, [wFlushNow]
    ld c, a
    ld a, [wCallerBank]
    call wRamCopy
    ld de, wRomBuf
    pop hl
    ld a, [wFlushKind]
    ld b, a
.tiles:
    bit 0, b
    jr nz, .withAttrs
    bit 1, b
    ld a, [wFlushNow]
    jr nz, .column
    call PassRowTiles
    jr .retire

.column:
    call PassColTiles
    jr .retire

.withAttrs:
    push hl                     ; the destination, for the attributes
    ld a, e
    ld [wFlushRead], a
    ld a, d
    ld [wFlushRead + 1], a
    bit 1, b
    ld a, [wFlushNow]
    jr nz, .colTiles
    call PassRowTiles
    jr .tilesDone

.colTiles:
    call PassColTiles
.tilesDone:
    ld a, 1
    ldh [rVBK], a
    pop hl
    ld a, [wFlushRead]
    ld e, a
    ld a, [wFlushRead + 1]
    ld d, a
    ld a, [wFlushKind]
    bit 1, a
    ld a, [wFlushNow]
    jr nz, .colAttrs
    call PassRowAttrs
    jr .attrsDone

.colAttrs:
    call PassColAttrs
.attrsDone:
    xor a
    ldh [rVBK], a
.retire:                        ; hl = the destination of what is left
    pop de                      ; the source the entry had
    ld a, [wFlushNow]
    ld c, a
    ld a, [wFlushLeft]
    sub c
    jr z, .finished
    push hl
    ld b, a                     ; some of the entry is left: queue it as it now is
    ld hl, wQRing
    ld a, [wQRead]
    add l
    ld l, a
    ld a, [hl]
    and $80
    or b
    ld [hl+], a
    ld a, e
    add c
    ld [hl+], a
    ld a, d
    adc 0
    ld [hl+], a
    pop bc
    ld a, c
    ld [hl+], a
    ld [hl], b
    jp .next

.finished:
    ld hl, wQRead
    ld a, [hl]
    add QUEUE_ENTRY
    cp QUEUE_SIZE
    jr c, .advance
    xor a
.advance:
    ld [hl], a
    ld hl, wQCount
    dec [hl]
    ret z
    jp .entry

LampBoard:
    ld a, [wTileTable]
    and a
    ret z
    ld a, BAND_PANEL + 2
    ld [wPanelBand], a
    push de
    ld hl, PANEL_MAP + BOARD
    call PanelPalette
    pop de
    ret

; hl = the first of 4 x 6 cells in the window. Gives them the panel's palette. In a fade the
; palettes are written after it in the same VBlank, and only just in time.
PanelPalette:
    ldh a, [rLY]
    sub 144
    cp LAST_PANEL_LY + 1 - 144
    ret nc                      ; no tile fits then either: a queued row comes again
    ld a, 1
    ldh [rVBK], a
    ld a, PANEL_PALETTE
    ld de, 32 - 3
REPT 6
    ld [hl+], a
    ld [hl+], a
    ld [hl+], a
    ld [hl], a
    add hl, de
ENDR
    xor a
    ldh [rVBK], a
    ret

; b = rIE for the load, set before the return, which leaves the interrupts off. The title comes with
; STAT on and keeps its splits, or its last picture has no rider. In the last lines none may run at
; all: a tick of the music can last into the next picture.
LastPicture:
    di
    ld a, [wStatMode]
    cp STAT_MENUS
    jr nz, .others
    ld a, [wTitleSplit]
    cp TITLE_FIRST_SPLIT
    jr nc, .picture

.others:
    ld a, b                     ; Game Select comes with STAT on, too
    ldh [rIE], a
.picture:
    ei
    nop
    di
    ldh a, [rLY]
    cp LCD_OFF_LY - 2
    jr c, .picture

.last:
    cp LCD_OFF_LY
    jr nc, .over
    ldh a, [rLY]
    jr .last

.over:
    ld a, b
    ldh [rIE], a
    ret

; The game is about to load a screen with the LCD off. The original has written the whole queue
; by then; what Flush left for a later VBlank is written now, or it would land on the new screen.
Drain:
    ; The title can be left while VBlank goes on, with its request already served. Without another for
    ; the end of the load, the next screen's first picture would have the title's sprites.
    ld a, [wState]
    and a
    jr nz, .page
    ld hl, rIF
    set 0, [hl]                 ; IE_VBLANK
.page:
    ld a, [wSceneFlags]
    bit SCENE_COPY_OAM, a
    jr z, .scroll
    ld a, HIGH(GAME_OAM)        ; what the game expects
    ld [wDmaPage], a
.scroll:
    ld a, [wSceneFlags]
    bit SCENE_HALVES, a
    jr z, .queue
    xor a
    ldh [rSCY], a               ; LowerHalf's scroll must not reach the next screen
.queue:
    ld a, [wQDeferred]
    ld b, a
    xor a
    ld [wQDeferred], a
    ld a, [wQCount]
    sub b
    ret c
    ld c, a                     ; entries queued since that flush: they stay queued
    ld a, b
    and a
    ret z
    ld [wQCount], a
    ld a, VBLANK_BANK
    ld [wCallerBank], a         ; the strings of those entries are in the bank that flush had
    push bc
    call Flush
    pop bc
    ld a, c
    ld [wQCount], a
    ret

; Tiles that fit between each line of VBlank and its end, per kind of pass (see Flush): row, row
; with attributes, column, column with attributes, each again for a string in ROM (+10 cycles a
; tile).
    ds align[8], 0              ; the flush indexes the table with a byte
TilesThatFit:
FOR ly, 144, 154
    DEF cycles = (153 - ly) * CYCLES_PER_LINE - SAFETY
    TilesFit cycles - TILES_OVERHEAD, 6
    TilesFit cycles - ATTRS_OVERHEAD, 15
    TilesFit cycles - TILES_OVERHEAD, 8
    TilesFit cycles - ATTRS_OVERHEAD, 24
    TilesFit cycles - TILES_OVERHEAD, 16
    TilesFit cycles - ATTRS_OVERHEAD, 25
    TilesFit cycles - TILES_OVERHEAD, 18
    TilesFit cycles - ATTRS_OVERHEAD, 34
ENDR

; Runs from WRAM, so it can map another bank and still be there to map this one back.
; a = bank to read, hl = source, de = destination, c = bytes (not 0).
RamCopyCode:
    ld b, a
    ldh a, [hROMBank]
    push af
    ld a, b
    ldh [hROMBank], a           ; the shadow first: an interrupt in between restores the right bank
    ld [rROMB], a

.copy:
    ld a, [hl+]
    ld [de], a
    inc de
    dec c
    jr nz, .copy
    pop af
    ldh [hROMBank], a
    ld [rROMB], a
    ret
RamCopyEnd:

; The last part of the game's race interrupt, which has just set WX and LYC; in WRAM, as any bank
; may be mapped. A slalom's small map has two colors more than its paper and ink, and no palette is
; free for them: on its lines they take the place of the panel's grays.
BandsCode:
    ld a, [wBelowMap]
    and a
    jr nz, .below
    ld hl, wSplit
    ld a, [hl]
    inc a
    cp 3
    jr c, .next
    xor a
.next:
    ld [hl], a
    cp 2
    ret nz                      ; not the one above the map
    ld a, [wSceneFlags]
    bit SCENE_BANDS, a
    ret z
    ldh a, [rLCDC]
    bit 5, a
    ret z                       ; no window in this frame
    dec [hl]                    ; the same pair once more below the map
    ld a, BAND_END
    ldh [rLYC], a
    ldh a, [rWX]
    ld [wBelowMap], a
    ld a, [wPanelBand]
    ld l, a
    ld b, BAND_START
    ldh a, [rBGP]
    cp RACE_BGP
    jr nz, .line                ; the ink fades too, and the panel's goes on until there
    ld b, 0
    jr .line
; Two lines early, to be in time for the clock bar: its last digit is gray.
.below:
    ldh [rWX], a                ; the main loop may have changed the pair meanwhile
    ld a, [wSplit + 6]          ; the third pair's LYC: the game has set 135, which comes too soon
    ldh [rLYC], a
    ld l, BAND_PANEL + 2
    ld b, BAND_END + 1

.line:
    ldh a, [rLY]
    cp b
    jr c, .line
    ld a, $80 | PANEL_PALETTE * 8 + 2
    ldh [rBCPS], a
    ld h, HIGH(wBandColors)
    ld a, [hl+]
    ld b, a
    ld a, [hl+]
    ld d, a
    ld a, [hl+]
    ld e, a
    ld c, LOW(rBCPD)

.drawing:                       ; the three colors take most of an HBlank, from its first cycles on
    ldh a, [rSTAT]
    and 3
    jr z, .late
    cp 3
    jr nz, .drawing
.drawn:
    ldh a, [rSTAT]
    and 3
    jr nz, .drawn
    ld a, b
    ldh [c], a
    ld a, d
    ldh [c], a
    ld a, e
    ldh [c], a
REPT 3
    ld a, [hl+]
    ldh [c], a
ENDR
    ld a, [wLateWX]
    and a
    jr nz, .bar

.lastLine:
    ldh a, [rLY]
    cp BAND_END
    ret c
    cp BAND_END + 2
    jr c, .lastLine
    jr nz, .nextPair
    ldh a, [rSTAT]
    and 3
    jr nz, .lastLine
.nextPair:
    ld a, [wSplit + 5]          ; and its WX, where the game sets it
.bar:
    ldh [rWX], a
    xor a
    ld [wLateWX], a
    ld [wBelowMap], a
    ld [wSplit], a
    ret
; Another interrupt came first and this line's HBlank has begun. The next one is the last before the
; clock bar, so its WX has to be written right after the colors.
.late:
    ldh a, [rLY]
    cp BAND_END
    jr c, .drawing              ; the small map's first line
    ld a, [wSplit + 5]
    ld [wLateWX], a
    jr .drawing
BandsEnd:
ASSERT wBands + BandsEnd - BandsCode <= wBandColors

; The passes copy an entry's tiles, or look their attributes up. Each is unrolled 32 times and
; entered part way: a = tiles, de = the tiles, hl = destination. The entry code pushes the target
; so its ret jumps there; the final ret leaves hl past the last tile written.

; Pushes the address a bytes before the label \1, where the entry code's ret then jumps.
MACRO PushEntry
    ld c, a
    ld a, LOW(\1)
    sub c
    ld c, a
    ld a, HIGH(\1)
    sbc 0
    ld b, a
    push bc
ENDM

PassRowTiles:
    ld c, a
    add a
    add c                       ; 3 bytes per tile
    PushEntry RowTilesEnd
    ret
RowTiles:                       ; also a plain copy of a map row from de to hl
REPT 32
    ld a, [de]
    inc de
    ld [hl+], a
ENDR
RowTilesEnd:
    ret

PassColTiles:
    add a
    add a                       ; 4 bytes per tile
    PushEntry ColTilesEnd
    ld bc, $0020
    ret
ColTiles:
REPT 32
    ld a, [de]
    inc de
    ld [hl], a
    add hl, bc
ENDR
ColTilesEnd:
    ret

PassRowAttrs:
    ld c, a
    add a
    add a
    add c                       ; 5 bytes per tile
    PushEntry RowAttrsEnd
    ld a, [wTileTable]
    ld b, a
    ret
RowAttrs:
REPT 32
    ld a, [de]
    inc de
    ld c, a
    ld a, [bc]
    ld [hl+], a
ENDR
RowAttrsEnd:
    ret

PassColAttrs:
    ld c, a
    ld b, 0
    sla c
    rl b
    sla c
    rl b                        ; bc = 4 tiles
    push hl
    ld h, b
    ld l, c
    add hl, hl
    add hl, bc                  ; 12 bytes per tile
    ld a, LOW(ColAttrsEnd)
    sub l
    ld c, a
    ld a, HIGH(ColAttrsEnd)
    sbc h
    ld b, a
    pop hl
    push bc
    ld a, [wTileTable]
    ld b, a
    ret
ColAttrs:
REPT 32
    ld a, [de]
    inc de
    ld c, a
    ld a, [bc]
    ld [hl], a
    ld a, l
    add $20
    ld l, a
    jr nc, @ + 3
    inc h
ENDR
ColAttrsEnd:
    ret

ASSERT ColTilesEnd - ColTiles == 4 * 32
ASSERT RowAttrsEnd - RowAttrs == 5 * 32
ASSERT ColAttrsEnd - ColAttrs == 12 * 32

INCLUDE "scenekeys.inc"

ASSERT @ <= $4000 + ENGINE_ROOM, "engine overflows into the data of the bank"

SECTION "dx data {DX_BANK}", ROMX[$4000 + ENGINE_ROOM], BANK[DX_BANK]
INCLUDE "data.inc"

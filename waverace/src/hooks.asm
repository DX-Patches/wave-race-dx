; Wave Race DX - patches to the original code, and the bank 0 stubs they call.

INCLUDE "common.inc"

SECTION "header CGB flag", ROM0[$0143]
    db $C0                      ; Game Boy Color only

SECTION "header ROM size", ROM0[$0148]
    db $03                      ; 256 KB

SECTION "boot hook", ROM0[$0150]
    jp Boot                     ; was: jp Init

SECTION "vblank tail hook", ROM0[$02CC]
    call VBlankTail             ; was: ldh [hROMBank], a / ld [rROMB], a
    nop
    nop

SECTION "keep sprite palette bits", ROM0[$1DB0]
    ; was $10: the rider emitter keeps bit 4 of an attribute byte, now bits 0-2 too
    db $17

; The shades of GOAL, which has the only OBP1 sprites of a race, are there from the race's load on:
; when they change, the palettes come some frames after the register.
SECTION "goal shades", ROM0[$0BF8]
    db $4E                      ; was $62

; The arrow, the position number and a jumping boat's shadow go into a page the screen may be
; showing, so the bytes the game takes their attributes from carry their palettes (build.py): no
; later pass races VBlank.
INCLUDE "sprite_attrs.inc"

; Where a tile of the race's map needs other colors in the deep water than in the shallows, the deep
; has metatiles of its own (raceart.py).
INCLUDE "map_edits.inc"

; The slaloms' small map gets its colors after the interrupt above it, and the palettes theirs
; back below it.
SECTION "race split tail", ROM0[$030C]
    jp wBands                   ; was: ld hl, wSplit; the rest of the routine is copied there

; RiderLcdOn's second half, in the room the copied code leaves free.
LcdOnRider:
    call LcdOnCgb
    ld a, $E3
    ldh [rLCDC], a
    ret
    ASSERT @ <= $0318           ; the game's next routine

SECTION "main loop hook", ROM0[$0253]
    call IterEnd                ; was: call IterTail

SECTION "queue flush hook", ROM0[$0845]
    jp FlushHook                ; was: ld a, [wQCount]

SECTION "lcd off hook", ROM0[$0938]
    and ~(IE_VBLANK | IE_STAT)
    ld b, a
    ldh [rIE], a
    jp LcdOffHook               ; was: ei / jp LcdOff

SECTION "lcd on hook", ROM0[$0940]
    call LcdOnHook              ; was: ld a, [wIEShadow]; the rest of LcdOn stays as it was

SECTION "rider entry lcd on hook", ROMX[$5681], BANK[1]
    call RiderLcdOn             ; was: ld a, $E3 / ldh [rLCDC], a
    nop

IF DEF(SOLID_HUD)
SECTION "solid hud", ROM0[$02B3]
    ; was jr z: the HUD's every-frame blink looked see-through on a Game Boy's slow screen and
    ; flashes on a color one, so the race keeps it on, as with the game's own option turned off
    db $18
ENDC

; The first split comes above the selection frame. The game's was three lines into it.
SECTION "game select split line", ROM0[$31CA]
    db 23                       ; was 26

; Rider entry: the ten blocks that blink PUSH START away. The name box and the box of the linked
; riders have different papers, so each gets solid tiles of its own (menus.py); the game's were $A0.
SECTION "push start covers", ROMX[$4477], BANK[1]
PushStartCovers:
    ld a, [wState]
    add NAME_COVER - STATE_NAMES
    ld c, a
    ld hl, GAME_OAM
    ld a, $30
    ld b, 10
.next:
    ld [hl], $98
    inc hl
    ld [hl+], a
    add 8
    ld [hl], c
    inc hl
    ld [hl], $10
    inc hl
    dec b
    jr nz, .next
    ld a, c
    cp NAME_COVER
    ret nz
    ASSERT @ == $4496           ; the rest of the routine is the game's

; Game Select's splits scroll each half as it was for the sprites on the screen, not as the main
; loop has it by now.
SECTION "game select upper scroll", ROM0[$31D8]
    dw wShownSCX                ; was wHalfSCX

SECTION "game select lower scroll", ROM0[$31EB]
    dw wShownSCX + 1            ; was wHalfSCX + 1

SECTION "game select split", ROM0[$31EF]
    call LowerHalf              ; was: ld a, [wLowerBGP] / ldh [rBGP], a
    nop
    nop

; The selection frame's colors depend on the picture it is on (Picked), not on OBP0.
SECTION "game select frame shades", ROMX[$485C], BANK[1]
    nop                         ; was: ldh [rOBP0], a
    nop

; The menus' arrow is a sprite. Around its tip the game's tile is white, which showed on tinted
; paper; there it is see-through (.) now.
PUSHO g.123
SECTION "menu cursor", ROMX[$7490], BANK[6]
    dw `11111...
    dw `121121..
    dw `1122111.
    dw `11221121
    dw `12112211
    dw `1211221.
    dw `112211..
    dw `11111...
POPO

; Leaving a class list, the game empties all three sprite pages, and the one on the screen would
; lose its selection frame before the colors under it change.
SECTION "game select class picked", ROMX[$48DD], BANK[1]
    call ClearGameOam           ; was: call ClearAllPages

SECTION "game select list closed", ROMX[$490C], BANK[1]
    call ClearGameOam           ; was: call ClearAllPages

; The title's first pass. The game set LYC first, and with a music tick in between, the splits ran
; before the slide had its first value: the rider stood in the middle for a frame.
SECTION "title first pass", ROMX[$40EE], BANK[1]
    ld a, 1
    ld [wTitleWave], a
    ld a, TITLE_FIRST_SPLIT
    ld [wTitleSplit], a
    ld a, STAT_MENUS
    ld [wStatMode], a
    ld a, 7
    ldh [rWX], a
    ld a, $D7
    ldh [rWY], a
    ld a, $6E
    ldh [rOBP0], a
    ld a, $4E
    ldh [rOBP1], a
    ld a, TITLE_SLIDE
    ld [wTitleSlide], a
    xor a
    ldh [rLYC], a
    ASSERT @ == $4115           ; the rest of the routine is the game's

; The title's lower part starts on line 64. The game set its scroll with under 20 cycles to spare,
; and its own Timer interrupt could make that late: a torn line. Now the split comes a line early
; and waits.
SECTION "title split line", ROM0[$3228]
    db 62                       ; was 63

SECTION "title split", ROM0[$3247]
    ld a, $90
    ldh [rLYC], a
    rst TitleSplitWait
    ldh [rSCY], a
    ld hl, wTitleSlide
    ld a, [hl]
    or a
    jr z, TitleSplitEnd
    ldh [rSCX], a               ; was after the three inc: written sooner, inside the HBlank
    inc [hl]
    inc [hl]
    inc [hl]

; The logo comes in as bands of 8 lines, each a line taller with every picture. The game's routine
; here was 8 cycles longer, and its scroll tore a line of each band.
SECTION "title band", ROM0[$31FB]
    xor a
    ldh [rSCX], a
    ld hl, wTitleBand
    ld a, [hl]
    ld c, a
    add 8
    ld [hl], a
    ld a, c
    rrca
    rrca
    rrca
    cp 7
    jr z, TitleBandsEnd
    ld h, HIGH(wTitleHeights)
    ld l, a
    ld a, [hl]
    or a
    jr z, TitleBandsEnd
    add c
    ldh [rLYC], a
    ld a, TITLE_LOGO_SCY
    ldh [rSCY], a
    ld a, [hl]
    cp 8
    ret z
    jr TitleNextSplit
    ASSERT @ <= TitleBandsEnd

; Below the part of a band that shows. If LYC went from this line straight to the next, just as LY
; did, the match would never end, and the next band would get no interrupt.
SECTION "title band's end", ROM0[$3236]
    xor a
    ldh [rSCY], a
    ldh [rLYC], a
    ld a, [wTitleBand]
    ldh [rLYC], a
    ld hl, wTitleSplit
    dec [hl]
    ret

; The last split's work is done here, not on line 144: behind a long VBlank it came too late for the
; next picture's first split.
SECTION "title last split", ROM0[$3269]
    nop                         ; was: jp TitleNextSplit, for line 144
    nop
    nop

; -> a = 0, in the HBlank of line 63. With the LCD off LY is 0 and the mode 0, so nothing waits.
SECTION "title split wait", ROM0[$0008]
TitleSplitWait:
    ldh a, [rLY]
    cp 62
    jr z, TitleSplitWait
    jr TitleSplitMode

; Ends in the ret of the RST $38 vector, which nothing else runs.
SECTION "title split mode", ROM0[$0032]
TitleSplitMode:
    ldh a, [rSTAT]
    and 3
    jr nz, TitleSplitWait

; Free room in bank 0: $0074-$00FF, and the seven bytes after each interrupt vector and each RST
; vector but $00 (RST $00 is `jp $0068`, the dispatcher, and is used; the game runs no other).
SECTION "lcd off drain", ROM0[$0043]
LcdOffDrain:
    ld de, EngineDrain
    jr SceneCall

SECTION "lcd off without a scene", ROM0[$005B]
LcdOffFirst:
    ei
    jp LcdOff

SECTION "set bank", ROM0[$0061]
; a = bank to map; the shadow is set first, since the Timer interrupt maps back whatever it holds
SetBank:
    ldh [hROMBank], a
    ld [rROMB], a
    ret

SECTION "iter end", ROM0[$0011]
IterEnd:
    call IterTail
    jp IterFar

SECTION "common lcd on", ROM0[$0019]
LcdOnHook:
    ld a, LOADER_COMMON
    jp LcdOnCommon

SECTION "jump to de", ROM0[$0021]
JpDE:
    push de
    ret

SECTION "clear game oam", ROM0[$0023]
ClearGameOam:
    ld c, 1
    jp ClearPages

SECTION "rider lcd on", ROM0[$0029]
RiderLcdOn:
    ld a, LOADER_RIDER
    jp LcdOnRider

SECTION "common lcd on body", ROM0[$0039]
LcdOnCommon:
    call LcdOnCgb
    ld a, [wIEShadow]
    ret

SECTION "bank 0 stubs", ROM0[$0074]

; b = rIE for the load. The interrupts are off, so none can hold up the LCD once LY is right.
; Keeps no register: all of the game's callers go on to load their own.
LcdOffHook:
    ldh a, [rLY]
    cp LCD_OFF_LY
    jr nc, .now
    ld a, [wStatMode]
    cp STAT_MENUS
    jr nz, .wait
    ld a, b
    or IE_STAT
    ldh [rIE], a
    ei                          ; the call takes 75 cycles: the title's split cannot wait for it
.wait:
    ld de, EngineLastPicture
    call SceneCall
    jr z, LcdOffFirst           ; no scene, so nothing has waited
.now:
    call LcdOffNow
    ei
    jr LcdOffDrain

; A = $11 at power on says Color Game Boy (or Advance); anything else gets the lockout screen.
Boot:
    cp $11
    jp z, Init
    ld a, LOCKOUT_BANK
    ld [rROMB], a
    jp Lockout

; de = engine entry, a = bank to run it in; the caller's bank is put back afterwards
FarCall:
    ld c, a
    ldh a, [hROMBank]
    ld [wCallerBank], a         ; the queue flush copies strings out of this bank
    push af
    ld a, c
    call SetBank
    call JpDE
    pop af
    jr SetBank

IterFar:
    ld de, EngineSprites
    ; fall through

; de = engine entry. Leaves the zero flag set if there is no scene, and clear once the engine ran.
SceneCall:
    ld a, [wSceneBank]
    and a
    ret z                       ; no scene loaded yet
    jr FarCall

; a = which loader. Keeps every register but A, the way the instructions before it did.
LcdOnCgb:
    ld [wLoader], a
    push af
    push bc
    push de
    push hl
    ld a, ENGINE_FIRST_BANK
    ld de, EngineLcdOn
    call FarCall
    pop hl
    pop de
    pop bc
    pop af
    ret

; a = the bank the interrupted code had mapped
VBlankTail:
    push af
    ld a, [wSceneBank]
    and a
    jr z, .out
    call SetBank
    call EnginePalettes
.out:
    pop af
    jr SetBank

FlushHook:
    ld a, [wQCount]
    and a
    ret z
    ld a, [wSceneBank]
    and a
    ld de, EngineFlush
    jp nz, FarCall
    ld a, [wQCount]
    jp FlushBody

; Game Select, in the HBlank of line 84, once the lower half's SCX is set.
LowerHalf:
    ld a, LOWER_SCY
    ldh [rSCY], a
    ld a, [wScreenBGP]
    ldh [rBGP], a
    ret

ASSERT @ <= $0100, "bank 0 stubs overflow into the cartridge header"

; The last bank is kept free of scenes (build.py) for the lockout screen. rgblink's overlay mode
; needs the section pinned to an address.
SECTION "lockout", ROMX[$4000], BANK[LOCKOUT_BANK]

INCLUDE "lockout.inc"

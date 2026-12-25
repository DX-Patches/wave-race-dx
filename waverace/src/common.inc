; Shared definitions for Wave Race DX.

DEF rIF    EQU $FF0F
DEF rLCDC  EQU $FF40
DEF rSTAT  EQU $FF41
DEF rSCY   EQU $FF42
DEF rSCX   EQU $FF43
DEF rLY    EQU $FF44
DEF rLYC   EQU $FF45
DEF rBGP   EQU $FF47
DEF rOBP0  EQU $FF48
DEF rOBP1  EQU $FF49
DEF rWY    EQU $FF4A
DEF rWX    EQU $FF4B
DEF rVBK   EQU $FF4F
DEF rHDMA1 EQU $FF51    ; source high, source low, destination high, destination low, blocks - 1
DEF rBCPS  EQU $FF68
DEF rBCPD  EQU $FF69
DEF rOCPS  EQU $FF6A
DEF rOCPD  EQU $FF6B
DEF rROMB  EQU $2100
DEF rIE    EQU $FFFF
DEF IE_VBLANK EQU 1
DEF IE_STAT   EQU 2

; --- the original game ---
DEF Init            EQU $01AA   ; real start of the boot code
DEF IterTail        EQU $0455   ; last call of the main loop before it halts
DEF ClearPages      EQU $07CE   ; empties the first c sprite pages
DEF FlushBody       EQU $0848   ; VRAM queue flush, just after its first instruction
DEF LcdOff          EQU $077B   ; waits for VBlank and turns the LCD off
DEF LcdOffNow       EQU $0781   ;   the same without the wait
DEF LCD_OFF_LY      EQU 145     ; the first line it waits for
DEF VBLANK_BANK     EQU 1       ; the bank the VBlank handler maps before it flushes the queue
DEF hROMBank        EQU $FFA4   ; shadow the three interrupt handlers save and restore
DEF wDmaPage        EQU $C2A0   ; high byte of the OAM shadow page the DMA copies
DEF GAME_OAM        EQU $C000   ; the sprite page of the title, menus and pictures
DEF wIEShadow       EQU $C2B2
DEF wPlayer         EQU $CB32   ; index of the racer the player steers
DEF wTitleSplit     EQU $D6D0   ; which of the title's splits comes next
DEF TITLE_FIRST_SPLIT EQU 3     ; below it are Game Select's
DEF wTitleSlide     EQU $D6D5   ; SCX of the title's lower part while the rider slides in; then 0
DEF wTitleWave      EQU $D6FF   ; 1 starts the wave through the logo
DEF TITLE_SLIDE     EQU $91     ; wTitleSlide's first value
DEF TitleSplitEnd   EQU $3269   ; the title's line-63 routine, after its scroll and sprite work
DEF TitleBandsEnd   EQU $3227   ;   the end of its bands' routine: the split above the rider is next
DEF TitleNextSplit  EQU $31E5   ;   counts wTitleSplit up
DEF TITLE_LOGO_SCY  EQU $A8     ; the scroll that shows the logo; 0 shows none
DEF wHalfSCX        EQU $D6D1   ; Game Select: SCX of the upper and the lower half (2 bytes),
                                ; 80 = the picture on the left, 0 = on the right
DEF wTitleBand      EQU $D6D3   ; the title: the first line of the logo's next band
DEF wTitleHeights   EQU $D700   ;   how many lines each of its eight bands shows
DEF wUpperBGP       EQU $D6D4   ; BGP of each half: $6C, or $63 once its world series is open
DEF wLowerBGP       EQU $D6D5
DEF wRank           EQU $D1C0   ; the player's place in the class just finished, 0 = first
DEF wState          EQU $CB0A
DEF STATE_NAMES     EQU $05     ; rider entry with the box for the names
DEF STATE_FADE      EQU $0D     ; a race or the podium fades out
DEF wStatMode       EQU $CB0E
DEF STAT_MENUS      EQU 5       ; the splits of Game Select and the title
DEF wSplit          EQU $CB37   ; which of a race's three (WX, LYC) pairs its next interrupt sets
DEF wSubState       EQU $D6CF
DEF wMode           EQU $D6CA   ; 0 = a series; in the others Game Select has no world series
DEF wGameType       EQU $D6CB   ; 0 circuit, 1 slalom
DEF wCourse         EQU $CD59   ; 0-7 the circuits, 8-15 the slaloms
DEF wOpenClasses    EQU $C649   ; circuit's and slalom's; bit 3: the world series is open
DEF wVBlankFlags    EQU $CB04   ; bit 7: the main loop flips the OAM page at the start of each pass
DEF wQCount         EQU $CA52   ; VRAM write queue: entries waiting
DEF wQRead          EQU $CA54   ;   offset of the oldest entry in the ring
DEF wQRing          EQU $CA56   ;   32 entries of [flags|count, src lo, src hi, dst lo, dst hi]
DEF QUEUE_ENTRY     EQU 5
DEF QUEUE_SIZE      EQU $A0

; --- variables of ours: RAM the original never touches (checked with write watchpoints) ---
DEF wSceneBank      EQU $DC01   ; bank holding the current scene's data, 0 = no scene yet
DEF wScene          EQU $DC02   ; pointer to the scene record (2 bytes)
DEF wTarget         EQU $DC04   ; BGP, OBP0, OBP1 the palettes are written for (3 bytes)
DEF wCursor         EQU $DC07   ; next palette to write; = wPalCount when done
DEF FADE_READY      EQU $FF     ; or this: wFadeColors has them all
DEF wRow            EQU $DC08   ; the cursor palette's row in the fade tables (2 bytes)
DEF wOffsets        EQU $DC0A   ; shade offsets per register: BGP, OBP0, OBP1, 4 bytes each
; The scene record's header, copied here when a scene starts (SCENE_HEADER bytes):
DEF wBGCount        EQU $DC16   ; BG palettes
DEF wPalCount       EQU $DC17   ; BG + OBJ palettes
DEF wObp1Mask       EQU $DC18   ; bit n set: OBJ palette n is for sprites using OBP1
DEF wSceneFlags     EQU $DC19
DEF wLevels         EQU $DC1A   ; fade tables (2 bytes)
DEF wBgRle          EQU $DC1C   ; attributes of the $9800 map (2 bytes)
DEF wWinRle         EQU $DC1E   ; attributes of the $9C00 map (2 bytes)
DEF wTileTable      EQU $DC20   ; high byte of the tile -> BG attribute table, 0 = none
DEF wSprites        EQU $DC21   ; high byte of the sprite tile -> OBJ palette table
; extra VRAM writes of the scene: tile data, tile numbers and attributes of new art (2 bytes)
DEF wOverlay        EQU $DC22
; OBJ palettes of the player and the three COM riders; wRiders = $FF: the scene has none (4 bytes)
DEF wRiders         EQU $DC24
DEF wHalves         EQU wRiders + 1 ; Game Select, which has no riders: its data (2 bytes, HALVES_*)
DEF SCENE_HEADER    EQU 18
DEF wFlushRead      EQU $DC28   ; scratch of the queue flush
DEF wFlushLeft      EQU $DC2E
DEF wFlushKind      EQU $DC2F
DEF wFlushNow       EQU $DC30
DEF wCallerBank     EQU $DC31   ; the bank that was mapped when a hook was reached
DEF wLoader         EQU $DC32   ; which LCD-on routine ran the hook (LOADER_*)
DEF wQDeferred      EQU $DC33   ; entries the last flush left queued for a later VBlank
DEF wLevelSize      EQU $DC34   ; bytes per fade level: 8 per palette
DEF wSeamFor        EQU $DC35   ; the sprite page wSeam goes with, until VRAM has it; then 0
DEF wPageSCX        EQU $DC36   ; wHalfSCX as it was for the sprites in page $C1 and in page $C2
DEF wShownSCX       EQU $DC3A   ; wPageSCX of the page on the screen, for the game's splits
DEF wRiderPal       EQU $DC3C   ; OBJ palette of racer 0-3 each, worked out once per pass; $FF: none
DEF wDeriveRow      EQU $DC40   ; 32 attribute bytes
DEF wRomBuf         EQU $DC80   ; up to 32 tiles of a ROM string, copied for the queue flush
DEF wRamCopy        EQU $DCA0   ; routine that reads another bank (copied here when a scene starts)
; Game Select's seam, the map row that both halves show: tile numbers for the upper and the lower
; half, then the attributes of both (4 x 32 bytes)
DEF wSeam           EQU $DA00
DEF wFadeColors     EQU $DA00   ; every palette for one step of STATE_FADE, by index (up to 16)
DEF wStamps         EQU $DA80   ; the scene's HALVES_STAMPS (8 x 4 bytes)
DEF wSeamKey        EQU $DAA0   ; what wSeam was built for: the picked picture (PICKED_*), wHalfSCX
DEF wFrameTiles     EQU $DAA3   ; the changing frame tiles for that picture (2 bytes)
DEF wScreenBGP      EQU $DAA5   ; the BGP the palettes are for, whatever the halves have

DEF wBands          EQU $DB00   ; the end of a race's interrupts (copied here once)
; Colors for its bands, by index in the BGP the palettes are for: the small map's, then those that
; PANEL_PALETTE has in the rest of the picture (2 x 8 bytes)
DEF wBandColors     EQU $DBC0
DEF BAND_MAP        EQU LOW(wBandColors)
DEF BAND_PANEL      EQU BAND_MAP + 8
DEF wPanelBand      EQU $DBD0   ; BAND_* + 2: what the panel's palette has on the map's lines
DEF wBelowMap       EQU $DBD1   ; between the interrupts above and below the small map: WX; or 0
DEF wLateWX         EQU $DBD2   ; the clock bar's WX when it has to come with the colors; or 0

; --- engine entry points: a jump table at the start of every data bank ---
DEF ENGINE_FIRST_BANK EQU 8
DEF EngineLcdOn       EQU $4000   ; wLoader = which loader turned the LCD on
DEF EnginePalettes    EQU $4003   ; VBlank
DEF EngineFlush       EQU $4006   ; replaces the VRAM queue flush
DEF EngineSprites     EQU $4009   ; once per main loop
DEF EngineDrain       EQU $400C   ; the LCD was just turned off
DEF EngineLastPicture EQU $400F   ; it is about to be, but a picture is still being drawn
DEF LOADER_COMMON     EQU 0
DEF LOADER_RIDER      EQU 1

; Where the data starts in every bank; the engine in front of it is the same in all of them.
DEF ENGINE_ROOM       EQU $1000

; scene flags
DEF SCENE_DERIVE_BG   EQU 0       ; the $9800 attributes come from the tiles, through the tile table
DEF SCENE_HALVES      EQU 1       ; Game Select: the lower half shows map rows of its own
DEF SCENE_BEHIND      EQU 2       ; tiles with bit 7 in the sprite table get a sprite behind them
DEF SCENE_COPY_OAM    EQU 3       ; the DMA shows finished copies of the game's one sprite page
DEF SCENE_BANDS       EQU 4       ; the small map's colors are only there on the lines it is on

; in place of an overlay record's count: blocks - 1, destination and source of a DMA to VRAM bank 1
DEF DMA_RECORD        EQU $FF

; Game Select's two halves share map row 10. The lower half shows a copy of rows 10-17 one row
; further down, so the shared row can be different in each.
DEF SEAM_ROW          EQU 10
DEF LOWER_SCY         EQU 8
DEF TOP_ROW           EQU 3       ; of the frames
DEF BOTTOM_ROW        EQU 18
DEF CIRCUIT_ROW       EQU 4       ; the two pictures without their frames
DEF SLALOM_ROW        EQU 12
DEF PICTURE_COLUMN    EQU 11
DEF PICTURE_ROWS      EQU 5
DEF PANEL_COLUMN      EQU 10      ; and with them
DEF FRAME_SPRITES     EQU 32      ; the selection frame's, the first ones in the page

; The data at wHalves (selectart.py), all of it 16-byte aligned for the DMA:
DEF CHANGING_TILES    EQU 10      ; frame tiles, once for each PICKED_*, in bank 1 from tile 0 on
DEF CHANGING_SIZE     EQU CHANGING_TILES * 16
DEF HALVES_SEAM       EQU 5 * CHANGING_SIZE     ; wSeam before the pictures are stamped into it
DEF HALVES_TOP        EQU HALVES_SEAM + 4 * 32  ; tile numbers of TOP_ROW
DEF HALVES_BOTTOM     EQU HALVES_TOP + 32       ; and of BOTTOM_ROW
DEF HALVES_STAMPS     EQU HALVES_BOTTOM + 32    ; attribute, left, middle and right tile
DEF HALVES_TILES      EQU HALVES_STAMPS + 32    ; the other frame tiles
DEF FIRST_TILE        EQU $10
DEF FRAME_TILES       EQU 34
DEF LIST_LEFT         EQU FIRST_TILE + 3
DEF LIST_RIGHT        EQU FIRST_TILE + 5
; the sides of the pictures' frames, among the changing tiles
DEF CIRCUIT_SIDES     EQU $0304
DEF SLALOM_SIDES      EQU $0506

; The race's window. The palette and the small map's tiles are in step with race.py.
DEF PANEL_PALETTE     EQU 5       ; the hud palette
DEF RACE_BGP          EQU $6C
DEF BAND_START        EQU 86      ; the line before the small map's first one
DEF BAND_END          EQU 133     ; and the one before its last
DEF MAP_TILES         EQU $68
DEF MAP_TILES_END     EQU $80
DEF PANEL_MAP         EQU $9C60   ; where the small map stands while racing, 4 x 6 cells
DEF BOARD             EQU 16      ; how many cells to the right of it the lamps stand
DEF LAMP              EQU $FE     ; and their tiles: from here past $FF to BOARD_DARK
DEF BOARD_DARK        EQU $02

DEF PICKED_NONE       EQU 0
DEF PICKED_CIRCUIT    EQU 1       ; + 2 with its world series open
DEF PICKED_SLALOM     EQU 2
; A picture's edge in the seam
DEF STAMP_CIRCUIT     EQU 0
DEF STAMP_SLALOM      EQU 1       ; under a class list
DEF STAMP_SLALOM_LOW  EQU 2       ; under the circuit picture
DEF STAMP_BLANK       EQU 3
DEF STAMP_PICKED      EQU 3       ; + PICKED_*

; Rider entry: the tile that covers PUSH START in the box for the names. RIDERS LINKED (state 2)
; has the one as far below it as its state is. Both are in step with menus.py.
DEF NAME_COVER        EQU $7F

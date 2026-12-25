#!/usr/bin/env python3
"""Build Wave Race DX from the original ROM.

usage: build.py [ORIGINAL_ROM [OUTDIR]] [--solid-hud]
  defaults: project-data/wr.gb, project-data/wr/build
Writes wr-dx.gbc plus wr-dx.ips and wr-dx.bps patches against the original ROM; both patches
are applied again and compared with the ROM before the build reports success. --solid-hud builds
the variant whose race HUD does not blink.
"""

import glob, importlib.util, os, subprocess, sys, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
for p in (HERE, os.path.join(ROOT, "tools", "dx"), os.path.join(HERE, "design")):
    sys.path.insert(0, p)
import lockout, patchfmt
from rombuild import db, fix_checksums, rle
import raceart
import scene_model
import shared

BASE_CRC = 0xA6595506
NEW_SIZE = 0x40000  # 256 KB, the most an MBC2 cartridge can address
FIRST_BANK = 8
LAST_BANK = 15  # the last bank holds the lockout screen, so scenes may use up to bank 14
ENGINE_ROOM = 0x1000  # keep in step with common.inc
BANK_SIZE = 0x4000


def load_scenes():
    scenes = {}
    for path in sorted(glob.glob(os.path.join(HERE, "design", "*.py"))):
        name = os.path.basename(path)[:-3]
        if name == "colors":
            continue
        spec = importlib.util.spec_from_file_location("design_" + name, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for scene in module.SCENES:
            if scene.name in scenes:
                raise scene_model.DesignError("scene %s defined twice" % scene.name)
            scenes[scene.name] = scene
    # the scene that matches anything must come last in the key table
    return sorted(scenes.values(), key=lambda s: {} in s.when)


def scene_asm(c):
    bg, win = rle(c["bg_map"]), rle(c["win_map"])
    name = c["name"]
    derive = c["tile_table"] is not None
    riders = ", ".join("$%02X" % n for n in c["riders"])
    if c["halves"]:  # no riders there: common.inc has the pointer in their place
        riders = "$FF, LOW(Halves_%s), HIGH(Halves_%s), 0" % (name, name)
    t = [
        "Scene_%s::\n"
        "    db %d, %d, %%%s, %d\n"
        "    dw Fade_%s, Bg_%s, Win_%s\n"
        "    db %s, HIGH(Spr_%s)\n"
        "    dw Overlay_%s\n"
        "    db %s\n"
        % (
            name,
            c["bg_count"], c["pal_count"], format(c["obp1_mask"], "08b"),
            derive
            | bool(c["halves"]) << 1
            | c["behind"] << 2
            | c["copy_oam"] << 3
            | c["band"] << 4,
            name, name, name,
            "HIGH(Tiles_%s)" % name if derive else "0", name,
            name,
            riders,
        )
    ]

    t.append("Bg_%s:\n%s" % (name, db(bg)))
    t.append("Win_%s:\n%s" % (name, db(win)))

    overlay = (
        b"".join(
            bytes((len(data), vbk, address & 255, address >> 8)) + data
            for vbk, address, data in c["overlay"]
        )
        + b"\0"
    )
    t.append("Overlay_%s:\n" % name)
    art = b""
    for address, block in c["tile_blocks"]:
        source = "Art_%s + %d" % (name, len(art))
        t.append(
            "    db DMA_RECORD, %d, LOW($%04X), HIGH($%04X), LOW(%s), HIGH(%s)\n"
            % (len(block) // 16 - 1, address, address, source, source)
        )
        art += block

    t.append(db(overlay))
    t.append("    ds align[3], 0\nFade_%s:\n%s" % (name, db(c["levels"])))
    t.append("    ds align[8], 0\nSpr_%s:\n%s" % (name, db(c["sprite_table"])))
    if derive:
        t.append("Tiles_%s:\n%s" % (name, db(c["tile_table"])))

    if c["halves"]:
        t.append("    ds align[4], 0\nHalves_%s:\n%s" % (name, db(c["halves"])))

    if art:
        t.append("    ds align[4], 0\nArt_%s:\n%s" % (name, db(art)))
        overlay += art + bytes(6 * len(c["tile_blocks"]) + 15)

    # at most: 18 for the scene's record, and 7, 255 and 15 for what the aligns may skip
    size = (
        18
        + len(bg)
        + len(win)
        + len(overlay)
        + len(c["levels"])
        + 256
        + (256 if derive else 0)
        + len(c["halves"] or b"")
        + 7
        + 255
        + 15
    )
    return "".join(t), size


def key_byte(v):
    return scene_model.WILDCARD if v is None else v


def section(name, address, data):
    """a SECTION that puts data at this address of the ROM file"""
    bank, offset = divmod(address, BANK_SIZE)
    return 'SECTION "%s", ROMX[$%04X], BANK[%d]\n%s' % (name, 0x4000 + offset, bank, db(data))


ARROW_TABLE = 0x13434  # 4:$7434, eight (tile, attribute) pairs the arrow emitter at 4:$6E97 reads
ARROW_ENTRIES = 8
# the attribute operands of ld c, n where the game sets up OAM entry 28 without the table:
# the position number ($C8 + place) at 4:$6E1E, the race's first arrow ($CD) at 2:$7550/$7558
NUMBER_ATTR = 0x12E1F
FIRST_ARROW_ATTRS = (0xB551, 0xB559)
NUMBERS = range(0xC9, 0xCD)
# a jumping boat's eight sprites in each of the sixteen steps of a jump, (y, x, tile, attribute)
# each: 1:$7C5E, which the spray emitter copies into the page
JUMPS = 0x7C5E
JUMPS_SIZE = 16 * 8 * 4
SHADOW = 0xFD


def sprite_attrs(orig, compiled):
    """SECTIONs giving the arrow and the position number over the player and a jumping boat's shadow
    the OBJ palette their tiles have in every scene with riders (the race scenes), in the bytes the
    game writes them from"""
    races = [c for c in compiled if c["riders"][0] != 0xFF]

    def palette(tiles, what):
        found = {c["sprite_table"][t] & 7 for c in races for t in tiles}
        if len(found) != 1:
            raise scene_model.DesignError("%s need one OBJ palette in every race scene" % what)
        return found.pop()

    table = bytearray(orig[ARROW_TABLE : ARROW_TABLE + 2 * ARROW_ENTRIES])
    arrow = palette(list(table[0::2]) + [0xCD], "the arrow's tiles")
    number = palette(NUMBERS, "the position numbers")
    for i in range(1, len(table), 2):
        table[i] |= arrow
    patched = [(NUMBER_ATTR, number)] + [(a, orig[a] | arrow) for a in FIRST_ARROW_ATTRS]
    assert all(orig[a] & 7 == 0 and orig[a - 1] == 0x0E for a, _ in patched)
    assert all(b & 7 == 0 for b in orig[ARROW_TABLE + 1 : ARROW_TABLE + 2 * ARROW_ENTRIES : 2])
    text = section("arrow attributes", ARROW_TABLE, table)
    for address, value in patched:
        text += section("entry 28 attribute %05X" % address, address, [value])

    jumps = bytearray(orig[JUMPS : JUMPS + JUMPS_SIZE])
    shadow = palette([SHADOW], "the shadow's tile")
    for i in range(0, JUMPS_SIZE, 4):
        if jumps[i + 2] == SHADOW:
            jumps[i + 3] |= shadow
    return text + section("jump attributes", JUMPS, jumps)


def map_edits():
    """SECTIONs with the bytes of the race's map tables that the designs change"""
    return "".join(
        section("map edit %05X" % address, address, data)
        for address, data in sorted(raceart.map_edits().items())
    )


def main():
    args = [a for a in sys.argv[1:] if a != "--solid-hud"]
    solid_hud = len(args) < len(sys.argv) - 1
    src = args[0] if args else os.path.join(ROOT, "project-data", "wr.gb")
    out = args[1] if len(args) > 1 else os.path.join(ROOT, "project-data", "wr", "build")
    os.makedirs(out, exist_ok=True)
    orig = open(src, "rb").read()
    if zlib.crc32(orig) != BASE_CRC:
        sys.exit("wrong ROM: expected CRC32 %08X" % BASE_CRC)
    scene_model.rom_path = src

    rom_path = os.path.join(out, "wr-dx.gbc")
    if os.path.exists(rom_path):
        os.remove(rom_path)  # a failed build must not leave a stale ROM behind to be tested
    base = os.path.join(out, "base.gb")
    open(base, "wb").write(orig + b"\xff" * (NEW_SIZE - len(orig)))

    compiled = [s.compile() for s in load_scenes()]
    banks = [[]]
    room = BANK_SIZE - ENGINE_ROOM
    for c in compiled:
        text, size = scene_asm(c)
        if size > room:
            banks.append([])
            room = BANK_SIZE - ENGINE_ROOM
        banks[-1].append((c, text))
        room -= size

    if FIRST_BANK + len(banks) - 1 >= LAST_BANK:
        sys.exit(
            "the scenes need more than the %d banks an MBC2 can address, less the lockout's"
            % (LAST_BANK - FIRST_BANK + 1)
        )

    with open(os.path.join(out, "scenekeys.inc"), "w") as f:
        f.write("SceneKeys:\n")
        for bank in banks:
            for c, _ in bank:
                for w in c["when"]:
                    keys = [key_byte(w.get(k)) for k in scene_model.KEYS]
                    f.write(
                        "    db %s\n    db BANK(Scene_%s)\n    dw Scene_%s\n"
                        % (", ".join("$%02X" % k for k in keys), c["name"], c["name"])
                    )

    srcdir = os.path.join(HERE, "src")
    objs = []
    for i, bank in enumerate(banks):
        n = FIRST_BANK + i
        bdir = os.path.join(out, "bank%d" % n)
        os.makedirs(bdir, exist_ok=True)
        with open(os.path.join(bdir, "data.inc"), "w") as f:
            f.write("\n".join(text for _, text in bank))
        objs.append(os.path.join(out, "engine%d.o" % n))
        subprocess.run(
            [
                "rgbasm",
                "-D", "DX_BANK=%d" % n,
                "-I", bdir, "-I", out, "-I", srcdir,
                "-o", objs[-1],
                os.path.join(srcdir, "engine.asm"),
            ],
            check=True,
        )

    with open(os.path.join(out, "lockout_data.inc"), "w") as f:
        f.write(lockout.data(shared.LOCKOUT))
    with open(os.path.join(out, "sprite_attrs.inc"), "w") as f:
        f.write(sprite_attrs(orig, compiled))
    with open(os.path.join(out, "map_edits.inc"), "w") as f:
        f.write(map_edits())
    objs.append(os.path.join(out, "hooks.o"))
    subprocess.run(
        [
            "rgbasm",
            "-D", "LOCKOUT_BANK=%d" % LAST_BANK,
            *(["-D", "SOLID_HUD"] if solid_hud else []),
            "-I", out, "-I", srcdir, "-I", os.path.join(ROOT, "tools", "dx"),
            "-o", objs[-1],
            os.path.join(srcdir, "hooks.asm"),
        ],
        check=True,
    )
    subprocess.run(
        ["rgblink", "-O", base, "-o", rom_path, "-n", os.path.join(out, "wr-dx.sym"), *objs],
        check=True,
    )

    rom = bytearray(open(rom_path, "rb").read())
    assert len(rom) == NEW_SIZE, len(rom)
    fix_checksums(rom)
    open(rom_path, "wb").write(rom)
    rom = bytes(rom)

    for ext, make, apply in (
        ("ips", patchfmt.ips, patchfmt.apply_ips),
        ("bps", patchfmt.bps, patchfmt.apply_bps),
    ):
        patch = make(orig, rom)
        assert apply(orig, patch) == rom, ext + " patch does not reproduce the ROM"
        open(os.path.join(out, "wr-dx." + ext), "wb").write(patch)

    print(
        "built %s  crc32 %08X  scene banks %d-%d  %d scenes"
        % (rom_path, zlib.crc32(rom), FIRST_BANK, FIRST_BANK + len(banks) - 1, len(compiled))
    )


try:
    main()
except scene_model.DesignError as e:
    sys.exit("design error: %s" % e)

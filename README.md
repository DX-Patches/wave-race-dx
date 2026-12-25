# Wave Race DX

A Game Boy Color colorization of *Wave Race*, Nintendo's 1992 jet ski racing game for the Game Boy. This patch colors the title, the menus, all sixteen courses, and the screens after a race, and gives each of the four riders in a race its own colors. The patched game plays on a Game Boy Color only. This is an IPS and BPS patch for the original ROM.

<p align="center"><img src="waverace/images/title.png" width="320" height="288" alt="The title screen on a pale blue sea: the WAVE RACE letters in white with a navy outline, a small DX mark under WAVE, and a rider in an orange suit and white helmet on an orange jet ski over blue spray. The menu below is in navy."></p>

## Screenshots

<p align="center">
  <img src="waverace/images/race.png" width="320" height="288" alt="Four riders racing in light blue shallows: green, yellow, purple, and an orange one with a small 1 beside it, near a bend of red buoys. Bands of deep blue water cross the course. At the lower right is the panel with a small map of the course and the player's place on it as a red-orange square, and along the bottom edge are the clock and the lap."><br>
  <em>Four riders racing, each in their own colors.</em>
</p>

<p align="center">
  <img src="waverace/images/slalom.png" width="320" height="288" alt="The start of a slalom course: a green, a yellow, a purple, and an orange rider with a yellow arrow above it, red buoys and a red gate rope across the top, deep blue water below, and the panel at the right edge."><br>
  <em>The start of a slalom course.</em>
</p>

<p align="center">
  <img src="waverace/images/podium.png" width="320" height="288" alt="The podium: a rider in orange with a trophy in front of a cream board that says 550cc CHAMPIONSHIP, above a green podium on sand."><br>
  <em>The podium after a won 550cc championship.</em>
</p>

## Patching

1. Find your own copy of the ROM.
   - File: `Wave Race (USA, Europe).gb`
   - CRC32: `A6595506`
   - SHA-1: `87ecdfe518f1707429fdbdc21d12bbfe1ff52252`
2. Download `wr-dx.bps` or `wr-dx.ips` from the [latest release](https://github.com/DX-Patches/wave-race-dx/releases/latest). Use the BPS patch if your patcher supports it.
3. Apply it with a patcher, such as [Rom Patcher JS](https://www.marcrobledo.com/RomPatcher.js/) in a browser or [Floating IPS](https://github.com/Alcaro/Flips). The BPS patch refuses a ROM that isn't the one above. The IPS patch doesn't check.
4. Check the result. The build names it `wr-dx.gbc`. The current build has CRC32 `49F2E3A3` and SHA-1 `5f4fb9b6e73e73ca25c8de3e58da933c0ef7a596`.

## Playing

The patched ROM is 256 KB, twice the size of the original and the most its MBC2 mapper can address. It needs a Game Boy Color, or an emulator or flash cart that runs Game Boy Color games. A Game Boy Advance plays Game Boy Color games too.

In a race, the panel at the right edge blinks, so the course shows through it, as in the original. SELECT makes it solid, and the game saves that choice.

## Building

To build the patch yourself, see [BUILDING.md](waverace/BUILDING.md).

## Credits

- **Wave Race** by Nintendo
- **RGBDS** by gbdev, the assembler and linker
- **mGBA** by endrift, the emulator it was tested in
- **PyBoy** by Mads Ynddal, the emulator used to survey the original game

## License

Wave Race DX is free software under the [GNU General Public License, version 3 or later](LICENSE).

Wave Race DX isn't affiliated with Nintendo.

---

*This project was made with AI assistance. For more information, see [my AI usage statement](https://github.com/cmyksoda/cmyksoda/blob/main/AI_USAGE.md).*

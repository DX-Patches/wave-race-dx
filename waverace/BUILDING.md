# Building Wave Race DX

The build reads the original ROM and a recording of its title screen, assembles the color engine with RGBDS, compiles the scenes in `waverace/design/`, and writes the patched ROM (`wr-dx.gbc`) and both patches to `project-data/wr/build/`. It applies each patch to the original ROM and compares the result with the ROM it built. Run the commands from the repository's root folder.

1. Install [RGBDS](https://rgbds.gbdev.io/) (`rgbasm` and `rgblink`), Python 3, [Pillow](https://python-pillow.org/), and [PyBoy](https://github.com/Baekalfen/PyBoy). The patch was built with RGBDS 1.0.4 and PyBoy 2.9.0.
2. Put the original ROM at `project-data/wr.gb` and record its screens. This plays the original game in PyBoy, takes less than a minute, and is needed only once. The build finds the title's logo and rider in the recording:

   ```sh
   python3 waverace/tools/survey.py
   ```

3. Build:

   ```sh
   python3 waverace/build.py project-data/wr.gb
   ```

   Add `--solid-hud` for a version whose race panel is solid from the start.

The build stops if a tile number of the race map has no kind of scenery assigned or has two, or if the patch's own tiles take a number that the game draws on the circuits.

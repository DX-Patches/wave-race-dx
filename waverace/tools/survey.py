"""Files a snapshot of each screen of the ORIGINAL game under project-data/wr/screens/, for the art
made from one (scene_model.recorded) and for looking at.

usage: survey.py
Runs tour.py on the original ROM in PyBoy; the tile maps are what is wanted, not timing. Each
NAME.bin is a raw dump in the format of tools/dx/render.py, NAME.png the screenshot.
"""

import os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "..", "project-data", "wr", "screens")

# (output folder, tour steps); the snap: names become the file names
TOURS = [
    ("a", ["250", "snap:title", "right", "down", "start", "150", "snap:record"]),
    (
        "b",
        [
            "200", "start", "60", "start", "100", "snap:rider_entry",
            "start", "100", "start", "100", "snap:select",
            "start", "100", "snap:intro_circuit",
            "start", "100", "snap:grid",
            "start", "200", "race:600", "snap:race_circuit",
            "race", "300", "snap:results",
            "start", "300", "snap:next_round",
        ],
    ),
    (
        "c",
        [
            "200", "start", "60", "start", "100", "start", "90",
            "down", "40", "start", "100", "snap:intro_slalom",
            "start", "100", "snap:grid_slalom",
            "start", "race:600", "snap:race_slalom",
        ],
    ),
    (
        "d",
        [
            "200", "right", "start", "60", "start", "100", "start", "100",
            "start", "100", "snap:course",
        ],
    ),
]


def main():
    os.makedirs(OUT, exist_ok=True)
    work = os.path.join(OUT, "_work")
    shutil.rmtree(work, ignore_errors=True)

    for folder, steps in TOURS:
        d = os.path.join(work, folder)
        subprocess.run(
            [sys.executable, os.path.join(HERE, "tour.py"), d] + steps,
            check=True,
            capture_output=True,
        )
        for f in os.listdir(d):
            if not f.startswith("s") or not f[1:3].isdigit():
                shutil.copy(os.path.join(d, f), os.path.join(OUT, f))

    shutil.rmtree(work)
    print(
        "snapshots in",
        OUT,
        ":",
        " ".join(sorted(f[:-4] for f in os.listdir(OUT) if f.endswith(".bin"))),
    )


main()

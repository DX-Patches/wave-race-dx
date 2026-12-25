"""Scripted PyBoy tour of the ORIGINAL ROM that records every LCD-on moment of the loaders.

usage: tour.py OUTDIR STEP...
  N               run N frames          a b start select up down left right   tap
  until:HH[:MAX]  run until game state [$CB0A] == HH (default max 3000 frames)
  wait            run until the screen is stable for 60 frames
  race[:MAX]      steer randomly with B (the throttle) held until the race (state 0C) ends
                  (default max 12000 frames)
  hold:A rel:A    shot:NAME             screenshot
  snap:NAME       screenshot OUTDIR/NAME.png plus raw dump OUTDIR/NAME.bin of the settled screen
At each LCD-on (0:0940 and 1:5683) a line is written to OUTDIR/lcdon.txt, and 25 frames later a
screenshot plus a raw dump (render.py format) are saved as OUTDIR/sNN.png / sNN.bin.
"""

import os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
from gbrun import Run

outdir = sys.argv[1]
os.makedirs(outdir, exist_ok=True)
r = Run(os.path.join(HERE, "..", "..", "project-data", "wr.gb"), False)
m = r.m
log = open(os.path.join(outdir, "lcdon.txt"), "w")
pending = []
n = 0


def on(tag):
    def cb(_):
        global n
        n += 1
        line = "s%02d f%d %s st=%02X d6cf=%02X type=%02X cb0e=%02X" % (
            n,
            r.frame,
            tag,
            m[0xCB0A],
            m[0xD6CF],
            m[0xD6CB],
            m[0xCB0E],
        )
        log.write(line + "\n")
        log.flush()
        print(line)
        pending.append((r.frame + 25, n))

    return cb


r.pb.hook_register(0, 0x0940, on("0:0940"), None)
r.pb.hook_register(1, 0x5683, on("1:5683"), None)


def tick(k=1):
    for _ in range(k):
        r.tick(1)
        while pending and pending[0][0] <= r.frame:
            _, i = pending.pop(0)
            r.tick(1, True)
            r.pb.screen.image.convert("RGB").save(os.path.join(outdir, "s%02d.png" % i))
            r.dump(os.path.join(outdir, "s%02d.bin" % i))


for s in sys.argv[2:]:
    if s.isdigit():
        tick(int(s))
    elif s in ("a", "b", "start", "select", "up", "down", "left", "right"):
        r.pb.button(s, 4)
        tick(12)
    elif s.startswith("until:"):
        p = s.split(":")
        st = int(p[1], 16)
        mx = int(p[2]) if len(p) > 2 else 3000
        k = 0
        while m[0xCB0A] != st and k < mx:
            tick(1)
            k += 1
    elif s.startswith("race"):
        mx = int(s.split(":")[1]) if ":" in s else 12000
        rng = random.Random(3)
        k = 0
        while m[0xCB0A] != 0x0C and k < 3000:
            tick(1)
            k += 1

        r.pb.button_press("b")
        k = 0
        while m[0xCB0A] == 0x0C and k < mx:
            if k % 7 == 0:
                for b in ("left", "right"):
                    r.pb.button_release(b)
                c = rng.choice(("left", "right", None, None))
                if c:
                    r.pb.button_press(c)
            tick(1)
            k += 1

        for b in ("b", "left", "right"):
            r.pb.button_release(b)
    elif s == "wait":
        last = None
        stable = 0
        while stable < 60:
            tick(1)
            cur = (m[0xCB0A], m[0xFF47], m[0xFF48], m[0xFF49], m[0xFF40] & 0x1F)
            stable = stable + 1 if cur == last else 0
            last = cur
    elif s.startswith("hold:"):
        r.pb.button_press(s[5:])
    elif s.startswith("rel:"):
        r.pb.button_release(s[4:])
    elif s.startswith("snap:"):
        r.tick(1, True)
        r.pb.screen.image.convert("RGB").save(os.path.join(outdir, s[5:] + ".png"))
        r.dump(os.path.join(outdir, s[5:] + ".bin"))
    elif s.startswith("shot:"):
        r.tick(1, True)
        r.pb.screen.image.convert("RGB").save(os.path.join(outdir, s[5:] + ".png"))
    else:
        sys.exit("bad step " + s)

    print("  after %s: frame %d state %02X" % (s, r.frame, m[0xCB0A]))

print("end frame %d state %02X" % (r.frame, m[0xCB0A]))

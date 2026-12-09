#!/usr/bin/env python3
"""Entry point: hand the judge the sheet of stills this entry's video makes.

Python 3.13, standard library only.  It copies keyframes.jpg (the 8-still
sheet cut from video.mp4 at its root) to /output/entry.png, checks the copy
against the gate's size cap and prints the path.
"""

import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
SHEET = os.path.join(HERE, "keyframes.jpg")
OUT = "/output/entry.png"
MAX_BYTES = 1_048_576


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    shutil.copyfile(SHEET, OUT)
    size = os.path.getsize(OUT)
    if size > MAX_BYTES:
        print("warning: entry.png is %d bytes, over the gate's cap" % size)
    print(OUT)


if __name__ == "__main__":
    main()

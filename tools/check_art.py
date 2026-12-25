"""Offline rendering check for all handovers, nose contact and clipping during input."""

import argparse
import os
import sys
from itertools import permutations
from pathlib import Path
from time import perf_counter

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter

from desk_rat import art
from desk_rat.core import CHARACTERS, HANDOVER, Animator, Frame
from desk_rat.settings import DEFAULT_WIDTH, MAX_WIDTH, MIN_WIDTH, RATIO, STYLES


def capture(image, frame, style):
    image.fill(Qt.GlobalColor.transparent)
    with QPainter(image) as painter:
        art.paint(painter, QRectF(image.rect()), frame, style)
    w, h = image.width(), image.height()
    data = image.constBits()
    assert image.pixelColor(w // 2, round(h * 0.78)).alpha() > 70
    # A tail can pass through a side during entrance or exit. Nothing should hit the top.
    if max(data[3 : w * 4 : 4]) > 20 or max(data[-4 * w + 3 :: 4]) > 20:
        return "vertical clip"
    if frame.act != "switch":
        if max(data[3 :: 4 * w]) > 20 or max(data[4 * w - 1 :: 4 * w]) > 20:
            return "side clip"
    if frame.act == "switch" and 0.39 <= frame.progress <= 0.57:
        # In world coordinates both nose tips should touch at (0,126).
        x = round(w / 2 + 5 * min(w / 456, h / 280))
        y = round(h / 2 - 5 * min(w / 456, h / 280))
        if min(image.pixelColor(x + i, y - 1).red() for i in (-2, 1)) < 150:
            return "nose"


def interaction(name):
    for start in (1.0, 4.75, 8.14):
        a = Animator(name, 0)
        a.tap(start)
        for n in range(16):
            yield a.frame(start + n / 30)
        for direction in (40, -40):
            start += 2
            a.pointer(start, direction, True)
            for n in range(22):
                yield a.frame(start + n / 30)
        a.pet(start + 1)
        for n in range(30):
            yield a.frame(start + 1 + n / 30)


def run(full):
    fail = {}
    total = 0
    for style in STYLES:
        for width in (MIN_WIDTH, DEFAULT_WIDTH, MAX_WIDTH):
            target = QImage(width, round(width / RATIO), QImage.Format.Format_RGBA8888)
            start = perf_counter()
            n = 0
            for name in CHARACTERS:
                for frame in interaction(name):
                    issue = capture(target, frame, style)
                    if issue:
                        k = (style, width, name, frame.act, issue)
                        fail.setdefault(k, []).append(round(frame.time, 2))
                    n += 1
            for a, b in permutations(CHARACTERS, 2):
                for step in range(71) if full else [32]:
                    u = step / 70
                    f = Frame(a, "switch", u * HANDOVER, incoming=b, progress=u)
                    issue = capture(target, f, style)
                    if issue:
                        k = (style, width, a, b, issue)
                        fail.setdefault(k, []).append(step)
                    n += 1
            total += n
            print(
                style,
                width,
                n,
                "frames",
                round((perf_counter() - start) * 1000 / n, 2),
                "ms/frame",
                flush=True,
            )
    for key, steps in fail.items():
        print(key, len(steps), steps[:5])
    if fail:
        raise RuntimeError(f"Rendering errors in {len(fail)} combinations")
    print("Verified", total, "frames")


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument(
        "--all", action="store_true", help="Sample 71 instants per handover instead of its midpoint."
    )
    full = args.parse_args().all
    app = QGuiApplication([])
    run(full)

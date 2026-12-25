"""Draw desktop icons and a short preview directly from Hard-working Hamster's production renderer."""

import argparse
import os
import subprocess
import sys
from contextlib import contextmanager, nullcontext
from math import sin
from pathlib import Path

from PIL import Image
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QFont, QGuiApplication, QImage, QPainter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from desk_rat import art, crayon, drawing  # noqa: E402
from desk_rat.core import CHARACTERS, NAMES, Animator, Frame  # noqa: E402
from desk_rat.settings import DEFAULT_STYLE, STYLES  # noqa: E402

ASSETS = ROOT / "assets"
DOCS = ROOT / "docs"
NIGHT = "#314560"
SKY = "#6c95cf"


def canvas(w, h, background=None):
    data = QImage(w, h, QImage.Format.Format_RGBA8888)
    data.fill(drawing.color(background) if background else Qt.GlobalColor.transparent)
    p = QPainter(data)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    return data, p


def icon(size):
    data, p = canvas(size, size)
    with drawing.local(p, sx=size / 256, sy=size / 256):
        drawing.box(p, 20, 24, 216, 216, 50, drawing.fade("#254d61", 0.24))
        drawing.box(p, 20, 19, 216, 216, 50, drawing.gradient(16, 220, "#9bc7f4", "#4e7ccd"))
        drawing.box(p, 22, 21, 212, 212, 48, None, drawing.fade("#f8fbff", 0.57), 2)
        with drawing.local(p, 128, 22, sx=0.89, sy=0.89):
            crayon.body(p, "mouse")
            crayon.face(p, "mouse", t=0.25, look=0.64, sneak=0.9)
        with drawing.local(p, 128, 8, sx=0.78, sy=0.86):
            crayon._board(p)
        for side in (-1, 1):
            crayon.arm(
                p, "mouse", 128 + 48 * side, 161, 128 + 37 * side, 178 - 6 * side, side, -side * 11, 0, 0
            )
        crayon.spark(p, 207, 146, 0.94, "#fff5a7")
        crayon.spark(p, 219, 133, 0.48, "#fffde3")
    p.end()
    return Image.frombytes("RGBA", (size, size), bytes(data.constBits()))


def icons():
    # Redraw each size with vector primitives for clean small launchers.
    big = icon(1024)
    sizes = [icon(size) for size in (16, 24, 32, 48, 64, 96, 128, 256, 512)]
    big.save(ASSETS / "hard-working-hamster.png")
    big.save(ASSETS / "hard-working-hamster.icns", append_images=sizes)
    big.save(
        ASSETS / "hard-working-hamster.ico",
        sizes=[item.size for item in sizes if item.width <= 256],
        append_images=sizes,
    )


def lineup():
    width, height = 1320, 774
    image, p = canvas(width, height, NIGHT)
    p.fillRect(image.rect(), SKY)
    for i, species in enumerate(CHARACTERS):
        row, col = divmod(i, 3)
        x, y = 30 + col * 420, 35 + row * 357
        pose = [
            Frame(species, "type", 1.7, left=0.96, side=0, burst=0.24, look=0.92, sneak=0.98),
            Frame(species, "mouse", 1.6, lean=1, look=-0.83, click=1, sneak=1),
            Frame(species, "snack", 1.12, snack=1),
            Frame(species, "sleep", 1.3, sleep=1, blink=1),
            Frame(species, "love", 1.6, since=0.46, blink=0.95),
            Frame(species, "type", 1.8, right=0.94, side=1, burst=0.37, sneak=1, look=-0.98),
        ][i]
        art.paint(p, QRectF(x, y, 420, 266), pose)
        font = QFont()
        font.setPixelSize(23)
        font.setFamilies(["PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC"])
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        p.setPen(drawing.color("#f3f1e7"))
        p.drawText(QRectF(x + 5, y + 273, 420, 39), Qt.AlignmentFlag.AlignCenter, NAMES[species])
    p.end()
    if not image.save(str(DOCS / "lineup.png")):
        raise OSError("lineup.png")


def profiles(style=DEFAULT_STYLE):
    """Compare each character at the keyboard with its actual walking pose."""
    image, p = canvas(1320, 996, NIGHT)
    if style == "crayon":
        p.fillRect(image.rect(), SKY)
    font = QFont()
    font.setPixelSize(24)
    font.setFamilies(["PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC"])
    font.setWeight(QFont.Weight.DemiBold)
    for i, species in enumerate(CHARACTERS):
        row, col = divmod(i, 2)
        with drawing.local(p, col * 660, row * 322 + 10):
            art.paint(p, QRectF(18, 21, 370, 234), Frame(species, "idle", 1.65), style)
            drawing.shadow(p, 449, 232, 105, 13)
            with drawing.local(p, 438, 12, sx=1.10, sy=1.10):
                art._profile(p, species, 1.61, 0, -1, 0.92, 0, skin=art.illustrator(style))
            p.setPen(drawing.color("#f3f1e7"))
            p.setFont(font)
            p.drawText(QRectF(0, 255, 660, 43), Qt.AlignmentFlag.AlignCenter, NAMES[species])
    p.end()
    name = "profiles.png" if style == DEFAULT_STYLE else "profiles-classic.png"
    if not image.save(str(DOCS / name)):
        raise OSError(name)


def styles():
    """Show the exact same keystroke and pointer click in each style."""
    image, p = canvas(1200, 664, NIGHT)
    font = QFont()
    font.setFamilies(["PingFang SC", "Microsoft YaHei", "Noto Sans CJK SC"])
    font.setPixelSize(27)
    font.setWeight(QFont.Weight.DemiBold)
    p.setFont(font)
    p.fillRect(QRectF(0, 0, 1200, 332), drawing.color(SKY))
    typing = Animator("mouse", 0)
    typing.tap(1.06)
    click = Animator("gerbil", 0)
    click.pointer(1, -20, True)
    shift = Animator("golden", 0)
    shift.change("fancy", 0)
    samples = (typing.frame(1.129), click.frame(1.068), shift.frame(1.32))
    for row, (style, title) in enumerate(STYLES.items()):
        with drawing.local(p, 0, row * 332):
            p.setPen(drawing.color("#fff8e7"))
            p.drawText(
                QRectF(0, 21, 1200, 45),
                Qt.AlignmentFlag.AlignCenter,
                title + ("  ·  默认" if style == DEFAULT_STYLE else "  ·  原版"),
            )
            for col, f in enumerate(samples):
                art.paint(p, QRectF(3 + col * 400, 70, 394, 248), f, style)
    p.end()
    if not image.save(str(DOCS / "styles.png")):
        raise OSError("styles.png")


def handovers(fps):
    a = Animator(CHARACTERS[0], 0)
    for i in range(len(CHARACTERS) * 4 * fps):
        t = i / fps
        cycle, phase = divmod(i, 4 * fps)
        if phase == round(0.12 * fps):
            a.tap(t, "A" if cycle == 0 else "")
        if phase == round(0.75 * fps):
            a.change(CHARACTERS[(cycle + 1) % len(CHARACTERS)], t)
        yield a.frame(t)


def sample_frames(fps):
    # Simulated input timings, including two handovers. No recorded keyboard data.
    a = Animator("mouse", 0)
    for i in range(16 * fps):
        t = i / fps
        if i == round(fps * 0.38) or (1.04 <= t < 2.60 and i % max(1, round(fps * 0.13)) == 0):
            a.tap(t)
        elif 3.15 <= t < 4.56:
            a.pointer(t, 9 * sin(6 * t), i in (round(3.8 * fps), round(4.53 * fps)))
        elif i == fps * 5:
            a.change("golden", t)
        elif i == 8 * fps:
            a.last = t - 8
        elif i == 10 * fps:
            a.last = t - 23
        elif i == 12 * fps:
            a.pet(t)
        elif i == 13 * fps:
            a.change("mouse", t)
        yield a.frame(t)


@contextmanager
def video(filename, fps, w, h):
    encoder = subprocess.Popen(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgba",
            "-s",
            f"{2 * w}x{2 * h}",
            "-framerate",
            str(fps),
            "-i",
            "pipe:0",
            "-an",
            "-c:v",
            "libx264",
            "-crf",
            "16",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(DOCS / filename),
        ],
        stdin=subprocess.PIPE,
    )

    def encode(frame):
        data, p = canvas(w * 2, h * 2, SKY)
        art.paint(p, QRectF(data.rect()), frame)
        p.end()
        encoder.stdin.write(data.constBits())

    try:
        yield encode
    finally:
        encoder.stdin.close()
        if encoder.wait():
            raise RuntimeError("ffmpeg failed")


def preview(with_video):
    fps, w, h = 25, 480, 296
    frames = []
    if with_video:
        with video("handover.mp4", fps, w, h) as encode:
            for frame in handovers(fps):
                encode(frame)
    with video("hard-working-hamster.mp4", fps, w, h) if with_video else nullcontext() as encode:
        for f in sample_frames(fps):
            if encode:
                encode(f)
            data, p = canvas(w, h, SKY)
            art.paint(p, QRectF(data.rect()), f)
            p.end()
            frames.append(Image.frombytes("RGBA", (w, h), bytes(data.constBits())).convert("RGB"))
    sheet = Image.new("RGB", (w * 4, h * 3))
    for i, idx in enumerate((2, 22, 47, 90, 113, 145, 164, 178, 212, 256, 285, 310)):
        sheet.paste(frames[idx], (i % 4 * w, i // 4 * h))
    palette = sheet.quantize(colors=256)
    index = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    index[0].save(
        DOCS / "preview.gif",
        save_all=True,
        append_images=index[1:],
        duration=1000 // fps,
        disposal=1,
        loop=0,
        optimize=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--video", action="store_true", help="Also encode MP4 using ffmpeg.")
    parser.add_argument("--static", action="store_true", help="Only generate icons and character sheets.")
    args = parser.parse_args()
    gui = QGuiApplication([])
    ASSETS.mkdir(exist_ok=True)
    DOCS.mkdir(exist_ok=True)
    icons()
    lineup()
    for style in STYLES:
        profiles(style)
    styles()
    if not args.static:
        preview(args.video)

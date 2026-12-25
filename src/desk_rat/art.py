"""Compose both illustration styles on the same 456 × 280 stage and animation clock."""

from math import pi, sin

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QFont, QFontMetricsF, QImage, QPainter

from . import classic, crayon
from .classic import PINK as PINK
from .core import Frame, smooth
from .drawing import box, color, fade, line, local, oval, shadow
from .settings import DEFAULT_STYLE


def illustrator(style):
    return classic if style == "classic" else crayon


def _burst(p, fr, x, skin):
    if fr.burst >= 1:
        return
    u = fr.burst
    opacity = 1 - smooth((u - 0.53) / 0.47)
    f = 1 if fr.side else -1
    with local(p, x + f * (50 + u * 17), 181 - 56 * u, alpha=opacity):
        if fr.caption:
            # Keep short key names legible on mini widgets without enlarging the pet.
            scale = max(0.01, abs(p.worldTransform().m11()))
            size = min(1.95, max(1.0, 11 / (16 * scale)))
            font = QFont()
            font.setPixelSize(round(16 * size))
            font.setWeight(QFont.Weight.DemiBold)
            fm = QFontMetricsF(font)
            label = fm.elidedText(fr.caption, Qt.TextElideMode.ElideRight, round(83 * size))
            width = fm.horizontalAdvance(label) + 19 * size
            height = 29 * size
            box(
                p,
                -width / 2,
                -height / 2,
                width,
                height,
                11 * size,
                fade("#282839" if skin is classic else crayon.INDIGO, 0.95),
            )
            p.setPen(color("#fff8ee"))
            p.setFont(font)
            p.drawText(QRectF(-width / 2, -height / 2, width, height), Qt.AlignmentFlag.AlignCenter, label)
        else:
            skin.spark(p, 0, 0, 0.88 + 0.22 * sin(u * pi))
            skin.spark(p, 19 * f, -12 * u, 0.47, "#ffcf5a")
            if fr.side:
                skin.cheese(p, f * 25, 22 + u * 10, -40 + u * 82, 0.27)
            else:
                oval(p, 13 * f, 16, 3, 3, "#ffbd48")


def _sleeps(p, t, amount):
    for j in range(3):
        q = (t * 0.47 + j / 3) % 1
        with local(
            p,
            90 + 58 * q,
            111 - q * 75,
            8 + 9 * q,
            0.63 + q * 0.59,
            0.63 + q * 0.59,
            alpha=amount * min(1, q * 8, (1 - q) * 7),
        ):
            line(p, "#60b9b7", 4.5, (0, 0), (14, 0), (0, 15), (14, 15))


def _worker(p, fr, skin, turn=0.0):
    name, t = fr.character, fr.time
    breath = sin(t * 2.6) * 1.65
    lean, sleep, snack = fr.lean, fr.sleep, fr.snack
    sneak, perk = fr.sneak, fr.perk
    tap = max(fr.left, fr.right)
    chew = snack * sin(t * 15)
    excited = fr.act == "love"
    hop = sin(pi * fr.since / 0.96) * abs(sin(fr.since * 8)) * 8 if excited else 0
    mx = -152 + fr.look * 8
    # The eyes move first, the shoulders duck and the ears pop up on release.
    dip = 8 * sneak - 6 * perk + 3 * fr.click
    with local(p, -turn * 6, 192 * 0.105 * turn, sx=1 - 0.26 * turn, sy=1 - 0.105 * turn):
        skin.tail(p, name, t, lean, sneak)
        with local(p, -32 * lean, breath * 0.5 - hop * 0.4 + dip * 0.4, sx=classic.COATS[name].cheeks):
            skin.body(p, name)
        angle = -9 * lean - 8 * sleep + 0.65 * sin(t * 1.32) + 2 * (fr.left - fr.right)
        angle += 5 * sneak * fr.gaze - 4 * perk
        shift = -43 * lean + 8 * sneak * fr.gaze
        height = 125 + breath + 34 * sleep + 7 * lean + 3 * tap + chew * 2 - hop + dip
        with local(p, shift, height, angle):
            with local(p, 0, -125):
                skin.face(p, name, t, fr.blink, fr.gaze, snack, excited, sneak, perk)
    skin.desk(p, fr, mx)
    if snack:
        skin.cheese(p, 0, 207 - snack * 41 + chew * 2.8, -8 + 3 * chew, snack)
    for side, press in [(-1, fr.left), (1, fr.right)]:
        # One paw strikes, the other hovers curled. The reaching paw follows a low arc.
        reach = fr.reach if side == -1 else lean
        hover = sneak * (1 - press) * (1 - reach)
        x = side * (46 + 2.7 * sin(t * 4) * press + 6 * hover)
        y = 191 + breath * 0.48 + press * 17 - 5 * tap * (1 - press) - 6 * hover
        y += sleep * 8 - snack * 21 + 2 * chew - hop * 0.35
        x += side * (12 * sleep - 22 * snack - 22 * turn)
        ax = side * (55 - turn * 19) - 32 * lean
        y -= 18 * turn
        x = x * (1 - reach) + (mx + 2 if side == -1 else 14 - 21 * sneak) * reach
        y += reach * (9 + 5 * fr.click if side == -1 else 5)
        y -= 11 * sin(pi * reach) if side == -1 else 25 * lean * sneak
        angle = -side * (9 + 15 * hover) + (-19 * reach + 16 * fr.click if side == -1 else 0)
        ay = 172 + breath + 18 * sleep + dip * 0.4
        skin.arm(p, name, ax, ay, x, y, side, angle, press, reach, 179 + sleep * 13 - snack * 5)
    _burst(p, fr, -46 if fr.side == 0 else 46, skin)
    if sleep:
        _sleeps(p, t, sleep)
    if excited:
        skin.heart(
            p, 116, 92 - 54 * fr.since, 0.6 + 0.3 * sin(fr.since * pi), 1 - smooth((fr.since - 0.58) / 0.36)
        )
        skin.spark(p, -112, 115 - hop, 0.9)


def _nose_distance(species):
    return 67.5 * classic.COATS[species].cheeks


def _profile(p, species, t, x, direction, moving, together, turn=0.0, skin=classic):
    """Draw one stride and return the world-space grip for the cheese."""
    stride = sin(t * 10) * moving
    bounce = abs(stride) * (12 if species == "jerboa" else 5)
    y = 136 - bounce - turn * 4
    side = 1 - smooth(turn)
    grip = (35 + 7 * stride) * (1 - together) + (_nose_distance(species) - 19) * together
    grip *= side
    with local(p, x, y, sx=direction):
        skin.profile(
            p,
            species,
            direction,
            t,
            stride,
            bounce,
            turn,
            side,
            grip,
            together > 0.85 or moving < 0.15,
            classic.COATS[species].cheeks,
        )
    return x + direction * grip, y + 35


def _handover(p, fr, skin):
    u, t = fr.progress, fr.time
    enter = smooth((u - 0.01) / 0.37)
    leave = smooth((u - 0.61) / 0.31)
    meet = enter * (1 - smooth((u - 0.58) / 0.13))
    old, new = _nose_distance(fr.character), _nose_distance(fr.incoming)
    old_x = old * smooth((u - 0.06) / 0.25) + (384 - old) * leave
    new_x = -345 + (345 - new) * enter + new * smooth((u - 0.67) / 0.27)
    turn = smooth((u - 0.60) / 0.105)
    give = smooth((u - 0.39) / 0.15)
    nx, ny = _profile(
        p, fr.incoming, t, new_x, 1, (1 - meet) * (1 - smooth((u - 0.88) / 0.06)), meet, skin=skin
    )
    ox, oy = _profile(
        p,
        fr.character,
        t,
        old_x,
        -1 if turn < 0.5 else 1,
        (1 - meet) * smooth((u - 0.06) / 0.06),
        meet,
        sin(pi * turn),
        skin,
    )
    cx = nx * (1 - give) + ox * give
    cy = ny * (1 - give) + oy * give - 7 * sin(give * pi)
    skin.cheese(p, cx, cy, -12 + 3 * sin(t * 6) + 22 * turn, 0.82)
    if 0.33 < u < 0.67:
        progress = (u - 0.33) / 0.34
        size = sin(pi * progress) ** 0.5
        skin.heart(p, 0, 91 - 34 * progress, size)
        skin.spark(p, -31, 69 - 17 * progress, 0.72 * size)
        skin.spark(p, 34, 87 - 19 * progress, 0.58 * size)
    skin.desk(p, fr, -151)


def paint(p: QPainter, rect: QRectF, fr: Frame, style=DEFAULT_STYLE):
    """Fit art without stretching even when an OS supplies an arbitrary rectangle."""
    s = min(rect.width() / 456, rect.height() / 280)
    p.save()
    p.setClipRect(rect)
    skin = illustrator(style)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(rect.center())
    p.scale(s, s)
    p.translate(5, -131)
    shadow(p, -12, 230, 191, 23)
    if fr.act != "switch":
        _worker(p, fr, skin)
    elif fr.progress < 0.06 or fr.progress > 0.94:
        u = smooth(min(fr.progress, 1 - fr.progress) / 0.06)
        animal = fr.character if fr.progress < 0.06 else fr.incoming
        _worker(p, Frame(animal, "idle", fr.time, blink=u, look=-u), skin, turn=u)
    else:
        _handover(p, fr, skin)
    p.restore()


def portrait(species, size=128, style=DEFAULT_STYLE):
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    skin = illustrator(style)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = size / 232
    with local(p, size / 2, size * 0.1, sx=s, sy=s):
        skin.face(p, species)
    p.end()
    return image

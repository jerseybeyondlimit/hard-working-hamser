"""Small dry-pastel brushes for the illustrated skin. No disk or frame-dependent noise."""

from functools import lru_cache, wraps
from math import hypot
from random import Random

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QImage, QPainter, QPainterPath, QTransform

from .drawing import brush, fade, line, local, pen


@lru_cache(maxsize=2)
def _grain(fine):
    # Sparse indigo and warm paper flecks. Use RGBA bytes, independent of endianness.
    width = 263
    count = width * width
    rng = Random(71 if fine else 523)
    noise = rng.randbytes(count)
    rgba = bytearray(4 * count)
    for i, (dark, light) in enumerate(((71, 255), (51, 248), (66, 223))):
        rgba[i::4] = noise.translate(bytes([dark] * 128 + [light] * 128))
    scale = 0.39 if fine else 0.20
    rgba[3::4] = noise.translate(bytes(round(scale * abs(k - 128) ** 2 / 128) for k in range(256)))
    image = QImage(rgba, width, width, QImage.Format.Format_RGBA8888).convertToFormat(
        QImage.Format.Format_ARGB32_Premultiplied
    )
    pattern = QBrush(image)
    pattern.setTransform(
        QTransform().scale(0.69, 0.69) if fine else QTransform().rotate(19).scale(2.4, 1.6)
    )
    return pattern


def stamp(x, y, width, height, *, grain=1.0):
    """Bake a local, immutable piece once per design, never once per pose or screen size."""
    bounds = QRectF(x, y, width, height)

    def wrap(draw):
        @lru_cache(maxsize=16)
        def render(*design):
            data = QImage(width * 3, height * 3, QImage.Format.Format_ARGB32_Premultiplied)
            data.fill(Qt.GlobalColor.transparent)
            with QPainter(data) as painter:
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                painter.scale(3, 3)
                painter.translate(-x, -y)
                draw(painter, *design)
                # SourceAtop keeps the fur's alpha, including individual hairs.
                painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceAtop)
                painter.setOpacity(grain)
                for fine in (False, True):
                    painter.fillRect(bounds, _grain(fine))
            return data

        @lru_cache(maxsize=32)
        def mipmap(level, *design):
            return render(*design).scaled(
                width * level,
                height * level,
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )

        @wraps(draw)
        def paint(p, *design):
            tr = p.deviceTransform()
            scale = hypot(tr.m11(), tr.m12())
            image = render(*design) if scale > 1.9 else mipmap(1 if scale < 0.85 else 2, *design)
            p.drawImage(bounds, image)

        return paint

    return wrap


def rough(p, ink, start, *points, fuzz=1.6, seed=0):
    """A filled patch with uneven dry strokes across its contour."""
    path = QPainterPath(QPointF(*start))
    for pt in points:
        if len(pt) == 2:
            path.lineTo(*pt)
        elif len(pt) == 4:
            path.quadTo(*pt)
        else:
            path.cubicTo(*pt)
    path.closeSubpath()
    p.fillPath(path, brush(ink))
    rng = Random(seed)
    pts = path.toFillPolygon()
    layers = ([], [], [])
    for a, b in zip(pts, list(pts)[1:], strict=False):
        dx, dy = b.x() - a.x(), b.y() - a.y()
        length = hypot(dx, dy)
        if length < 0.01:
            continue
        count = max(1, round(length * 1.65))
        for i in range(count):
            u = (i + rng.random()) / count
            x, y = a.x() + dx * u, a.y() + dy * u
            # Vary the rake of the hairs rather than drawing a radial halo.
            size = (0.2 + rng.random() ** 2) * fuzz
            rake = rng.uniform(-0.89, 0.89)
            ex = (dy + dx * rake) * size / length
            ey = (-dx + dy * rake) * size / length
            layers[i % 3].append(QLineF(x - ex, y - ey, x + ex, y + ey))
    for strokes, opacity, weight in zip(layers, (0.26, 0.43, 0.64), (1.75, 1.26, 0.77), strict=True):
        with local(p, alpha=opacity):
            p.setPen(pen(ink, weight))
            p.drawLines(strokes)


def rub(p, x, y, rx, ry, ink, *, fuzz=1.35, seed=0):
    """One irregular rounded daub, deliberately off centre."""
    rough(
        p,
        ink,
        (x - rx, y),
        (x - rx, y - 0.61 * ry, x - 0.52 * rx, y - ry, x + 0.07 * rx, y - ry),
        (x + 0.61 * rx, y - ry, x + rx, y - 0.51 * ry, x + rx, y + 0.05 * ry),
        (x + rx, y + 0.76 * ry, x + 0.45 * rx, y + ry, x, y + ry),
        (x - 0.71 * rx, y + ry, x - rx, y + 0.53 * ry, x - rx, y),
        fuzz=fuzz,
        seed=seed,
    )


def pencil(p, ink, weight, start, *points):
    # The secondary line runs alongside the centre stroke like a worn pencil tip.
    line(p, ink, weight, start, *points)
    with local(p, -0.55, 0.72):
        line(p, fade(ink, 0.36), weight * 0.69, start, *points)

"""Shared painter primitives. Logical coordinates use a 456 × 280 canvas."""

from contextlib import contextmanager
from functools import lru_cache

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainterPath, QPen, QRadialGradient

from .core import clamp

NO = Qt.PenStyle.NoPen


@lru_cache(maxsize=160)
def color(value):
    return QColor(value)


def fade(value, alpha):
    c = QColor(value)
    c.setAlphaF(clamp(alpha))
    return c


def gradient(y, h, top, bottom):
    g = QLinearGradient(0, y, 0, y + h)
    g.setColorAt(0, color(top))
    g.setColorAt(1, color(bottom))
    return QBrush(g)


def brush(fill):
    if isinstance(fill, str):
        return color(fill)
    return fill if fill is not None else Qt.BrushStyle.NoBrush


def pen(stroke, weight=1):
    if not stroke:
        return NO
    p = QPen(color(stroke) if isinstance(stroke, str) else stroke)
    p.setWidthF(weight)
    p.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return p


@contextmanager
def local(p, x=0, y=0, angle=0, sx=1, sy=1, alpha=1):
    p.save()
    p.translate(x, y)
    if angle:
        p.rotate(angle)
    if sx != 1 or sy != 1:
        p.scale(sx, sy)
    if alpha < 1:
        p.setOpacity(p.opacity() * clamp(alpha))
    try:
        yield
    finally:
        p.restore()


def oval(p, x, y, rx, ry, fill, stroke=None, weight=1):
    p.setPen(pen(stroke, weight))
    p.setBrush(brush(fill))
    p.drawEllipse(QPointF(x, y), rx, ry)


def box(p, x, y, w, h, r, fill, stroke=None, weight=1):
    p.setPen(pen(stroke, weight))
    p.setBrush(brush(fill))
    p.drawRoundedRect(QRectF(x, y, w, h), r, r)


def shape(p, fill, start, *points, stroke=None, width=1):
    path = QPainterPath(QPointF(*start))
    for pt in points:
        if len(pt) == 2:
            path.lineTo(*pt)
        elif len(pt) == 4:
            path.quadTo(*pt)
        else:
            path.cubicTo(*pt)
    if fill is not None:
        path.closeSubpath()
    p.setPen(pen(stroke, width))
    p.setBrush(brush(fill))
    p.drawPath(path)


def line(p, ink, weight, start, *points):
    shape(p, None, start, *points, stroke=ink, width=weight)


def shadow(p, x, y, w, h, alpha=0.24):
    with local(p, x, y, sx=w, sy=h):
        g = QRadialGradient(0, 0, 1)
        g.setColorAt(0, fade("#29213e", alpha))
        g.setColorAt(1, fade("#29213e", 0))
        oval(p, 0, 0, 1, 1, QBrush(g))

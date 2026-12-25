"""Geometry shared by the overlay, gesture handlers and regression tests."""

from math import ceil

from PySide6.QtCore import QPoint, QRect, Qt

from .settings import MAX_WIDTH, MIN_WIDTH, RATIO

E = Qt.Edge


# Logical pixels, independent of display scaling. Cover the full corner markers.
EDGE_MARGIN = 10
CORNER_MARGIN = 14


def edges_at(point: QPoint, size, margin=EDGE_MARGIN):
    if (
        min(point.x(), size.width() - 1 - point.x()) < CORNER_MARGIN
        and min(point.y(), size.height() - 1 - point.y()) < CORNER_MARGIN
    ):
        margin = CORNER_MARGIN
    edges = E(0)
    if point.x() < margin:
        edges |= E.LeftEdge
    elif point.x() >= size.width() - margin:
        edges |= E.RightEdge
    if point.y() < margin:
        edges |= E.TopEdge
    elif point.y() >= size.height() - margin:
        edges |= E.BottomEdge
    return edges


def edge_cursor(edges):
    cursors = Qt.CursorShape
    if edges in (E.LeftEdge | E.TopEdge, E.RightEdge | E.BottomEdge):
        return cursors.SizeFDiagCursor
    if edges in (E.LeftEdge | E.BottomEdge, E.RightEdge | E.TopEdge):
        return cursors.SizeBDiagCursor
    if edges & (E.LeftEdge | E.RightEdge):
        return cursors.SizeHorCursor
    if edges:
        return cursors.SizeVerCursor
    return cursors.OpenHandCursor


def width_for_height(height):
    # Inverse of round(w / RATIO), including widths that round down to height.
    return ceil((height + 0.5) * RATIO) - 1


def fit(frame: QRect, area: QRect):
    w = min(max(MIN_WIDTH, frame.width()), MAX_WIDTH, area.width(), width_for_height(area.height()))
    h = round(w / RATIO)
    return QRect(
        max(area.x(), min(area.right() + 1 - w, frame.x())),
        max(area.y(), min(area.bottom() + 1 - h, frame.y())),
        w,
        h,
    )


def restore(prefs, screens):
    """Choose the display with the most overlap. Never strand a pet off-screen."""
    width = prefs.width
    height = round(width / RATIO)
    if prefs.x is not None and prefs.y is not None:
        old = QRect(prefs.x, prefs.y, width, height)
        visible = [(box.intersected(old), box) for box in screens if old.intersects(box)]
        if visible:
            _, area = max(visible, key=lambda pair: pair[0].width() * pair[0].height())
            return fit(old, area)
    screen = screens[0]
    return fit(QRect(screen.right() - width - 23, screen.bottom() - height - 19, width, height), screen)


def resize_from(frame: QRect, edges, delta: QPoint, area: QRect):
    """Anchor the opposite corner or the midpoint of the opposite side."""
    dx = -delta.x() if edges & E.LeftEdge else delta.x()
    dy = -delta.y() if edges & E.TopEdge else delta.y()
    horiz, vert = edges & (E.LeftEdge | E.RightEdge), edges & (E.TopEdge | E.BottomEdge)
    if horiz and vert:
        change = (dx + dy / RATIO) / (1 + 1 / (RATIO * RATIO))
    else:
        change = dx if horiz else dy * RATIO
    x, y = frame.x(), frame.y()
    if edges & E.LeftEdge:
        limit_x = frame.right() - area.left() + 1
    elif edges & E.RightEdge:
        limit_x = area.right() - frame.left() + 1
    else:
        limit_x = frame.width() + 2 * min(frame.left() - area.left(), area.right() - frame.right())
    if edges & E.TopEdge:
        limit_y = frame.bottom() - area.top() + 1
    elif edges & E.BottomEdge:
        limit_y = area.bottom() - frame.top() + 1
    else:
        limit_y = frame.height() + 2 * min(frame.top() - area.top(), area.bottom() - frame.bottom())
    w = max(MIN_WIDTH, min(MAX_WIDTH, round(frame.width() + change), limit_x, width_for_height(limit_y)))
    h = round(w / RATIO)
    if edges & E.LeftEdge:
        x += frame.width() - w
    elif not horiz:
        x += round((frame.width() - w) / 2)
    if edges & E.TopEdge:
        y += frame.height() - h
    elif not vert:
        y += round((frame.height() - h) / 2)
    return fit(QRect(x, y, w, h), area)

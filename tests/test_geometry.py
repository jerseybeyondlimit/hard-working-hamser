import pytest
from PySide6.QtCore import QPoint, QRect, QSize, Qt

from desk_rat.geometry import E, edge_cursor, edges_at, fit, resize_from, restore, width_for_height
from desk_rat.settings import MAX_WIDTH, MIN_WIDTH, RATIO, Preferences

L, R, T, B = E.LeftEdge, E.RightEdge, E.TopEdge, E.BottomEdge
PRIMARY = QRect(0, 25, 1540, 975)
LEFT = QRect(-1920, -70, 1920, 1080)


@pytest.mark.parametrize(
    ("edge", "x", "y"),
    [
        (L, -1, 0),
        (R, 1, 0),
        (T, 0, -1),
        (B, 0, 1),
        (L | T, -1, -1),
        (L | B, -1, 1),
        (R | T, 1, -1),
        (R | B, 1, 1),
    ],
)
def test_drag_all_eight_handles_preserves_anchors_and_ratio(edge, x, y):
    original = QRect(583, 355, 296, round(296 / RATIO))
    point = QPoint({-1: 4, 0: 149, 1: 295}[x], {-1: 1, 0: 94, 1: 180}[y])
    assert edges_at(point, original.size()) == edge
    assert edge_cursor(edge) != Qt.CursorShape.OpenHandCursor
    assert resize_from(original, edge, QPoint(), PRIMARY) == original
    for amount in [-9999, -64, 64, 9999]:
        changed = resize_from(original, edge, QPoint(amount * x, amount * y), PRIMARY)
        assert PRIMARY.contains(changed)
        assert MIN_WIDTH <= changed.width() <= MAX_WIDTH
        assert changed.height() == round(changed.width() / RATIO)
        assert (changed.width() > original.width()) == (amount > 0)
        if amount == -9999:
            assert changed.width() == MIN_WIDTH
        if x < 0:
            assert changed.right() == original.right()
        elif x > 0:
            assert changed.left() == original.left()
        else:
            assert abs(changed.center().x() - original.center().x()) <= 1
        if y < 0:
            assert changed.bottom() == original.bottom()
        elif y > 0:
            assert changed.top() == original.top()
        else:
            assert abs(changed.center().y() - original.center().y()) <= 1


def test_primary_default_and_monitor_changes():
    assert not edges_at(QPoint(20, 26), QSize(200, 123))
    fresh = restore(Preferences(), [PRIMARY, LEFT])
    assert fresh.right() == PRIMARY.right() - 24 and fresh.bottom() == PRIMARY.bottom() - 20
    prefs = Preferences(character="jerboa", x=-1278, y=-30, width=284)
    before = restore(prefs, [PRIMARY, LEFT])
    assert LEFT.contains(before) and before.topLeft() == QPoint(-1278, -30)
    after = restore(prefs, [PRIMARY])
    assert PRIMARY.contains(after)
    prefs.x, prefs.y = -215, 90
    assert LEFT.contains(restore(prefs, [PRIMARY, LEFT]))
    prefs.x = -45
    assert PRIMARY.contains(restore(prefs, [PRIMARY, LEFT]))
    tiny = QRect(-300, 0, 290, 140)
    assert tiny.contains(fit(QRect(-260, 19, 860, 528), tiny))


def test_clamped_height_never_changes_when_a_resize_starts_at_a_screen_edge():
    for w in range(MIN_WIDTH, MAX_WIDTH + 1):
        h = round(w / RATIO)
        assert w <= width_for_height(h) and round(width_for_height(h) / RATIO) == h
        old = QRect(0, PRIMARY.bottom() + 1 - h, w, h)
        assert resize_from(old, R, QPoint(), PRIMARY) == old

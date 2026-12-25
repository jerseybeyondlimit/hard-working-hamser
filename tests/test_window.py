import json
import time

import pytest
from PySide6.QtCore import QPoint, QRectF, Qt, QTimer
from PySide6.QtGui import QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from desk_rat import art, inputs
from desk_rat.app import SingleInstance
from desk_rat.core import CHARACTERS, HANDOVER, NAMES, Animator
from desk_rat.settings import DEFAULT_WIDTH, MAX_WIDTH, MIN_WIDTH, RATIO, STYLES, Preferences
from desk_rat.window import PetWindow, flags


class StubSource(inputs.Source):
    def start(self):
        self.active = True


@pytest.fixture
def pet(qt, monkeypatch, tmp_path):
    monkeypatch.setattr(inputs, "session_type", lambda: "x11")
    monkeypatch.setattr(inputs, "create_source", lambda w, k: StubSource(w))
    monkeypatch.setattr("desk_rat.window.QSystemTrayIcon.isSystemTrayAvailable", lambda: False)
    window = PetWindow(tmp_path / "prefs.json")
    window.show()
    qt.processEvents()
    yield window
    window.close()
    window.deleteLater()
    qt.processEvents()


def test_default_focus_and_layer_flags(pet):
    assert pet.isVisible() and pet.prefs.pinned and pet.source.active
    assert not pet.source.labels
    assert pet.width() == DEFAULT_WIDTH
    assert pet.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    assert pet.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    assert pet.focusPolicy() == Qt.FocusPolicy.NoFocus
    for system in ("windows", "x11", "wayland", "mac"):
        for pinned in (True, False):
            value = flags(system, pinned)
            assert value & Qt.WindowType.WindowDoesNotAcceptFocus
            assert value & Qt.WindowType.FramelessWindowHint
            if system != "mac":
                assert value & (
                    Qt.WindowType.WindowStaysOnTopHint if pinned else Qt.WindowType.WindowStaysOnBottomHint
                )
    pet.set_pinned(False)
    assert not pet.prefs.pinned and pet.isVisible()
    assert pet.windowFlags() & Qt.WindowType.WindowStaysOnBottomHint
    pet.set_pinned(True)
    assert pet.windowFlags() & Qt.WindowType.WindowStaysOnTopHint


def test_real_labels_need_explicit_consent_and_never_persist(pet):
    pet.tap("F4")
    assert not pet.anim.frame(time.monotonic()).caption
    decisions = []

    def choose(accept):
        box = QApplication.activeModalWidget()
        if not isinstance(box, QMessageBox):
            return
        decisions.append(box.defaultButton().text())
        button = next(b for b in box.buttons() if b.text() == ("仅本次开启" if accept else "保留装饰"))
        button.click()

    def trigger_menu():
        pet.open_menu(QPoint(100, 100))
        action = next(a for a in pet.menu.actions() if a.text().startswith("显示真实键名"))
        assert action.isEnabled() and action.isChecked() == pet.source.labels
        pet.menu.close()
        action.trigger()

    for allow in (False, True):
        QTimer.singleShot(10, lambda answer=allow: choose(answer))
        trigger_menu()
        assert pet.source.labels is allow
    assert decisions == ["保留装饰", "保留装饰"]
    last_side = pet.anim.side
    pet.tap("F4")
    frame = pet.anim.frame(time.monotonic())
    assert frame.caption == "F4" and frame.act == "type" and frame.side != last_side
    pet.remember()
    prefs = json.loads(pet.path.read_bytes())
    assert "F4" not in str(prefs) and "labels" not in prefs
    trigger_menu()
    assert not pet.source.labels and not pet.anim.frame(time.monotonic()).caption
    for action in (pet.hide, pet.play_demo, pet.toggle_sync, pet.close):
        assert pet.source.set_labels(True)
        pet.tap("Tab")
        action()
        assert not pet.anim.frame(time.monotonic()).caption
        assert not pet.source.labels and not pet.source.active
        if action == pet.hide:
            pet.show()
        elif action == pet.play_demo:
            pet.stop_demo()
        elif action == pet.toggle_sync:
            pet.toggle_sync()
    assert pet.quit_started and not pet.ticker.isActive()


def test_menu_switch_quit_restore_and_save(pet, qt):
    pet.open_menu(QPoint(100, 100))
    top = pet.menu
    group = top.actions()[0].menu()
    assert [a.text() for a in group.actions()] == list(NAMES.values())
    target = group.actions()[-1]
    target.trigger()
    top.close()
    qt.processEvents()
    assert pet.anim.selected == "jerboa"
    pet.move(24, 47)
    pet.resize(400, round(400 / RATIO))
    pet.set_pinned(False)
    pet.toggle_sync()
    pet.remember()
    prefs = Preferences.read(pet.path)
    assert prefs == Preferences(character="jerboa", width=400, x=24, y=47, pinned=False, sync=False)
    pet.reset_location()
    assert pet.width() == DEFAULT_WIDTH
    pet.hide()
    assert not pet.source.active and not pet.ticker.isActive()
    pet.open_menu(QPoint(100, 100))
    actions = pet.menu.actions()
    assert actions[0].text() == "显示小鼠"
    actions[0].trigger()
    assert pet.isVisible() and not pet.source.active
    assert actions[-1].text() == "退出 Hard-working Hamster"
    actions[-1].trigger()
    assert pet.quit_started and not pet.isVisible()
    assert Preferences.read(pet.path).character == "jerboa"


def test_demo_runs_all_poses_without_input_or_saving(qt, tmp_path):
    path = tmp_path / "demo.json"
    w = PetWindow(path, demo=True)
    w.show()
    assert w.preview and not w.source.active and w.demo_start
    t = w.demo_start
    for seconds, state in [(1, "type"), (3.5, "mouse"), (6, "snack"), (8, "sleep")]:
        w.demo_tick(t + seconds)
        assert w.anim.frame(t + seconds + 0.05).act == state
    w.demo_tick(t + 11)
    assert w.demo_start == t + 11
    w.close()
    assert not path.exists() and not w.ticker.isActive()


def test_single_instance_visible_wakeup(pet, qt, tmp_path):
    first = SingleInstance(tmp_path)
    second = SingleInstance(tmp_path)
    assert first.acquire()
    try:
        first.connect(pet)
        pet.hide()
        assert not second.acquire()
        for _ in range(40):
            if pet.isVisible():
                break
            QTest.qWait(50)
        assert pet.isVisible()
    finally:
        first.release()
    assert second.acquire()
    second.release()


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("width", [MIN_WIDTH, DEFAULT_WIDTH, MAX_WIDTH])
def test_all_characters_render_on_transparency_at_every_size(qt, width, style):
    outputs = set()
    height = round(width / RATIO)
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    for i, name in enumerate(CHARACTERS):
        anim = Animator(name, 0)
        frames = [anim.frame(t) for t in (0, 2.25, 10, 30)]
        anim.tap(31, "Space")
        frames.append(anim.frame(31.07))
        anim.pointer(32, -7, clicked=True)
        frames.append(anim.frame(32.12))
        anim.pet(33)
        frames.append(anim.frame(33.41))
        anim.change(CHARACTERS[(i + 1) % 6], 34)
        frames.extend(anim.frame(34 + HANDOVER * u) for u in (0.05, 0.2, 0.5, 0.64, 0.93))
        for frame in frames:
            image.fill(Qt.GlobalColor.transparent)
            painter = QPainter(image)
            art.paint(painter, QRectF(image.rect()), frame, style)
            painter.end()
            assert image.pixelColor(0, 0).alpha() == 0
            assert image.pixelColor(width // 2, int(height * 0.78)).alpha() > 70
            if frame.act == "idle" and not frame.time:
                outputs.add(hash(bytes(image.constBits())))
    assert len(outputs) == 6


def test_tray_menu_stays_usable_when_hidden(pet):
    from PySide6.QtWidgets import QMenu

    pet.tray_menu = QMenu(pet)
    pet.tray = object()
    try:
        for _ in range(4):
            pet.refresh_tray_menu()
            visible = pet.tray_menu.actions()
            assert len([a for a in visible if a.text().startswith("换班")]) == 1
            assert len(visible[0].menu().actions()) == 6
        next(a for a in visible if a.text() == "暂时隐藏").trigger()
        assert not pet.isVisible() and not pet.source.active
        pet.refresh_tray_menu()
        seen = pet.tray_menu.actions()
        assert seen[0].text() == "显示小鼠" and seen[-1].text() == "退出 Hard-working Hamster"
        seen[0].trigger()
        assert pet.isVisible() and pet.source.active and not pet.source.labels
    finally:
        pet.tray = None


def test_wayland_exposes_local_fallback_and_sizing(qt, monkeypatch, tmp_path):
    monkeypatch.setattr(inputs, "session_type", lambda: "wayland")
    monkeypatch.setattr("desk_rat.window.QSystemTrayIcon.isSystemTrayAvailable", lambda: False)
    w = PetWindow(tmp_path / "p.json")
    w.show()
    try:
        assert not w.source.active
        w.open_menu(QPoint(80, 40))
        actions = {a.text(): a for a in w.menu.actions()}
        w.menu.close()
        assert not actions["Wayland · 仅组件内互动"].isEnabled()
        assert not actions["实际层级由桌面环境管理"].isEnabled()
        assert not any("键名" in name for name in actions)
        presets = actions["小鼠大小"].menu().actions()
        for action, expected in zip(presets, (192, 296, 456, 648), strict=True):
            action.trigger()
            assert w.width() == expected
            assert w.height() == round(expected / RATIO)
        actions["请求仅桌面显示"].trigger()
        assert not w.prefs.pinned
        assert Preferences.read(w.path).x is None
        assert Preferences.read(w.path).width == 648
    finally:
        w.close()


def test_mapped_position_reapplied_without_undoing_user_resize(pet):
    initial = pet._initial_rect
    pet.move(0, 0)
    pet.restore_after_map()
    assert pet.geometry() == initial
    pet.preset(456)
    assert not pet._mapped.isActive()
    assert pet.width() == 456


def _mouse_event(pet, local, kind="MouseMove", pressed=False, offset=None):
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QMouseEvent

    left, none = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
    pos = pet.mapToGlobal(local) + (offset or QPoint())
    event = QMouseEvent(
        getattr(QEvent.Type, kind),
        local.toPointF(),
        pos.toPointF(),
        none if kind == "MouseMove" else left,
        left if pressed else none,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(pet, event)


def test_hover_recovers_on_move_without_enter_even_when_sync_paused(pet):
    from PySide6.QtCore import QEvent

    pet.toggle_sync()
    assert not pet.source.active
    pet.hovered = False
    _mouse_event(pet, QPoint(5, 65))
    assert pet.hovered and pet.cursor().shape() == Qt.CursorShape.SizeHorCursor
    QApplication.sendEvent(pet, QEvent(QEvent.Type.Leave))
    assert pet.hovered and pet._leave.isActive()
    _mouse_event(pet, pet.buttons()["quit"].center())
    assert pet.hovered and pet.hover_button == "quit" and not pet._leave.isActive()
    assert pet.cursor().shape() == Qt.CursorShape.PointingHandCursor


def test_missing_enter_and_false_leave_get_corrected_across_menu_and_hide(pet, monkeypatch):
    from PySide6.QtCore import QEvent

    cursor = pet.mapToGlobal(QPoint(6, 7))
    monkeypatch.setattr("desk_rat.window.QCursor.pos", lambda: cursor)
    pet.hovered = False
    pet.tick()
    assert pet.hovered
    QApplication.sendEvent(pet, QEvent(QEvent.Type.Leave))
    pet._finish_leave()
    assert pet.hovered
    pet.open_menu(cursor)
    cursor = QPoint(-4000, -4000)
    pet._finish_leave()
    assert pet.hovered
    pet.menu.close()
    pet._finish_leave()
    assert not pet.hovered
    pet.hide()
    cursor = pet.mapToGlobal(QPoint(8, 8))
    pet.show()
    assert pet.hovered
    pet.hide()
    assert not pet.hovered and not pet._leave.isActive()


@pytest.mark.parametrize(
    "direction", [(-1, 0), (1, 0), (0, 1), (0, -1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
)
def test_each_visible_handle_can_resize_from_inside_and_across_edge(pet, direction):
    dx, dy = direction
    pet.move(160, 170)
    before = pet.geometry()
    x = (before.width() - 6 if dx > 0 else 5) if dx else before.width() // 2
    y = (before.height() - 6 if dy > 0 else 5) if dy else before.height() // 2
    handle = QPoint(x, y)
    _mouse_event(pet, handle)
    assert pet.hovered
    _mouse_event(pet, handle, "MouseButtonPress", True)
    assert pet.drag is not None and pet.drag[2]
    _mouse_event(pet, handle, pressed=True, offset=QPoint(dx * 35, dy * 22))
    pet._defer_leave()
    pet._finish_leave()
    assert pet.hovered and pet.width() > before.width()
    assert pet.height() == round(pet.width() / RATIO)
    _mouse_event(pet, handle, "MouseButtonRelease")
    assert not pet.drag and not pet.pressed


def test_wayland_hover_uses_local_events_only(pet, monkeypatch):
    pet.kind = "wayland"
    pet.toggle_sync()
    monkeypatch.setattr("desk_rat.window.QCursor.pos", lambda: pytest.fail("global position queried"))
    _mouse_event(pet, QPoint(5, 38))
    pet.tick()
    assert pet.hovered
    pet.os_drag = True
    pet._defer_leave()
    pet._finish_leave()
    assert pet.hovered
    pet._finish_native_drag()
    pet._finish_leave()
    assert not pet.hovered


@pytest.mark.parametrize("style", STYLES)
def test_visible_caption_is_attached_to_same_rendered_stroke(qt, style):
    animator = Animator("mouse", 0)
    animator.tap(1)

    def draw():
        frame = animator.frame(1.07)
        image = QImage(456, 280, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        p = QPainter(image)
        art.paint(p, QRectF(image.rect()), frame, style)
        p.end()
        return frame, image

    decor, before = draw()
    animator.add_caption(1.04, "A")
    label, after = draw()
    assert label.caption == "A" and label.left == decor.left and label.right == decor.right
    assert before != after
    animator.clear_caption()
    assert draw()[1] == before


@pytest.mark.parametrize("style", STYLES)
@pytest.mark.parametrize("species", CHARACTERS)
def test_both_profiles_meet_at_nose_and_pass_cheese_in_reach(qt, species, style):
    image = QImage(456, 280, QImage.Format.Format_ARGB32_Premultiplied)
    for facing in (-1, 1):
        image.fill(Qt.GlobalColor.transparent)
        p = QPainter(image)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.translate(228, 0)
        center = -facing * art._nose_distance(species)
        grip = art._profile(p, species, 1.0, center, facing, 0, 1, skin=art.illustrator(style))
        p.end()
        assert grip == pytest.approx((-facing * 19, 171))
        nose = image.pixelColor(228 - facing * 3, 125)
        if style == "classic":
            assert nose.name() == art.PINK
        else:
            assert nose.red() > 180 and nose.green() < 140 and nose.alpha() > 200
        assert image.pixelColor(228 + facing * 4, 125).alpha() == 0


def test_wayland_release_restores_handle_without_a_second_enter(pet, monkeypatch):
    pet.kind = "wayland"
    monkeypatch.setattr("desk_rat.window.QCursor.pos", lambda: pytest.fail("global position queried"))
    pet.os_drag = True
    pet._defer_leave()
    _mouse_event(pet, QPoint(5, 38), "MouseButtonRelease")
    pet._finish_leave()
    assert not pet.os_drag and pet.hovered
    assert pet.cursor().shape() == Qt.CursorShape.SizeHorCursor


def test_style_menu_is_exclusive_and_remembers_real_choice_without_reset(pet, qt):
    pet.source.set_labels(True)
    pet.tap("Space")
    now = time.monotonic()
    stroke = pet.anim.frame(now)
    old_icon = pet.windowIcon().cacheKey()
    assert stroke.caption and stroke.left and pet.prefs.style == "crayon"
    pet.open_menu(QPoint(100, 100))
    style = next(a.menu() for a in pet.menu.actions() if a.text().startswith("画风"))
    assert [a.text() for a in style.actions()] == ["蜡笔绘本", "软糖插画"]
    assert [a.isChecked() for a in style.actions()] == [True, False]
    style.actions()[1].trigger()
    assert [a.isChecked() for a in style.actions()] == [False, True]
    assert pet.prefs.style == "classic" and pet.windowIcon().cacheKey() != old_icon
    assert pet.anim.frame(now) == stroke and pet.source.labels and pet.source.active
    style.actions()[1].trigger()
    assert style.actions()[1].isChecked()
    pet.menu.close()
    pet.set_art_style("unknown")
    assert "Space" not in pet.path.read_text() and "labels" not in pet.path.read_text()
    restored = PetWindow(pet.path)
    try:
        assert restored.prefs.style == "classic" and not restored.source.labels
    finally:
        restored.close()
        restored.deleteLater()


def test_switch_style_while_hidden_from_tray_and_during_queued_handover(pet):
    from unittest.mock import Mock

    from PySide6.QtWidgets import QMenu

    pet.tray_menu = QMenu(pet)
    pet.tray = Mock()
    try:
        pet.change("jerboa")
        pet.change("dwarf")
        moment = pet.anim.change_time + HANDOVER / 2
        old = pet.anim.frame(moment)
        assert old.incoming == "jerboa" and pet.anim.selected == "dwarf"
        pet.hide()
        pet.refresh_tray_menu()
        menu = next(a.menu() for a in pet.tray_menu.actions() if a.text().startswith("画风"))
        menu.actions()[1].trigger()
        assert not pet.isVisible() and not pet.source.active
        assert pet.anim.frame(moment) == old and pet.anim.selected == "dwarf"
        assert pet.tray.setIcon.call_args.args[0].cacheKey() == pet.icons["dwarf"].cacheKey()
        assert Preferences.read(pet.path).style == "classic"
        pet.show()
        pet.refresh_tray_menu()
        assert (
            next(a for a in pet.tray_menu.actions() if a.text().startswith("画风")).text()
            == "画风 · 软糖插画"
        )
        pet.set_art_style("crayon")
        assert pet.anim.frame(moment) == old and pet.anim.queued == "dwarf"
    finally:
        pet.tray = None


def test_demo_style_does_not_restart_or_touch_preferences(qt, tmp_path):
    path = tmp_path / "demo.json"
    window = PetWindow(path, demo=True)
    try:
        window.show()
        original = window.demo_start
        window.demo_tick(original + 1)
        window.set_art_style("classic")
        assert window.demo_start == original and window.anim.frame(original + 1.03).left
        assert not window.source.active and window.prefs.style == "classic"
    finally:
        window.close()
    assert not path.exists()


@pytest.mark.parametrize("species", CHARACTERS)
def test_illustration_covers_desk_and_face_without_flicker(qt, species):
    a = Animator(species, 0)
    a.tap(1)
    frame = a.frame(1.07)

    def render(style):
        image = QImage(456, 280, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        with QPainter(image) as p:
            art.paint(p, QRectF(image.rect()), frame, style)
        return image

    crayon = render("crayon")
    classic = render("classic")
    assert crayon == render("crayon")
    for x, y, w, h in [(165, 64, 112, 100), (126, 224, 217, 31), (58, 198, 50, 53)]:
        assert crayon.copy(x, y, w, h) != classic.copy(x, y, w, h)
    assert art.portrait(species) != art.portrait(species, style="classic")

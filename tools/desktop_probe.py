"""Exercise the real application window without collecting input or writing user settings."""

import os
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PySide6.QtCore import QEvent, QPointF, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QMouseEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from desk_rat.window import PetWindow  # noqa: E402


def wait_for_wm():
    """A fresh X server can map the test window to (0,0) before Openbox is ready."""
    from Xlib import X, display

    server = display.Display()
    try:
        root = server.screen().root
        atom = server.intern_atom("_NET_SUPPORTING_WM_CHECK")
        for _ in range(120):
            if root.get_full_property(atom, X.AnyPropertyType) is not None:
                return
            time.sleep(0.04)
    finally:
        server.close()
    raise RuntimeError("No EWMH window manager on the test display")


def run():
    if os.getenv("DESK_RAT_WAIT_FOR_WM"):
        wait_for_wm()
    if sys.platform == "win32":
        os.environ["QT_QPA_PLATFORM"] = "windows"
    app = QApplication([])
    if app.platformName() == "cocoa":
        import AppKit

        AppKit.NSApp.setActivationPolicy_(AppKit.NSApplicationActivationPolicyAccessory)
    app.setQuitOnLastWindowClosed(False)
    outcomes = []
    temp = TemporaryDirectory(prefix="desk-rat-check-")
    path = Path(temp.name) / "settings.json"
    pet = PetWindow(path, quiet=True)

    def send(what, pos, offset=None, button=Qt.MouseButton.LeftButton):
        inside = QPointF(*pos)
        absolute = QPointF(pet.mapToGlobal(inside.toPoint()))
        if offset is not None:
            absolute += QPointF(*offset)
        buttons = Qt.MouseButton.NoButton if what == QEvent.Type.MouseButtonRelease else button
        clicked = button if what != QEvent.Type.MouseMove else Qt.MouseButton.NoButton
        event = QMouseEvent(what, inside, absolute, clicked, buttons, Qt.KeyboardModifier.NoModifier)
        app.sendEvent(pet, event)

    def check():
        try:
            print("Backend", app.platformName(), "session", pet.kind, "frame", pet.geometry(), flush=True)
            assert pet.isVisible() and pet.ticker.isActive() and not pet.source.active
            assert pet.windowTitle() == "Hard-working Hamster"
            # Exercise recovery from a leave without a matching enter on a clear edge.
            app.sendEvent(pet, QEvent(QEvent.Type.Leave))
            pet.hovered = False
            send(QEvent.Type.MouseMove, (3, pet.height() // 2), button=Qt.MouseButton.NoButton)
            assert pet.hovered and pet.cursor().shape() == Qt.CursorShape.SizeHorCursor
            edge = pet.grab().toImage()
            assert edge.pixelColor(round(4 * edge.devicePixelRatio()), edge.height() // 2).alpha() > 180
            assert pet.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            if pet.kind == "mac":
                import objc
                import Quartz

                window = objc.objc_object(c_void_p=int(pet.winId())).window()
                print("Mac panel", window.className(), window.level(), flush=True)
                assert window.level() == Quartz.CGWindowLevelForKey(Quartz.kCGFloatingWindowLevelKey)
                assert not window.isKeyWindow()
            screenshot = pet.grab().toImage()
            assert screenshot.pixelColor(0, 0).alpha() < 5
            assert screenshot.pixelColor(screenshot.width() // 2, screenshot.height() // 2).alpha() >= 200
            if output := os.getenv("DESK_RAT_CHECK_DIR"):
                screenshot.save(str(Path(output) / "widget.png"))
            if pet.kind != "wayland":
                original = pet.geometry()
                for pos, offset in [((30, 50), (-50, -60)), ((3, 3), (-34, -21))]:
                    send(QEvent.Type.MouseButtonPress, pos)
                    send(QEvent.Type.MouseMove, pos, offset)
                    send(QEvent.Type.MouseButtonRelease, pos)
                assert pet.x() < original.x() and pet.y() < original.y()
                assert pet.width() > original.width(), pet.geometry()
                pet.set_pinned(False)
                if pet.kind == "mac":
                    assert window.level() < 0
                assert pet.isVisible() and not pet.prefs.pinned
                pet.set_pinned(True)
                assert pet.isVisible() and pet.prefs.pinned
                pet.reset_location()
            send(QEvent.Type.MouseButtonPress, (78, 76), button=Qt.MouseButton.RightButton)
            assert pet.menu and pet.menu.isVisible()
            actions = pet.menu.actions()
            animals = actions[0].menu().actions()
            assert len(animals) == 6
            styles = next(item.menu().actions() for item in actions if item.text().startswith("画风"))
            assert [item.text() for item in styles] == ["蜡笔绘本", "软糖插画"]
            assert [item.isChecked() for item in styles] == [True, False]
            size_actions = next(item.menu().actions() for item in actions if item.text() == "小鼠大小")
            assert len(size_actions) == 4
            pet.menu.close()
            before = pet.windowIcon().cacheKey()
            styles[1].trigger()
            assert pet.prefs.style == "classic" and pet.windowIcon().cacheKey() != before
            assert [item.isChecked() for item in styles] == [False, True]
            pet.repaint()
            size_actions[2].trigger()
            assert pet.width() == 456
            size_actions[1].trigger()
            animals[3].trigger()
            assert pet.anim.selected == "dwarf"
            started = pet.anim.change_time
            styles[0].trigger()
            assert pet.prefs.style == "crayon" and pet.anim.change_time == started
            assert pet.anim.incoming == "dwarf" and not pet.source.active
            pet.hovered = True
            pet.repaint()
            if output := os.getenv("DESK_RAT_CHECK_DIR"):
                pet.grab().save(str(Path(output) / "controls.png"))
            pos = pet.buttons()["quit"].center().toTuple()
            send(QEvent.Type.MouseButtonPress, pos)
            send(QEvent.Type.MouseButtonRelease, pos)
            assert pet.quit_started and not pet.ticker.isActive() and not pet.isVisible()
            assert not path.exists()
            outcomes.append("passed")
        finally:
            pet.close()
            app.quit()

    pet.show()
    QTimer.singleShot(480, check)
    QTimer.singleShot(8000, app.quit)
    app.exec()
    temp.cleanup()
    print("Hard-working Hamster desktop probe:", outcomes, flush=True)
    return 0 if outcomes == ["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(run())

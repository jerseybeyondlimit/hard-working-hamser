"""Check Cocoa rendering using private Quartz objects. Never post events or install a tap."""

import os
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import AppKit
import Quartz as cg
from PySide6.QtCore import QEvent, QPoint, Qt, QTimer
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from desk_rat.inputs.mac import MacSource
from desk_rat.window import PetWindow


def check(pet):
    src = MacSource(pet)
    assert src.secure is not None and not src.active and not src.monitor
    pet.source = src
    pet.ticker.stop()
    pet.preset(456)

    def capture(name):
        if directory := os.getenv("DESK_RAT_CHECK_DIR"):
            assert pet.grab().save(str(Path(directory) / name))

    with (
        patch.object(cg, "CGPreflightListenEventAccess", return_value=True),
        patch.object(cg, "CGEventTapCreate", side_effect=AssertionError("unexpected registration")),
        patch.object(src, "_counts", return_value=(0, 0, 0)) as counts,
        patch.object(src, "_start_monitor", return_value=True),
        patch.object(src, "secure", return_value=False),
    ):
        # Do not call start(), subscribe to any real devices, or request permission.
        src.active = True
        assert src.set_labels(True)
        for i, (key, expected) in enumerate(
            ((0, "A"), (11, "B"), (16, "Y"), (17, "T"), (49, "Space"), (123, "←")), 1
        ):
            event = cg.CGEventCreateKeyboardEvent(None, key, True)
            cg.CGEventSetTimestamp(event, time.monotonic_ns())
            previous = pet.anim.side
            counts.return_value = (i, 0, 0)
            if i % 2 == 0:
                src.sample(time.monotonic())
            src._on_event(None, cg.kCGEventKeyDown, event, None)
            src.sample(time.monotonic())
            f = pet.anim.frame(time.monotonic())
            assert f.act == "type" and f.caption == expected and f.side != previous
            assert max(f.left, f.right) > 0
            if i == 1:
                pet.hovered = False
                capture("key-name.png")
            if i in (2, 4):
                pet.set_art_style("classic" if i == 2 else "crayon")
                assert pet.anim.frame(time.monotonic()).caption == expected
                assert src.active and src.labels
                pet.repaint()
        src.stop()
        assert not src.labels and not pet.anim._caption

    pet.anim.reset(time.monotonic())
    pet.hovered = False
    point = QPoint(pet.width() - 4, pet.height() // 2)
    QApplication.sendEvent(pet, QEvent(QEvent.Type.Leave))
    QApplication.sendEvent(
        pet,
        QMouseEvent(
            QEvent.Type.MouseMove,
            point.toPointF(),
            pet.mapToGlobal(point).toPointF(),
            Qt.MouseButton.NoButton,
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
        ),
    )
    assert pet.hovered and pet.cursor().shape() == Qt.CursorShape.SizeHorCursor
    capture("resize.png")


def run():
    app = QApplication([])
    assert app.platformName() == "cocoa"
    AppKit.NSApp.setActivationPolicy_(AppKit.NSApplicationActivationPolicyAccessory)
    app.setQuitOnLastWindowClosed(False)
    with TemporaryDirectory() as temporary:
        path = Path(temporary) / "unused.json"
        pet = PetWindow(path, quiet=True)
        passed = []

        def exercise():
            try:
                check(pet)
                passed.append(True)
            finally:
                pet.close()

        pet.show()
        QTimer.singleShot(350, exercise)
        QTimer.singleShot(4000, app.quit)
        app.exec()
        assert passed and not path.exists() and not pet.source.active
    print("Cocoa hover and six unposted Quartz events passed with the monitor disabled.")


if __name__ == "__main__":
    run()

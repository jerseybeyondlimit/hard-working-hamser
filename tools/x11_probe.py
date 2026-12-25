"""End-to-end input test. Only run via linux_smoke.sh on its disposable Xvfb display."""

import os
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

if __name__ != "__main__" or not os.getenv("DISPLAY") or not os.getenv("DESK_RAT_PRIVATE_XVFB"):
    sys.exit("Use sh tools/linux_smoke.sh in a headless test container.")

from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtDBus import QDBusConnection, QDBusMessage
from PySide6.QtWidgets import QApplication, QLineEdit
from Xlib import XK, X, display
from Xlib.ext import xtest

from desk_rat.inputs.x11 import XSource
from desk_rat.window import PetWindow


def pump(delay=65):
    loop = QEventLoop()
    QTimer.singleShot(delay, loop.quit)
    loop.exec()


def run():
    display_name = os.environ["DISPLAY"]
    if display_name != os.environ["DESK_RAT_PRIVATE_XVFB"] or not display_name.startswith(":"):
        raise RuntimeError("A private local Xvfb screen is required.")
    with TemporaryDirectory() as tmp:
        app = QApplication([])
        app.setQuitOnLastWindowClosed(False)
        panel = QLineEdit()
        panel.show()
        panel.activateWindow()
        panel.setFocus()
        pump(200)
        assert panel.hasFocus()
        pet = PetWindow(Path(tmp) / "test.json")
        pet.show()
        pump()
        assert isinstance(pet.source, XSource)
        xs = pet.source
        assert xs.active and not xs.labels
        assert panel.hasFocus(), "widget stole focus on launch"
        feeder = display.Display(display_name)

        def tap_key(symbol):
            code = feeder.keysym_to_keycode(XK.string_to_keysym(symbol))
            xtest.fake_input(feeder, X.KeyPress, code)
            xtest.fake_input(feeder, X.KeyRelease, code)
            feeder.sync()
            pump()

        def lock_signal(value):
            event = QDBusMessage.createSignal(
                "/ScreenSaver", "org.freedesktop.ScreenSaver", "ActiveChanged"
            )
            event.setArguments([value])
            assert QDBusConnection.sessionBus().send(event)
            pump()
            assert xs.locked == value

        tap_key("a")
        f = pet.anim.frame(time.monotonic())
        assert f.act == "type" and not f.caption
        assert panel.text() == "a", "normal typing was affected"
        assert xs.set_labels(True)
        tap_key("b")
        f = pet.anim.frame(time.monotonic())
        assert f.caption == "B" and f.act == "type" and max(f.left, f.right) > 0
        tap_key("space")
        assert pet.anim.frame(time.monotonic()).caption == "Space"
        lock_signal(True)
        assert not xs.labels and not pet.anim.frame(time.monotonic()).caption
        assert not xs.set_labels(True)
        before = pet.anim.last
        tap_key("c")
        assert pet.anim.last == before
        lock_signal(False)
        assert not xs.labels
        assert xs.set_labels(True)
        tap_key("Left")
        assert pet.anim.frame(time.monotonic()).caption == "←"
        pump(550)
        assert not pet.anim.frame(time.monotonic()).caption
        from unittest.mock import patch

        with patch.object(xs.connection, "keycode_to_keysym", side_effect=ValueError("unavailable")):
            tap_key("b")
        f = pet.anim.frame(time.monotonic())
        assert f.act == "type" and not f.caption and xs.active and not xs.labels
        pump(220)
        xtest.fake_input(feeder, X.MotionNotify, x=88, y=88)
        feeder.sync()
        pump()
        assert pet.anim.action == "mouse"
        xtest.fake_input(feeder, X.ButtonPress, 1)
        xtest.fake_input(feeder, X.ButtonRelease, 1)
        feeder.sync()
        pump()
        assert pet.anim.frame(time.monotonic()).click > 0
        pet.hide()
        assert not xs.active and not xs.labels and xs.connection is None
        before = pet.anim.last
        tap_key("a")
        assert pet.anim.last == before
        pet.show()
        pump()
        assert xs.active and not xs.labels
        pet.toggle_sync()
        assert not xs.active and not xs.labels
        pet.toggle_sync()
        assert xs.active and not xs.labels
        pet.close()
        assert xs.connection is None and xs.notifier is None and not xs.active
        feeder.close()
        panel.close()
        print(
            "X11 private simulation: non-activation, keyboard, pointer, lock, privacy and release passed."
        )


run()

"""Visible-only activity sources. No event log, rolling text buffer or network client."""

import os
import sys

from PySide6.QtGui import QGuiApplication


def session_type(platform=None, plugin=None, environ=None):
    platform = sys.platform if platform is None else platform
    environ = os.environ if environ is None else environ
    plugin = QGuiApplication.platformName() if plugin is None else plugin
    if plugin in {"offscreen", "minimal"}:
        return "preview"
    if platform == "darwin":
        return "mac"
    if platform == "win32":
        return "windows"
    if platform.startswith("linux"):
        # XWayland has only partial visibility. Never claim it is a native X session.
        if (
            plugin.startswith("wayland")
            or environ.get("XDG_SESSION_TYPE", "").lower() == "wayland"
            or environ.get("WAYLAND_DISPLAY")
        ):
            return "wayland"
        if plugin == "xcb" and environ.get("DISPLAY"):
            return "x11"
    return "local"


class Source:
    reason = "仅组件内互动"
    active = False
    labels = False
    needs_permission = False
    can_request = False

    def __init__(self, window):
        self.window = window

    def start(self):
        pass

    def set_labels(self, enabled):
        self.labels = bool(enabled and self.active)
        if not self.labels:
            self.window.anim.clear_caption()
        return self.labels

    def sample(self, now):
        pass

    def stop(self):
        self.active = False
        self.set_labels(False)

    def request(self):
        pass

    def protect(self):
        self.set_labels(False)
        self.window.update()


def create_source(window, kind):
    try:
        if kind == "mac":
            from .mac import MacSource

            return MacSource(window)
        if kind == "windows":
            from .windows import WindowsSource

            return WindowsSource(window)
        if kind == "x11":
            from .x11 import XSource

            return XSource(window)
    except (ImportError, OSError, AttributeError):
        pass
    source = Source(window)
    if kind == "wayland":
        source.reason = "Wayland · 仅组件内互动"
    return source


# Show one physical key name, never translated input, composed text, or clipboard contents.
def key_name(key):
    if not key:
        return "•"
    return SPECIAL.get(key, key.upper() if key.isascii() and len(key) == 1 and key.isalnum() else "•")


SPECIAL = {
    "space": "Space",
    "Tab": "Tab",
    "Return": "Enter",
    "KP_Enter": "Enter",
    "Escape": "Esc",
    "BackSpace": "⌫",
    "Delete": "Del",
    "Up": "↑",
    "Down": "↓",
    "Left": "←",
    "Right": "→",
    "Home": "Home",
    "End": "End",
    "Prior": "PgUp",
    "Next": "PgDn",
    "minus": "-",
    "equal": "=",
    "bracketleft": "[",
    "bracketright": "]",
    "semicolon": ";",
    "apostrophe": "'",
    "comma": ",",
    "period": ".",
    "slash": "/",
    "backslash": chr(92),
    "grave": chr(96),
    "Shift_L": "Shift",
    "Shift_R": "Shift",
    "Control_L": "Ctrl",
    "Control_R": "Ctrl",
    "Alt_L": "Alt",
    "Alt_R": "Alt",
    "Super_L": "Super",
    "Super_R": "Super",
    **{f"F{i}": f"F{i}" for i in range(1, 25)},
}

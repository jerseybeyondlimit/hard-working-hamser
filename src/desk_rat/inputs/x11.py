"""XInput2 events for a native X11 session, with no grabs and no privileged devices."""

import struct

from PySide6.QtCore import QObject, QSocketNotifier, Slot
from PySide6.QtDBus import QDBusConnection
from Xlib import XK, display
from Xlib.ext import xinput

from . import SPECIAL, Source, key_name

NAMED_SYMBOLS = {symbol: name for name in SPECIAL if (symbol := XK.string_to_keysym(name))}


def symbol_label(symbol):
    return key_name(NAMED_SYMBOLS.get(symbol) or XK.keysym_to_string(symbol))


class ScreenWatcher(QObject):
    def __init__(self, source):
        super().__init__(source.window)
        self.source = source
        bus = QDBusConnection.sessionBus()
        self.available = False
        for iface in ("org.freedesktop.ScreenSaver", "org.gnome.ScreenSaver", "org.cinnamon.ScreenSaver"):
            self.available |= bus.connect("", "", iface, "ActiveChanged", self, "1changed(bool)")
        self.available |= QDBusConnection.systemBus().connect(
            "org.freedesktop.login1", "", "org.freedesktop.login1.Session", "Lock", self, "1lock()"
        )
        QDBusConnection.systemBus().connect(
            "org.freedesktop.login1", "", "org.freedesktop.login1.Session", "Unlock", self, "1unlock()"
        )

    @Slot(bool)
    def changed(self, locked):
        self.source.locked = locked
        if locked:
            self.source.protect()

    @Slot()
    def lock(self):
        self.changed(True)

    @Slot()
    def unlock(self):
        self.changed(False)


class XSource(Source):
    reason = "当前 X11 环境未提供键鼠联动"

    def __init__(self, window):
        super().__init__(window)
        self.connection = self.notifier = None
        self.locked = False
        self.watcher = ScreenWatcher(self)

    def start(self):
        if self.active:
            return
        try:
            self.connection = display.Display()
            info = self.connection.query_extension("XInputExtension")
            if not info or not info.present:
                self.stop()
                return
            self.opcode = info.major_opcode
            self.connection.xinput_query_version()
            self.connection.screen().root.xinput_select_events(
                [(xinput.AllMasterDevices, xinput.RawKeyPressMask | xinput.RawButtonPressMask)]
            )
            self.connection.sync()
            self.notifier = QSocketNotifier(
                self.connection.fileno(), QSocketNotifier.Type.Read, self.window
            )
            self.notifier.activated.connect(self.drain)
            self.active = True
        except Exception:
            self.stop()

    def set_labels(self, enabled):
        return super().set_labels(enabled and not self.locked and self.watcher.available)

    def drain(self, *args):
        if not self.active:
            return
        try:
            while self.connection.pending_events():
                event = self.connection.next_event()
                if self.locked or getattr(event, "extension", None) != self.opcode:
                    continue
                if event.evtype == xinput.RawButtonPress:
                    self.window.pointer(0, clicked=True)
                elif event.evtype == xinput.RawKeyPress:
                    label = ""
                    if self.labels:
                        # For XI_RawEvent, detail follows deviceid (2) and time (4).
                        try:
                            code = struct.unpack_from("=I", event.data, 6)[0]
                            label = symbol_label(self.connection.keycode_to_keysym(code, 0))
                        except (LookupError, TypeError, ValueError, struct.error, AttributeError):
                            self.protect()
                            self.window.notify("键名不可用，已恢复装饰特效。")
                    self.window.tap(label)
        except Exception:
            self.stop()

    def stop(self):
        super().stop()
        if self.notifier is not None:
            self.notifier.setEnabled(False)
            self.notifier.deleteLater()
            self.notifier = None
        if self.connection is not None:
            try:
                self.connection.close()
            except OSError:
                pass
            self.connection = None

"""Read-only Windows desktop feedback. Only the visible widget owns a registration."""

import ctypes as C
from ctypes import wintypes as W

from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication

from . import Source, key_name

u32 = C.WinDLL("user32", use_last_error=True)
wts = C.WinDLL("wtsapi32", use_last_error=True)
INPUT = 0x00FF
SESSION = 0x02B1
LOCK, UNLOCK = 7, 8
SINK, REMOVE = 0x00000100, 0x00000001
READ = 0x10000003


class Device(C.Structure):
    _fields_ = [("page", W.USHORT), ("usage", W.USHORT), ("flags", W.DWORD), ("target", W.HWND)]


class Header(C.Structure):
    _fields_ = [("kind", W.DWORD), ("length", W.DWORD), ("device", W.HANDLE), ("param", W.WPARAM)]


class Keyboard(C.Structure):
    _fields_ = [
        ("make", W.USHORT),
        ("flags", W.USHORT),
        ("reserved", W.USHORT),
        ("vkey", W.USHORT),
        ("message", W.UINT),
        ("extra", W.DWORD),
    ]


class Mouse(C.Structure):
    _fields_ = [
        ("flags", W.USHORT),
        ("padding", W.USHORT),
        ("buttons", W.USHORT),
        ("data", W.USHORT),
        ("raw", W.ULONG),
        ("x", W.LONG),
        ("y", W.LONG),
        ("extra", W.ULONG),
    ]


class Body(C.Union):
    _fields_ = [("keyboard", Keyboard), ("mouse", Mouse)]


class Raw(C.Structure):
    _fields_ = [("header", Header), ("body", Body)]


u32.RegisterRawInputDevices.argtypes = [C.POINTER(Device), W.UINT, W.UINT]
u32.RegisterRawInputDevices.restype = W.BOOL
u32.GetRawInputData.argtypes = [W.HANDLE, W.UINT, W.LPVOID, C.POINTER(W.UINT), W.UINT]
u32.GetRawInputData.restype = W.UINT
wts.WTSRegisterSessionNotification.argtypes = [W.HWND, W.DWORD]
wts.WTSUnRegisterSessionNotification.argtypes = [W.HWND]


def _name(code):
    if 48 <= code <= 57 or 65 <= code <= 90:
        return chr(code)
    if 112 <= code <= 135:
        return f"F{code - 111}"
    return key_name(
        {
            8: "BackSpace",
            9: "Tab",
            13: "Return",
            16: "Shift_L",
            17: "Control_L",
            18: "Alt_L",
            27: "Escape",
            32: "space",
            33: "Prior",
            34: "Next",
            35: "End",
            36: "Home",
            37: "Left",
            38: "Up",
            39: "Right",
            40: "Down",
            46: "Delete",
            186: "semicolon",
            187: "equal",
            188: "comma",
            189: "minus",
            190: "period",
            191: "slash",
            192: "grave",
            219: "bracketleft",
            220: "backslash",
            221: "bracketright",
            222: "apostrophe",
        }.get(code)
    )


class DesktopMessages(QAbstractNativeEventFilter):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner

    def nativeEventFilter(self, kind, pointer):
        owner = self.owner
        # Shiboken may supply a valid address with size 0. Testing the object as
        # a boolean would discard those events before they reach GetRawInputData.
        if (
            not owner.active
            or pointer is None
            or int(pointer) == 0
            or bytes(kind) not in (b"windows_generic_MSG", b"windows_dispatcher_MSG")
        ):
            return False
        msg = W.MSG.from_address(int(pointer))
        if msg.hWnd != owner.hwnd:
            return False
        if msg.message == SESSION:
            if msg.wParam == LOCK:
                owner.locked = True
                owner.protect()
            elif msg.wParam == UNLOCK:
                owner.locked = False
        elif msg.message == INPUT and not owner.locked:
            data = Raw()
            length = W.UINT(C.sizeof(data))
            result = u32.GetRawInputData(msg.lParam, READ, C.byref(data), C.byref(length), C.sizeof(Header))
            # The keyboard structure can be shorter than the mouse-sized union.
            # The return value is bytes copied. The capacity need not change.
            if not C.sizeof(Header) <= result <= C.sizeof(Raw):
                return False
            if data.header.kind == 1 and result >= Raw.body.offset + C.sizeof(Keyboard):
                if not data.body.keyboard.flags & 1:
                    label = ""
                    if owner.labels:
                        try:
                            label = _name(data.body.keyboard.vkey)
                        except (LookupError, TypeError, ValueError):
                            owner.protect()
                            owner.window.notify("键名不可用，已恢复装饰特效。")
                    owner.window.tap(label)
            elif data.header.kind == 0 and result >= Raw.body.offset + C.sizeof(Mouse):
                if data.body.mouse.buttons & 0x0155:
                    owner.window.pointer(0, clicked=True)
        # Do not intercept, synthesize or suppress input for other applications.
        return False


class WindowsSource(Source):
    def __init__(self, window):
        super().__init__(window)
        self.filter = DesktopMessages(self)
        self.locked = False
        self.registered = False
        self.hwnd = None

    @staticmethod
    def _register(hwnd):
        flags = SINK if hwnd else REMOVE
        devices = (Device * 2)(Device(1, 6, flags, hwnd), Device(1, 2, flags, hwnd))
        return bool(u32.RegisterRawInputDevices(devices, 2, C.sizeof(Device)))

    def start(self):
        if self.active:
            return
        self.hwnd = int(self.window.winId())
        if self._register(self.hwnd):
            self.registered = bool(wts.WTSRegisterSessionNotification(self.hwnd, 0))
            QCoreApplication.instance().installNativeEventFilter(self.filter)
            self.active = True

    def set_labels(self, enabled):
        return super().set_labels(enabled and self.registered and not self.locked)

    def stop(self):
        if self.active:
            QCoreApplication.instance().removeNativeEventFilter(self.filter)
            self._register(None)
            if self.registered:
                wts.WTSUnRegisterSessionNotification(self.hwnd)
        super().stop()
        self.locked = self.registered = False

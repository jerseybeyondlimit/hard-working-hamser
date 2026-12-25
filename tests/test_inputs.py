import ctypes
import ctypes.wintypes as w
import importlib
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from desk_rat.core import Animator
from desk_rat.inputs import Source, create_source, key_name, session_type


@pytest.mark.parametrize(
    ("os", "qt_backend", "env", "expected"),
    [
        ("darwin", "cocoa", {}, "mac"),
        ("win32", "windows", {}, "windows"),
        ("linux", "xcb", {"DISPLAY": ":27"}, "x11"),
        ("linux", "xcb", {"DISPLAY": ":27", "WAYLAND_DISPLAY": "wayland-0"}, "wayland"),
        ("linux", "xcb", {"DISPLAY": ":27", "XDG_SESSION_TYPE": "wayland"}, "wayland"),
        ("linux", "wayland-egl", {}, "wayland"),
        ("linux", "offscreen", {"DISPLAY": ":9"}, "preview"),
        ("linux", "xcb", {}, "local"),
    ],
)
def test_platform_detection(os, qt_backend, env, expected):
    assert session_type(os, qt_backend, env) == expected


def test_wayland_is_local_and_never_opens_xwayland():
    source = create_source(Mock(), "wayland")
    assert type(source) is Source and "Wayland" in source.reason
    source.start()
    assert not source.active and not source.set_labels(True)


def test_label_allowlist_only_permits_individual_physical_names():
    for name in (None, "", "user@example.com", "你好", "🔐", "abc", "F32", "\n"):
        assert key_name(name) == "•"
    for name, label in [("a", "A"), ("space", "Space"), ("Left", "←"), ("F8", "F8"), ("Return", "Enter")]:
        assert key_name(name) == label


def fake_window():
    animator = Animator("mouse", 0)
    return SimpleNamespace(
        anim=animator,
        tap=lambda label="": animator.tap(1, label),
        isVisible=lambda: True,
        update=Mock(),
        pointer=Mock(),
        winId=lambda: 548,
    )


@pytest.fixture
def apple(monkeypatch):
    if sys.platform != "darwin":
        pytest.skip("requires native macOS bridge")
    from desk_rat.inputs import mac

    # Retain *only* the constants from the actual bridge. Never register an
    # observer on the test machine. All event sources supply synthetic values.
    center = Mock()
    cg, cf = Mock(), Mock()
    for constant in (
        "kCGEventKeyDown",
        "kCGEventTapDisabledByTimeout",
        "kCGEventTapDisabledByUserInput",
        "kCGSessionEventTap",
        "kCGTailAppendEventTap",
        "kCGEventTapOptionListenOnly",
        "kCGKeyboardEventKeycode",
    ):
        setattr(cg, constant, getattr(mac.CG, constant))
    monkeypatch.setattr(
        mac, "NSDistributedNotificationCenter", SimpleNamespace(defaultCenter=lambda: center)
    )
    monkeypatch.setattr(mac, "CG", cg)
    monkeypatch.setattr(mac, "CF", cf)
    monkeypatch.setattr(mac, "AppKit", Mock())
    monkeypatch.setattr(mac, "_listen_check", lambda: Mock(return_value=2))
    clock = SimpleNamespace(now=1.0, count=0)
    monkeypatch.setattr(mac, "time", SimpleNamespace(monotonic=lambda: clock.now))
    window = fake_window()
    window.tap = Mock(side_effect=lambda label="": window.anim.tap(clock.now, label))
    window.notify = Mock()
    source = mac.MacSource(window)
    source.secure = Mock(return_value=False)
    source._counts = Mock(return_value=(0, 0, 0))
    cg.CGPreflightListenEventAccess.return_value = False
    source.start()
    assert not source.active and source.needs_permission
    cg.CGRequestListenEventAccess.assert_not_called()
    source.request()
    cg.CGRequestListenEventAccess.assert_called_once()
    cg.CGPreflightListenEventAccess.return_value = True
    source.start()
    assert source.active and not source.labels and not source.needs_permission
    cg.CGEventTapCreate.assert_not_called()

    def sample(at, count, clicks=0):
        clock.now = at
        clock.count = count
        source._counts.return_value = (count, clicks, 0)
        source.sample(at)

    def send(at, key=0, stamp=None, kind=None):
        clock.now = at
        cg.CGEventGetIntegerValueField.return_value = key
        cg.CGEventGetTimestamp.return_value = int((at if stamp is None else stamp) * 1e9)
        callback = cg.CGEventTapCreate.call_args.args[4]
        ev = object()
        assert callback(None, kind or cg.kCGEventKeyDown, ev, None) is ev

    yield SimpleNamespace(src=source, cg=cg, cf=cf, window=window, center=center, sample=sample, send=send)
    source.stop()


def test_mac_mock_permission_lock_secure_input_and_unregister(apple):
    a = apple
    src, w = a.src, a.window
    a.sample(0.95, 0, 1)
    a.sample(1, 1, 1)
    assert w.anim.action == "type" and not w.anim._caption
    w.pointer.assert_called_once_with(0, clicked=True)
    assert src.set_labels(True)
    args = a.cg.CGEventTapCreate.call_args.args
    assert args[2] == a.cg.kCGEventTapOptionListenOnly and args[3] == 1 << a.cg.kCGEventKeyDown
    a.send(1.23)
    assert w.anim._caption == "A"
    src.secure.return_value = True
    a.sample(1.5, 2, 1)
    assert not src.labels and not w.anim._caption and not src.set_labels(True)
    src.secure.return_value = False
    assert src.set_labels(True)
    src._lock(None)
    assert src.locked and not src.labels and not src.set_labels(True)
    src._unlock(None)
    assert src.set_labels(True)
    a.send(2, 13)
    a.cg.CGPreflightListenEventAccess.return_value = False
    a.sample(4, 3)
    assert not src.active and not src.labels and not w.anim._caption and src.needs_permission
    assert a.center.removeObserver_.call_count == 2
    assert a.cf.CFMachPortInvalidate.call_count == 3
    assert a.cf.CFRunLoopRemoveSource.call_count == 3
    src.stop()
    assert a.center.removeObserver_.call_count == 2


def test_labels_silent_callback_never_blocks_animation(apple):
    a = apple
    assert a.src.set_labels(True)
    for count in range(1, 4):
        a.sample(count, count)
        assert a.window.anim.action == "type" and not a.window.anim._caption
        assert a.window.tap.call_count == count
    a.sample(3.2, 3)
    assert not a.src.labels and a.src.active and a.src.monitor is None
    a.window.notify.assert_called_once()
    a.sample(3.4, 4)
    assert a.window.tap.call_count == 4


def test_label_before_and_after_count_is_one_stroke(apple):
    a = apple
    assert a.src.set_labels(True)
    a.send(1, 0)
    a.sample(1.01, 1)
    first = a.window.anim.frame(1.04)
    assert first.caption == "A" and first.left > 0 and a.window.tap.call_count == 1
    a.sample(1.32, 2)
    second = a.window.anim.frame(1.33)
    assert second.right > 0 and not second.caption
    a.send(1.35, 11, stamp=1.31)
    assert a.window.anim.frame(1.36).caption == "B" and a.window.tap.call_count == 2
    a.sample(1.37, 2)
    a.send(1.39, 16)
    a.send(1.41, 17)
    a.sample(1.42, 4)
    assert a.window.anim.frame(1.43).caption == "T" and a.window.tap.call_count == 4
    assert not a.window.anim.frame(1.93).caption


def test_macos_late_events_cannot_contaminate_next_key(apple):
    a = apple
    assert a.src.set_labels(True)
    a.sample(1.05, 1)
    a.sample(1.1, 2)
    a.send(1.11, 0, stamp=1.03)
    assert not a.window.anim._caption
    a.send(1.13, 11, stamp=1.08)
    assert a.window.anim._caption == "B" and a.window.tap.call_count == 2
    a.send(1.9, 0, stamp=1.08)
    assert a.window.tap.call_count == 2
    a.src.stop()
    a.send(2)
    assert not a.window.anim._caption


def test_macos_disabled_tap_preserves_decorations(apple):
    a = apple
    assert a.src.set_labels(True)
    a.send(1, kind=a.cg.kCGEventTapDisabledByTimeout)
    a.sample(1.01, 1)
    assert a.src.active and not a.src.labels and a.window.tap.call_count == 1
    a.window.notify.assert_called_once()
    assert a.cf.CFMachPortInvalidate.call_count == 1


def test_macos_failed_or_partially_created_source_is_released(apple):
    a = apple
    a.cg.CGEventTapCreate.return_value = None
    assert not a.src.set_labels(True)
    a.cg.CGEventTapCreate.return_value = object()
    a.cf.CFMachPortCreateRunLoopSource.return_value = None
    assert not a.src.set_labels(True)
    a.cf.CFMachPortInvalidate.assert_called_once()
    assert a.src.active and not a.src.labels
    a.sample(1.05, 1)
    assert a.window.anim.action == "type"


def test_secure_input_immediately_suppresses_key_names(apple):
    a = apple
    assert a.src.set_labels(True)
    a.src.secure.return_value = True
    a.send(1)
    a.sample(1.1, 1)
    a.cg.CGEventGetIntegerValueField.assert_not_called()
    assert not a.src.labels and not a.window.anim._caption and not a.window.tap.called


def test_windows_messages_are_observed_without_consuming_them(monkeypatch, qt):
    # Mock DLL boundaries. Pass synthetic in-process messages directly to our Qt filter.
    libraries = {name: Mock() for name in ("user32", "wtsapi32")}
    monkeypatch.setattr(ctypes, "WinDLL", lambda name, **kw: libraries[name], raising=False)
    monkeypatch.delitem(sys.modules, "desk_rat.inputs.windows", raising=False)
    mod = importlib.import_module("desk_rat.inputs.windows")
    window = fake_window()
    src = mod.WindowsSource(window)
    u32 = libraries["user32"]
    u32.RegisterRawInputDevices.return_value = True
    keyboard = mod.Raw()
    keyboard.header.kind = 1
    keyboard.body.keyboard.vkey = 65

    def fill(_, __, target, size, header_size):
        ctypes.memmove(target, ctypes.byref(keyboard), ctypes.sizeof(keyboard))
        if keyboard.header.kind == 1:
            return mod.Raw.body.offset + ctypes.sizeof(mod.Keyboard)
        return ctypes.sizeof(keyboard)

    u32.GetRawInputData.side_effect = fill
    src.start()
    try:
        assert src.active and not src.labels
        msg = w.MSG()
        msg.hWnd, msg.message = window.winId(), mod.INPUT

        from shiboken6 import VoidPtr

        def send():
            pointer = VoidPtr(ctypes.addressof(msg), 0)
            handled = src.filter.nativeEventFilter(b"windows_generic_MSG", pointer)
            assert not (handled[0] if isinstance(handled, tuple) else handled)

        send()
        assert window.anim.action == "type" and not window.anim._caption
        assert src.set_labels(True)
        send()
        assert window.anim._caption == "A"
        window.notify = Mock()
        previous = window.anim.side
        with monkeypatch.context() as patch:
            patch.setattr(mod, "_name", Mock(side_effect=ValueError("no key name")))
            send()
        assert window.anim.action == "type" and window.anim.side != previous
        assert not window.anim._caption and src.active and not src.labels
        window.notify.assert_called_once()
        assert src.set_labels(True)
        send()
        msg.message, msg.wParam = mod.SESSION, mod.LOCK
        send()
        assert src.locked and not src.labels and not window.anim._caption
        msg.wParam = mod.UNLOCK
        send()
        assert not src.locked and not src.labels
        msg.message = mod.INPUT
        keyboard.header.kind = 0
        keyboard.body.mouse.buttons = 1
        send()
        window.pointer.assert_called_once_with(0, clicked=True)
        msg.hWnd = 783
        send()
        assert window.pointer.call_count == 1
    finally:
        src.stop()
        sys.modules.pop("desk_rat.inputs.windows", None)
    assert not src.active and not src.registered
    assert u32.RegisterRawInputDevices.call_count == 2
    libraries["wtsapi32"].WTSUnRegisterSessionNotification.assert_called_once()


def test_macos_duplicate_event_and_opt_in_click_do_not_replay_or_erase_stroke(apple):
    a = apple
    assert a.src.set_labels(True)
    a.send(1, stamp=0.998)
    a.send(1.003, stamp=0.998)
    a.sample(1.01, 1, 1)
    assert a.window.tap.call_count == 1
    frame = a.window.anim.frame(1.045)
    assert frame.left > 0 and frame.caption == "A"
    a.send(1.08, kind=a.cg.kCGEventTapDisabledByUserInput)
    a.send(1.09, 11)
    assert not a.window.anim._caption and a.window.tap.call_count == 1
    a.sample(1.1, 2, 1)
    assert a.window.tap.call_count == 2 and not a.src.labels
    assert a.window.anim.frame(1.14).right > 0

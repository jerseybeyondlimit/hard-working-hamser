"""macOS uses activity counts in normal mode. Key names require a separate opt-in."""

import ctypes
import time
from functools import lru_cache

import AppKit
import CoreFoundation as CF
import objc
import Quartz as CG
from Foundation import NSDistributedNotificationCenter

from . import Source, key_name

# Physical ANSI positions. Never query the application's text or the current input method.
KEYS = dict(enumerate("ASDFHGZXCV•BQWERYT123465=97-80]OU[IP•LJ'K;•,/NM."))
KEYS.update(
    {
        36: "Return",
        48: "Tab",
        49: "space",
        50: "grave",
        51: "BackSpace",
        53: "Escape",
        76: "KP_Enter",
        65: "period",
        75: "slash",
        78: "minus",
        81: "equal",
        **dict(zip((82, 83, 84, 85, 86, 87, 88, 89, 91, 92), "0123456789", strict=True)),
        115: "Home",
        116: "Prior",
        117: "Delete",
        119: "End",
        121: "Next",
        123: "Left",
        124: "Right",
        125: "Down",
        126: "Up",
        24: "equal",
        27: "minus",
        30: "bracketright",
        33: "bracketleft",
        39: "apostrophe",
        41: "semicolon",
        42: "backslash",
        43: "comma",
        44: "slash",
        47: "period",
    }
)
KEYS.update(
    {
        code: f"F{index}"
        for index, code in enumerate([122, 120, 99, 118, 96, 97, 98, 100, 101, 109, 103, 111], 1)
    }
)


def set_mac_panel(widget, pinned):
    view = objc.objc_object(c_void_p=int(widget.winId()))
    panel = view.window()
    if panel is None:
        return
    panel.setHidesOnDeactivate_(False)
    panel.setHasShadow_(False)
    if panel.isKindOfClass_(AppKit.NSPanel):
        panel.setBecomesKeyOnlyIfNeeded_(True)
        panel.setStyleMask_(panel.styleMask() | AppKit.NSWindowStyleMaskNonactivatingPanel)
    level = (
        CG.CGWindowLevelForKey(CG.kCGFloatingWindowLevelKey)
        if pinned
        else CG.CGWindowLevelForKey(CG.kCGDesktopIconWindowLevelKey) + 1
    )
    panel.setLevel_(level)
    behavior = (
        AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces | AppKit.NSWindowCollectionBehaviorIgnoresCycle
    )
    if pinned:
        behavior |= AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary
    panel.setCollectionBehavior_(behavior)


class StrokeFeedback:
    """Pair two observations of a stroke using only counts and monotonic time.

    The keyboard counter is always active. A passive tap can arrive before or
    after the next sample. Neither path waits for the other in order to animate.
    No key data is buffered here, even if the tap stalls.
    """

    GRACE = 0.135

    def __init__(self, window):
        self.window = window
        self.reset()

    def reset(self):
        self.ahead = self.waiting = self.misses = 0
        self.named_at = self.counted_at = self.previous_at = self.last_event = -1.0

    def named(self, now, occurred, name):
        if occurred:
            if now - occurred > self.GRACE or occurred <= max(self.previous_at, self.last_event):
                return
            self.last_event = occurred
        # A key pressed after this sample belongs to the next pulse, even when
        # the previous stroke never received a label.
        if (
            self.waiting
            and now - self.counted_at <= self.GRACE
            and (not occurred or occurred <= self.counted_at)
        ):
            self.waiting -= 1
            if not self.waiting:
                self.window.anim.add_caption(now, name)
                self.window.update()
        else:
            self.waiting = 0
            if now - self.named_at > self.GRACE:
                self.ahead = 0
            self.window.tap(name)
            self.ahead += 1
            self.named_at = now
        self.misses = 0

    def sample(self, now, count, expect_labels):
        if now - self.named_at > self.GRACE:
            self.ahead = 0
        consumed = min(count, self.ahead)
        self.ahead -= consumed
        count -= consumed
        if count:
            # Each hand can show one downstroke at a time. Bound work when the
            # event loop resumes after a long pause, preserving alternate hands.
            for _ in range(count if count <= 2 else 2 + count % 2):
                self.window.tap()
            if expect_labels:
                self.waiting = count
                self.previous_at, self.counted_at = self.counted_at, now
                self.misses += 1
        return expect_labels and self.misses >= 3 and now - self.counted_at > self.GRACE


@lru_cache(maxsize=1)
def _listen_check():
    # IOHIDLib.h defines kIOHIDRequestTypeListenEvent as 1. This is a
    # preflight only. Do not open an HID device or register an event tap.
    check = ctypes.CDLL("/System/Library/Frameworks/IOKit.framework/IOKit").IOHIDCheckAccess
    check.argtypes = [ctypes.c_int]
    check.restype = ctypes.c_int
    return check


def _missing_access():
    """Distinguish an unanswered prompt, a denial and an out-of-date running process."""
    try:
        status = _listen_check()(1)
    except (OSError, AttributeError):
        return "undecided"
    # IOHIDAccessType: granted, denied, unknown. A positive HID result alone
    # must never override Core Graphics' refusal to listen in this process.
    return {0: "reopen", 1: "denied"}.get(status, "undecided")


class MacSource(Source):
    reason = "需要输入监视权限"
    needs_permission = True

    def __init__(self, window):
        super().__init__(window)
        self.monitor = self.runloop_source = self.lock_token = self.unlock_token = None
        self._feedback = StrokeFeedback(window)
        self._monitor_fault = False
        self.label_reason = ""
        self.access = "unchecked"
        self.requested = False
        self.counters = (0, 0, 0)
        self.locked = False
        self.check_at = 0.0
        try:
            tool = ctypes.CDLL(
                "/System/Library/Frameworks/Carbon.framework/Frameworks/HIToolbox.framework/HIToolbox"
            )
            self.secure = tool.IsSecureEventInputEnabled
            self.secure.restype = ctypes.c_bool
            self.secure.argtypes = []
        except (OSError, AttributeError):
            self.secure = None

    @property
    def can_request(self):
        return self.access in ("unchecked", "undecided") and not self.requested

    def _check_access(self):
        # 'active' describes the animation source, not the system permission.
        # Set the latter *before* setting up observers, which can fail separately.
        self.needs_permission = False
        self.access = "error"
        self.reason = "暂时无法检查输入监控，请重试或重新打开小鼠。"
        try:
            allowed = CG.CGPreflightListenEventAccess()
        except (AttributeError, OSError, RuntimeError, objc.error):
            return False
        if not allowed:
            self.needs_permission = True
            self.access = _missing_access()
            self.reason = "当前运行的版本尚未获得输入监控权限。"
            return False
        self.access = "granted"
        self.requested = False
        self.reason = "输入监控已获准，但键鼠联动启动失败。请重试或重新打开小鼠。"
        return True

    def request(self):
        """Only a user action can request access, at most once while pending."""
        if self.active or self.requested:
            return False
        if self._check_access() or not self.can_request:
            return False
        self.requested = True
        try:
            CG.CGRequestListenEventAccess()
        except (AttributeError, OSError, RuntimeError, objc.error):
            # The settings link remains available even if no prompt was possible.
            return False
        return True

    @staticmethod
    def _counts():
        state = CG.kCGEventSourceStateCombinedSessionState
        return tuple(
            CG.CGEventSourceCounterForEventType(state, kind)
            for kind in (CG.kCGEventKeyDown, CG.kCGEventLeftMouseDown, CG.kCGEventRightMouseDown)
        )

    def start(self):
        if self.active or not self._check_access():
            return
        try:
            self._activate()
        except (AttributeError, OSError, RuntimeError, TypeError, ValueError, objc.error):
            self.stop()

    def _activate(self):
        center = NSDistributedNotificationCenter.defaultCenter()
        self.lock_token = center.addObserverForName_object_queue_usingBlock_(
            "com.apple.screenIsLocked", None, AppKit.NSOperationQueue.mainQueue(), self._lock
        )
        self.unlock_token = center.addObserverForName_object_queue_usingBlock_(
            "com.apple.screenIsUnlocked", None, AppKit.NSOperationQueue.mainQueue(), self._unlock
        )
        self.counters = self._counts()
        self.active = True
        self.check_at = 0.0

    def _lock(self, note):
        self.locked = True
        self.protect()

    def _unlock(self, note):
        self.counters = self._counts()
        self.locked = False

    def _on_event(self, proxy, kind, event, info):
        """Listen-only Quartz callback. Never suppress or modify an event."""
        if not self.labels or not self.active or self._monitor_fault:
            return event
        if kind in (CG.kCGEventTapDisabledByTimeout, CG.kCGEventTapDisabledByUserInput):
            self._monitor_fault = True
            self.window.anim.clear_caption()
            self.window.update()
            return event
        if kind != CG.kCGEventKeyDown or self.locked or not self.window.isVisible():
            return event
        try:
            if not self.secure or self.secure() or not CG.CGPreflightListenEventAccess():
                self._monitor_fault = True
                self.window.anim.clear_caption()
                self.window.update()
                return event
            # Read only the physical key position. Do not request the Unicode text.
            code = CG.CGEventGetIntegerValueField(event, CG.kCGKeyboardEventKeycode)
            stamp = CG.CGEventGetTimestamp(event) / 1_000_000_000
            self._feedback.named(time.monotonic(), stamp, key_name(KEYS.get(code)))
        except Exception:
            # Never unwind a Python exception through the native run loop.
            self._monitor_fault = True
        return event

    def _start_monitor(self):
        self.monitor = CG.CGEventTapCreate(
            CG.kCGSessionEventTap,
            CG.kCGTailAppendEventTap,
            CG.kCGEventTapOptionListenOnly,
            1 << CG.kCGEventKeyDown,
            self._on_event,
            None,
        )
        if self.monitor is None:
            return False
        self.runloop_source = CF.CFMachPortCreateRunLoopSource(None, self.monitor, 0)
        if self.runloop_source is None:
            return False
        CF.CFRunLoopAddSource(CF.CFRunLoopGetMain(), self.runloop_source, CF.kCFRunLoopCommonModes)
        CG.CGEventTapEnable(self.monitor, True)
        return bool(CG.CGEventTapIsEnabled(self.monitor))

    def _stop_monitor(self):
        if self.runloop_source is not None:
            CF.CFRunLoopRemoveSource(CF.CFRunLoopGetMain(), self.runloop_source, CF.kCFRunLoopCommonModes)
            self.runloop_source = None
        if self.monitor is not None:
            CF.CFMachPortInvalidate(self.monitor)
            self.monitor = None

    def set_labels(self, enabled):
        super().set_labels(False)
        self._stop_monitor()
        self._feedback.reset()
        self._monitor_fault = False
        if not enabled:
            return False
        self.label_reason = "当前无法安全显示键名，已保留装饰特效。"
        if not self.active or self.locked or not self.secure or self.secure():
            return False
        self.label_reason = "当前版本尚未获得输入监控权限。请从键鼠联动菜单重新检查。"
        if not self._check_access():
            self.stop()
            if not self.needs_permission:
                self.label_reason = self.reason
            return False
        self.label_reason = "输入监控已获准，但键名监听启动失败。已保留敲键动画和装饰特效。"
        try:
            if self._start_monitor():
                return super().set_labels(True)
        except (AttributeError, OSError, RuntimeError, TypeError, ValueError):
            pass
        self._stop_monitor()
        return False

    def sample(self, now):
        if not self.active or self.locked:
            return
        if now >= self.check_at:
            self.check_at = now + 1
            if not self._check_access():
                self.stop()
                return
        counts = self._counts()
        prev, self.counters = self.counters, counts
        if self.secure and self.secure():
            if self.labels:
                self.protect()
            return
        delta = (counts[0] - prev[0]) & 0xFFFFFFFF
        if delta > 64:
            delta = 1
        lost = self._feedback.sample(now, delta, self.labels)
        if self.labels and (lost or self._monitor_fault):
            self.protect()
            self.window.notify("没有收到可用的键名，已恢复装饰特效。可稍后重新开启真实键名。", 4200)
        # A click (e.g. accepting the opt-in) in the same poll interval must
        # not immediately clear the newly drawn caption and keystroke.
        if counts[1:] != prev[1:] and not delta:
            self.window.pointer(0, clicked=True)

    def stop(self):
        super().stop()
        for token in (self.lock_token, self.unlock_token):
            if token is not None:
                NSDistributedNotificationCenter.defaultCenter().removeObserver_(token)
        self.lock_token = self.unlock_token = None
        self.locked = False

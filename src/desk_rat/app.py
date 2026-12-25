"""Desktop entry point. The packaged application and source installs use the same main()."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QFileSystemWatcher, QLockFile, QStandardPaths, QTimer
from PySide6.QtWidgets import QApplication

from . import APP_NAME, __version__
from .settings import STYLES
from .window import PetWindow


def settings_path():
    # Keep the original preference folder and single-instance lock across the rename.
    root = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation))
    if root.name == APP_NAME:
        root = root.with_name("Desk Rat")
    return root / "preferences.json"


class SingleInstance:
    """One instance per user. Reopening creates an empty wake flag, never an IPC payload."""

    def __init__(self, directory):
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.lock = QLockFile(str(directory / "desk-rat.lock"))
        self.lock.setStaleLockTime(0)
        self.signal = directory / ".desk-rat-wake"
        self.watcher = QFileSystemWatcher()
        self.retry = QTimer()
        self.retry.setInterval(1200)

    def acquire(self):
        if self.lock.tryLock(100):
            return True
        if self.lock.error() != QLockFile.LockError.LockFailedError:
            raise RuntimeError(f"{APP_NAME} 无法取得应用锁，请检查用户配置目录的权限。")
        try:
            self.signal.open("xb").close()
        except FileExistsError:
            pass
        return False

    def connect(self, window):
        def wake(*args):
            if not self.signal.is_file():
                return
            try:
                self.signal.unlink()
            except OSError:
                return
            window.show()
            window.check_screens()
            if window.prefs.pinned:
                window.raise_()

        if self.watcher.addPath(str(self.signal.parent)):
            self.watcher.directoryChanged.connect(wake)
        else:
            self.retry.timeout.connect(wake)
            self.retry.start()
        wake()

    def release(self):
        self.retry.stop()
        if watched := self.watcher.directories():
            self.watcher.removePaths(watched)
        self.lock.unlock()


def check_backend():
    """Import native dependencies without registering any device or requesting access."""
    if sys.platform == "darwin":
        from .inputs.mac import MacSource

        return MacSource
    if sys.platform == "win32":
        from .inputs.windows import WindowsSource

        return WindowsSource
    if sys.platform.startswith("linux"):
        from .inputs.x11 import XSource

        return XSource
    raise RuntimeError("Unsupported desktop platform")


def main(argv=None):
    parser = argparse.ArgumentParser(prog="hard-working-hamster", description=f"{APP_NAME} · 小鼠上班")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--demo", action="store_true", help="循环播放示范，不监听输入或写入设置")
    parser.add_argument("--self-test", action="store_true", help="检查渲染与关闭，不监听输入或写入设置")
    parser.add_argument("--setup-input", action="store_true", help="打开 Mac 键鼠联动设置，授权由本人确认")
    args, _ = parser.parse_known_args(argv)
    if args.self_test:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        check_backend()
        if sys.platform == "darwin" and getattr(sys, "frozen", False):
            from .mac_access import running_bundle

            if running_bundle() is None:
                raise RuntimeError("无法定位当前 Mac 应用。")
    app = QApplication([sys.argv[0]])
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setApplicationVersion(__version__)
    app.setQuitOnLastWindowClosed(False)
    app.setDesktopFileName("io.deskrat.DeskRat")
    if sys.platform == "darwin" and app.platformName() == "cocoa":
        import AppKit

        AppKit.NSApp.setActivationPolicy_(AppKit.NSApplicationActivationPolicyAccessory)
    path = settings_path()
    single = None
    if not args.self_test and not args.demo:
        single = SingleInstance(path.parent)
        if not single.acquire():
            return 0
    try:
        pet = PetWindow(path, demo=args.demo, quiet=args.self_test)
        app.setWindowIcon(pet.windowIcon())
        if single:
            single.connect(pet)
        pet.show()
        if args.self_test:
            result = [1]

            def smoke():
                try:
                    for style in STYLES:
                        pet.set_art_style(style)
                        pet.tap()
                        pet.repaint()
                        snap = pet.grab().toImage()
                        if (
                            snap.isNull()
                            or not snap.pixelColor(snap.width() // 2, snap.height() // 2).alpha()
                        ):
                            return
                    result[0] = 0
                finally:
                    pet.close()

            QTimer.singleShot(90, smoke)
            app.exec()
            return 0 if result[0] == 0 and pet.quit_started and not pet.source.active else 1
        if args.setup_input and not args.demo and sys.platform == "darwin":
            QTimer.singleShot(300, pet.show_input_setup)
        result = app.exec()
    finally:
        if single:
            single.release()
    # Reopen the exact bundle only after releasing the lock. Opening by name
    # can switch back to a previous copy with another ad-hoc signature.
    if single and sys.platform == "darwin" and pet.reopen_bundle:
        subprocess.Popen(["/usr/bin/open", "-n", str(pet.reopen_bundle)])
    return result

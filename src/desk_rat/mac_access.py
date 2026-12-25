"""Non-blocking macOS Input Monitoring help. Only the user changes system settings."""

import sys
from pathlib import Path

from PySide6.QtCore import QProcess, Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from . import APP_NAME, __version__


def running_bundle():
    """Locate the current build, even when Launch Services knows several copies."""
    binary = Path(sys.executable).resolve()
    bundle = binary.parents[2] if len(binary.parents) > 2 else None
    if (
        getattr(sys, "frozen", False)
        and bundle is not None
        and bundle.suffix == ".app"
        and binary.parent == bundle / "Contents" / "MacOS"
        and binary.name == APP_NAME
    ):
        return bundle
    return None


def open_settings():
    # Best effort. The dialog also gives the manual route if a macOS release
    # changes its Settings URL or opens only the Privacy & Security overview.
    url = QUrl("x-apple.systempreferences:com.apple.preference.security?Privacy_ListenEvent")
    return QDesktopServices.openUrl(url)


def reveal(bundle):
    return QProcess.startDetached("/usr/bin/open", ["-R", str(bundle)])[0]


class InputGuide(QDialog):
    """Keep the event loop free to notice an approval while settings is open."""

    def __init__(self, pet):
        super().__init__(pet, Qt.WindowType.Dialog)
        self.pet = pet
        self.bundle = running_bundle()
        self.setWindowTitle(f"{APP_NAME} · 键鼠联动")
        self.setMinimumWidth(446)
        self.setMaximumWidth(510)
        content = QVBoxLayout(self)
        content.setContentsMargins(22, 20, 22, 18)
        content.setSpacing(12)
        header = QHBoxLayout()
        self.avatar = QLabel()
        header.addWidget(self.avatar)
        headings = QVBoxLayout()
        headings.setSpacing(3)
        self.title = QLabel()
        font = self.title.font()
        font.setBold(True)
        font.setPointSizeF(font.pointSizeF() + 2)
        self.title.setFont(font)
        headings.addWidget(self.title)
        headings.addWidget(QLabel(f"{APP_NAME}  {__version__}"))
        header.addLayout(headings, 1)
        content.addLayout(header)
        self.detail = QLabel()
        self.detail.setWordWrap(True)
        content.addWidget(self.detail)
        self.location = QLabel()
        self.location.setWordWrap(True)
        self.location.setTextFormat(Qt.TextFormat.PlainText)
        self.location.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.location.setText(
            str(self.bundle) if self.bundle else "源码运行时请核对启动它的终端或开发工具。"
        )
        content.addWidget(self.location)
        tools = QHBoxLayout()
        self.finder = QPushButton("在访达中显示此版本")
        self.finder.clicked.connect(self.show_file)
        tools.addWidget(self.finder)
        tools.addStretch()
        self.restart = QPushButton("重开此版本")
        self.restart.clicked.connect(self.reopen)
        tools.addWidget(self.restart)
        content.addLayout(tools)
        buttons = QHBoxLayout()
        close = QPushButton("关闭")
        close.clicked.connect(self.reject)
        buttons.addWidget(close)
        buttons.addStretch()
        self.retry = QPushButton("重新检查")
        self.retry.clicked.connect(self.recheck)
        buttons.addWidget(self.retry)
        self.primary = QPushButton()
        self.primary.setDefault(True)
        self.primary.clicked.connect(self.proceed)
        buttons.addWidget(self.primary)
        content.addLayout(buttons)
        self._state = None

    def display(self):
        self._state = None
        self.refresh()
        if not self.pet.source.active:
            if self.isVisible():
                return
            self.primary.setFocus()
            self.show()
            self.raise_()
            self.activateWindow()

    def refresh(self):
        source = self.pet.source
        if source.active:
            self.accept()
            return
        state = (source.access, source.requested, self.pet.prefs.sync)
        if self._state == state:
            return
        self._state = state
        self.avatar.setPixmap(self.pet.windowIcon().pixmap(54, 54))
        setup = source.can_request or not self.pet.prefs.sync
        failed = not source.needs_permission and not setup
        fix = not setup and not failed
        reopen = fix and source.access == "reopen" and bool(self.bundle)
        self.location.setVisible(fix)
        self.finder.setVisible(fix and bool(self.bundle))
        self.restart.setVisible(not setup and not reopen and bool(self.bundle))
        self.retry.setVisible(fix)
        if setup:
            self.title.setText("让小鼠跟着键盘和鼠标动起来")
            self.detail.setText(
                "请在 macOS 提示中允许「输入监控」。小鼠只在本机响应动作，不保存按键。"
                "显示真实键名需要另行确认。"
            )
            self.primary.setText("允许键鼠联动…")
        elif failed:
            self.title.setText("暂时无法启动键鼠联动")
            self.detail.setText(source.reason)
            self.primary.setText("重试")
        else:
            self.primary.setText("重开此版本" if reopen else "打开输入监控")
            if source.access == "reopen":
                self.title.setText("请重新打开当前版本")
                self.detail.setText("系统已允许输入监控，当前窗口还未生效。请退出并重新打开小鼠。")
            elif source.access == "undecided":
                self.title.setText("正在等待 macOS 确认")
                self.detail.setText(
                    "请在「系统设置 → 隐私与安全 → 输入监控」中允许小鼠。"
                    "应用会自动复查。如果系统提示退出并重新打开，请按提示操作。"
                )
            else:
                self.title.setText("当前版本尚未获得输入监控权限")
                self.detail.setText(
                    "请检查「系统设置 → 隐私与安全 → 输入监控」。"
                    "如果同名开关已经打开，请退出旧版，移除旧条目，再用 ＋ 添加下面这个应用。"
                    "小鼠会自动复查。"
                    if self.bundle
                    else "请在「系统设置 → 隐私与安全 → 输入监控」中检查启动程序的授权。"
                )
        self.adjustSize()

    def recheck(self):
        self.pet.start_source()

    def proceed(self):
        source = self.pet.source
        if source.active:
            self.accept()
        elif source.can_request or not source.needs_permission or not self.pet.prefs.sync:
            self.pet.toggle_sync(enable=True)
        elif source.access == "reopen" and self.bundle:
            self.reopen()
        else:
            self.recheck()
            if not source.active and source.needs_permission and not open_settings():
                self.detail.setText("请手动打开「系统设置 → 隐私与安全 → 输入监控」，然后核对当前应用。")

    def show_file(self):
        if self.bundle and not reveal(self.bundle):
            self.detail.setText("访达未能打开，请复制下方路径，在访达中按 ⇧⌘G 定位当前应用。")

    def reopen(self):
        if self.bundle and self.bundle == running_bundle():
            self.pet.reopen_bundle = self.bundle
            self.pet.close()

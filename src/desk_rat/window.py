"""Transparent, non-activating pet window and its local actions."""

import time
from math import sin

from PySide6.QtCore import QPoint, QRect, QRectF, Qt, QTimer
from PySide6.QtGui import QActionGroup, QCursor, QGuiApplication, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon, QToolTip, QWidget

from . import APP_NAME, art, geometry, inputs
from .core import CHARACTERS, NAMES, Animator
from .settings import DEFAULT_WIDTH, MAX_WIDTH, MIN_WIDTH, RATIO, STYLES, Preferences


def displays():
    primary = QGuiApplication.primaryScreen()
    others = [s for s in QGuiApplication.screens() if s != primary]
    return [s.availableGeometry() for s in [primary, *others] if s]


def flags(kind, pinned):
    w = Qt.WindowType
    value = w.FramelessWindowHint | w.WindowDoesNotAcceptFocus | w.NoDropShadowWindowHint
    value |= w.Window if kind == "wayland" else w.Tool
    if kind != "mac":
        value |= w.WindowStaysOnTopHint if pinned else w.WindowStaysOnBottomHint
    return value


class PetWindow(QWidget):
    def __init__(self, path, *, demo=False, quiet=False):
        self.path = path
        self.preview = demo or quiet
        self.prefs = Preferences() if self.preview else Preferences.read(path)
        self.kind = inputs.session_type()
        super().__init__(None, flags(self.kind, self.prefs.pinned))
        self.setWindowTitle(APP_NAME)
        self.setObjectName("HardWorkingHamster")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setMinimumSize(MIN_WIDTH, round(MIN_WIDTH / RATIO))
        self.setMaximumSize(MAX_WIDTH, round(MAX_WIDTH / RATIO))
        self.setGeometry(geometry.restore(self.prefs, displays()))
        self.icons = self.portraits()
        self.setWindowIcon(self.icons[self.prefs.character])
        self.anim = Animator(self.prefs.character, time.monotonic())
        self.source = inputs.Source(self) if self.preview else inputs.create_source(self, self.kind)
        self.access_guide = self.reopen_bundle = None
        self.quit_started = self.hovered = self.dragged = self.os_drag = False
        self.drag = self.pressed = self.hover_button = self.menu = self.tray = None
        self.demo_start = time.monotonic() if demo else None
        self.demo_index = -1
        self.next_access_check = self.next_repaint = 0.0
        self.cursor_pos = None
        self._shown = self._inside = False
        self._leave = QTimer(self)
        self._leave.setSingleShot(True)
        self._leave.setInterval(120)
        self._leave.timeout.connect(self._finish_leave)
        self._native_drag_end = QTimer(self)
        self._native_drag_end.setSingleShot(True)
        self._native_drag_end.timeout.connect(self._finish_native_drag)
        self._mapped = QTimer(self)
        self._mapped.setSingleShot(True)
        self._mapped.timeout.connect(self.restore_after_map)
        self._initial_rect = self.geometry()
        self.ticker = QTimer(self)
        self.ticker.setTimerType(Qt.TimerType.PreciseTimer)
        self.ticker.timeout.connect(self.tick)
        self.store_timer = QTimer(self)
        self.store_timer.setSingleShot(True)
        self.store_timer.timeout.connect(self.remember)
        self._reposition = QTimer(self)
        self._reposition.setSingleShot(True)
        self._reposition.timeout.connect(self.check_screens)
        app = QApplication.instance()
        app.screenRemoved.connect(self.screens_changed)
        app.screenAdded.connect(self.attach_screen)
        for screen in app.screens():
            self.attach_screen(screen)
        app.aboutToQuit.connect(self.shutdown)
        if not self.preview and QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(self.icons[self.prefs.character], self)
            self.tray.setToolTip(f"{APP_NAME} · 小鼠上班")
            self.tray_menu = QMenu(self)
            self.fill_menu(self.tray_menu)
            self.tray_menu.aboutToShow.connect(self.refresh_tray_menu)
            self.tray.setContextMenu(self.tray_menu)
            self.tray.activated.connect(self.tray_action)
            self.tray.show()

    def attach_screen(self, screen):
        screen.availableGeometryChanged.connect(self.screens_changed)
        self.screens_changed()

    def screens_changed(self, *args):
        self._reposition.start(300)

    def check_screens(self):
        if self.isVisible() and self.kind != "wayland" and displays():
            if not any(box.contains(self.geometry()) for box in displays()):
                self.setGeometry(geometry.restore(self.prefs, displays()))

    def apply_level(self):
        if self.kind == "mac":
            try:
                from .inputs.mac import set_mac_panel

                set_mac_panel(self, self.prefs.pinned)
            except (ImportError, AttributeError, RuntimeError, ValueError):
                self.notify("系统暂不支持调整窗口层级")

    def restore_after_map(self):
        # Some X11 window managers choose their own origin while mapping a tool window.
        if self.isVisible() and not self.quit_started and self.drag is None:
            self.setGeometry(self._initial_rect)
            self.check_screens()

    def showEvent(self, event):
        super().showEvent(event)
        self.apply_level()
        self.cursor_pos = None
        self.ticker.start(32)
        self._sync_hover()
        self.start_source()
        if self.kind == "x11":
            if self._shown:
                self._initial_rect = self.geometry()
            self._mapped.start(155)
        if not self._shown:
            self._shown = True
            if not self.preview and not self.path.exists():
                QTimer.singleShot(800, self.first_tip)

    def first_tip(self):
        if self.isVisible() and not self.quit_started:
            if self.source.needs_permission and self.prefs.sync:
                self.notify("右键小鼠 → 允许键鼠联动，或直接预览动作", 4800)
            elif self.kind == "wayland":
                self.notify("Wayland · 可点击小鼠互动，右键换班", 3800)
            elif self.source.active:
                self.notify("键鼠联动已开启，右键可暂停或换班", 3800)
            else:
                self.notify("拖动调整位置，右键换班或设置", 3200)

    def notify(self, text, duration=2600):
        QToolTip.showText(self.mapToGlobal(QPoint(6, -36)), text, self, QRect(), duration)

    def hideEvent(self, event):
        self._mapped.stop()
        if self.access_guide:
            self.access_guide.hide()
        self.source.stop()
        self.ticker.stop()
        self._leave.stop()
        self._native_drag_end.stop()
        self._inside = self.hovered = self.os_drag = False
        self.drag = self.pressed = self.hover_button = self.cursor_pos = None
        self.unsetCursor()
        super().hideEvent(event)

    def remember(self):
        if self.preview:
            return
        if self.kind != "wayland":
            self.prefs.x, self.prefs.y = self.x(), self.y()
        self.prefs.width = self.width()
        self.prefs.character = self.anim.selected
        try:
            self.prefs.save(self.path)
        except OSError:
            if self.isVisible() and not self.quit_started:
                self.notify("无法写入偏好设置，本次调整仅在当前会话生效")

    def moveEvent(self, event):
        super().moveEvent(event)
        if self.isVisible() and hasattr(self, "store_timer"):
            self.store_timer.start(450)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.isVisible() and hasattr(self, "store_timer"):
            self.store_timer.start(450)
            if self.os_drag:
                self._native_drag_end.start(400)

    def start_source(self):
        if (
            self.preview
            or self.demo_start is not None
            or self.quit_started
            or not self.prefs.sync
            or not self.isVisible()
            or self.source.active
        ):
            return
        waiting = self.access_guide and self.access_guide.isVisible()
        try:
            self.source.start()
        except (AttributeError, RuntimeError, OSError, TypeError, ValueError):
            self.source.stop()
        self.next_access_check = time.monotonic() + (1 if waiting else 3)
        if waiting:
            self.access_guide.refresh()
            if self.source.active:
                self.notify("键鼠联动已开启")

    def shutdown(self):
        if self.quit_started:
            return
        self.quit_started = True
        self.ticker.stop()
        self.store_timer.stop()
        self._reposition.stop()
        self._leave.stop()
        self._native_drag_end.stop()
        self._mapped.stop()
        self.source.stop()
        self.anim.clear_caption()
        self.remember()
        if self.tray:
            self.tray.hide()

    def closeEvent(self, event):
        self.shutdown()
        event.accept()
        QApplication.instance().quit()

    def tap(self, label=""):
        if self.isVisible() and not self.quit_started:
            self.anim.tap(time.monotonic(), label if self.source.labels else "")
            self.next_repaint = 0

    def pointer(self, dx, clicked=False):
        if self.isVisible() and not self.quit_started and self.drag is None:
            self.anim.pointer(time.monotonic(), dx, clicked)
            self.next_repaint = 0

    def tick(self):
        now = time.monotonic()
        # A transparent native window may not get a matching enter after leave.
        # Use this sample solely for hit testing unless activity sync is enabled.
        pos = None
        if self.kind in ("mac", "windows", "x11"):
            pos = QCursor.pos()
            self._sync_hover(pos)
        if self.demo_start is not None:
            self.demo_tick(now)
        elif self.source.active:
            self.source.sample(now)
            if pos is not None and self.source.active and not getattr(self.source, "locked", False):
                if self.cursor_pos is not None and pos != self.cursor_pos:
                    self.pointer(pos.x() - self.cursor_pos.x())
                self.cursor_pos = pos
        elif self.source.needs_permission and now >= self.next_access_check and self.prefs.sync:
            self.start_source()
        if now >= self.next_repaint:
            frame = self.anim.frame(now)
            self.next_repaint = now + (
                0.076 if frame.act == "idle" else 0.058 if frame.act == "sleep" else 0.012
            )
            self.update()

    def demo_tick(self, now):
        phase = now - self.demo_start
        index = int(phase * 6)
        if index == self.demo_index:
            return
        self.demo_index = index
        if phase < 2.7:
            self.anim.tap(now)
        elif phase < 5:
            self.anim.pointer(now, 32 * sin(phase * 6), clicked=index % 4 == 0)
        elif phase < 7.3:
            self.anim.last = now - 9.4
        elif phase < 10:
            self.anim.last = now - 25
        elif self.preview:
            self.demo_start = now
            self.demo_index = -1
            self.anim.reset(now)
        else:
            self.stop_demo()

    def stop_demo(self):
        if self.demo_start is not None:
            self.demo_start = None
            self.anim.reset(time.monotonic())
            self.start_source()

    def play_demo(self):
        if self.access_guide:
            self.access_guide.hide()
        self.source.stop()
        self.demo_start = time.monotonic()
        self.anim.reset(self.demo_start)
        self.demo_index = -1

    def buttons(self):
        w = self.width()
        return {"quit": QRect(w - 38, 12, 24, 24), "options": QRect(w - 66, 12, 24, 24)}

    def hit_button(self, pos):
        return next((kind for kind, area in self.buttons().items() if area.contains(pos)), None)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        p.fillRect(self.rect(), Qt.GlobalColor.transparent)
        p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        if self.kind in ("mac", "windows"):
            # At zero alpha layered windows can lose pointer hits inside the art's
            # transparent gaps. A one-step alpha floor keeps the whole frame usable.
            p.fillRect(self.rect(), art.fade("#ffffff", 1 / 255.0))
        art.paint(
            p,
            QRectF(self.rect()).adjusted(5, 4, -5, -4),
            self.anim.frame(time.monotonic()),
            self.prefs.style,
        )
        if self.hovered or self._holding_controls():
            self.draw_handles(p)
        p.end()

    def draw_handles(self, p):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        frame = QRectF(self.rect()).adjusted(3, 3, -3, -3)
        art.box(
            p, frame.x(), frame.y(), frame.width(), frame.height(), 12, None, art.fade("#27334c", 0.28), 2.6
        )
        art.box(
            p, frame.x(), frame.y(), frame.width(), frame.height(), 12, None, art.fade("#d9fff5", 0.9), 1.15
        )
        for x in (7, self.width() - 7):
            for y in (7, self.height() - 7):
                art.oval(p, x, y, 3.6, 3.6, "#d9fff5", "#5a8c8b", 1)
        # The four bars point to draggable sides, the dots to diagonal handles.
        for x in (4, self.width() - 4):
            art.box(p, x - 2.3, self.height() / 2 - 10, 4.6, 20, 2.3, "#d9fff5", "#5a8c8b", 1)
        for y in (4, self.height() - 4):
            art.box(p, self.width() / 2 - 10, y - 2.3, 20, 4.6, 2.3, "#d9fff5", "#5a8c8b", 1)
        for name, rect in self.buttons().items():
            q = QRectF(rect).center()
            active = self.hover_button == name
            bg = ("#da6158" if name == "quit" else "#29796f") if active else "#333746"
            art.oval(p, q.x(), q.y(), 11.7, 11.7, art.fade(bg, 0.94), art.fade("#ffffff", 0.6), 1)
            with art.local(p, q.x(), q.y()):
                if name == "quit":
                    art.line(p, "#ffffff", 1.9, (-4, -4), (4, 4))
                    art.line(p, "#ffffff", 1.9, (-4, 4), (4, -4))
                else:
                    for dx in (-5, 0, 5):
                        art.oval(p, dx, 0, 1.35, 1.35, "#ffffff")

    def _holding_controls(self):
        return bool(
            self.drag is not None or self.pressed or self.os_drag or (self.menu and self.menu.isVisible())
        )

    def _show_controls(self, pos):
        self._leave.stop()
        self._inside = True
        button = self.hit_button(pos)
        if not self.hovered or self.hover_button != button:
            self.hovered = True
            self.hover_button = button
            self.update()
        if not self._holding_controls():
            cursor = (
                Qt.CursorShape.PointingHandCursor
                if button
                else geometry.edge_cursor(geometry.edges_at(pos, self.size()))
            )
            if self.cursor().shape() != cursor:
                self.setCursor(cursor)

    def _defer_leave(self):
        self._inside = False
        if self.hovered and not self._holding_controls() and not self._leave.isActive():
            self._leave.start()

    def _sync_hover(self, screen_pos=None):
        if not self.isVisible() or self.quit_started:
            return
        if self.kind in ("mac", "windows", "x11"):
            local = self.mapFromGlobal(screen_pos if screen_pos is not None else QCursor.pos())
            if self.rect().contains(local):
                self._show_controls(local)
                return
            self._defer_leave()
        elif not self._inside:
            # Wayland supplies window-relative positions only.
            self._defer_leave()

    def _finish_leave(self):
        if not self.isVisible() or self.quit_started or self._holding_controls():
            return
        if self.kind in ("mac", "windows", "x11"):
            local = self.mapFromGlobal(QCursor.pos())
            if self.rect().contains(local):
                self._show_controls(local)
                return
        elif self._inside:
            return
        self.hovered = False
        self.hover_button = None
        self.unsetCursor()
        self.update()

    def _finish_native_drag(self):
        # A compositor can finish a native resize without sending button-up to Qt.
        self.os_drag = False
        self._native_drag_end.stop()
        self._sync_hover()
        self.update()

    def enterEvent(self, event):
        self._show_controls(event.position().toPoint())
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._defer_leave()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        self._mapped.stop()
        self._show_controls(event.position().toPoint())
        if event.button() == Qt.MouseButton.RightButton:
            self.open_menu(event.globalPosition().toPoint())
            return
        if event.button() != Qt.MouseButton.LeftButton:
            return
        pos = event.position().toPoint()
        self.pressed = self.hit_button(pos)
        self.dragged = self.os_drag = False
        if not self.pressed:
            edges = geometry.edges_at(pos, self.size())
            self.drag = (event.globalPosition().toPoint(), self.geometry(), edges)
            if self.kind == "wayland" and edges:
                self.os_drag = self.windowHandle().startSystemResize(edges)
                if self.os_drag:
                    self.drag = None
                    self._native_drag_end.start(600)
            self.setCursor(geometry.edge_cursor(edges) if edges else Qt.CursorShape.ClosedHandCursor)
        self.update()

    def mouseMoveEvent(self, event):
        pos = event.position().toPoint()
        if self.drag and event.buttons() & Qt.MouseButton.LeftButton:
            start, frame, edges = self.drag
            delta = event.globalPosition().toPoint() - start
            if not self.dragged and delta.manhattanLength() < 3:
                return
            self.dragged = True
            if self.kind == "wayland" and not edges and self.windowHandle().startSystemMove():
                self.os_drag = True
                self._native_drag_end.start(600)
                self.drag = None
                return
            if edges:
                screen = QGuiApplication.screenAt(frame.center()) or self.screen()
                self.setGeometry(geometry.resize_from(frame, edges, delta, screen.availableGeometry()))
            else:
                self.move(frame.topLeft() + delta)
            return
        if not event.buttons():
            self.drag = self.pressed = None
            if self.os_drag:
                self._finish_native_drag()
        if self.rect().contains(pos):
            self._show_controls(pos)
            if not self.source.active and self.demo_start is None and not self.hover_button:
                self.pointer(pos.x() - self.width() / 2)
        else:
            self._defer_leave()

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        pos = event.position().toPoint()
        pressed, drag = self.pressed, self.drag
        self.pressed = self.drag = None
        self.unsetCursor()
        self._finish_native_drag()
        if self.rect().contains(pos):
            self._show_controls(pos)
        else:
            self._defer_leave()
        if pressed and self.hit_button(pos) == pressed:
            if pressed == "quit":
                self.close()
                return
            self.open_menu(event.globalPosition().toPoint())
        elif drag and not self.dragged and not self.os_drag and not drag[2]:
            self.anim.pet(time.monotonic())
        elif (
            self.kind != "wayland"
            and self.dragged
            and not any(g.contains(self.geometry()) for g in displays())
        ):
            area = (
                QGuiApplication.screenAt(event.globalPosition().toPoint()) or self.screen()
            ).availableGeometry()
            self.setGeometry(geometry.fit(self.geometry(), area))
        self.update()

    def portraits(self):
        return {c: QIcon(QPixmap.fromImage(art.portrait(c, style=self.prefs.style))) for c in CHARACTERS}

    def refresh_identity(self):
        icon = self.icons[self.anim.selected]
        self.setWindowIcon(icon)
        QApplication.instance().setWindowIcon(icon)
        if self.tray:
            self.tray.setIcon(icon)
        self.remember()
        self.update()

    def change(self, character):
        self.stop_demo()
        self.anim.change(character, time.monotonic())
        self.refresh_identity()

    def set_art_style(self, style):
        if not isinstance(style, str) or style not in STYLES or style == self.prefs.style:
            return
        # Changing the illustration never restarts an action, preview, or handover.
        self.prefs.style = style
        self.icons = self.portraits()
        self.refresh_identity()

    def set_pinned(self, value):
        if value == self.prefs.pinned:
            return
        self.prefs.pinned = value
        if self.kind == "mac":
            self.apply_level()
            self._sync_hover()
        else:
            visible = self.isVisible()
            before = self.geometry()
            self.setWindowFlags(flags(self.kind, value))
            self.setGeometry(before)
            if visible:
                self.show()
        self.remember()

    def reset_location(self):
        self._mapped.stop()
        self.prefs.width = DEFAULT_WIDTH
        self.prefs.x = self.prefs.y = None
        self.setGeometry(geometry.restore(self.prefs, displays()))
        if not self.isVisible():
            self.show()
        self.remember()

    def preset(self, width):
        self._mapped.stop()
        area = self.screen().availableGeometry()
        size = QRect(0, 0, width, round(width / RATIO))
        size.moveCenter(self.geometry().center())
        self.setGeometry(geometry.fit(size, area))
        self.remember()

    def show_input_setup(self):
        if (
            self.preview
            or self.kind != "mac"
            or self.quit_started
            or not self.isVisible()
            or self.demo_start is not None
            or not hasattr(self.source, "access")
        ):
            return
        if self.source.active:
            self.notify("键鼠联动已开启")
            return
        if self.access_guide is None:
            from .mac_access import InputGuide

            self.access_guide = InputGuide(self)
        self.access_guide.display()

    def toggle_sync(self, enable=None):
        self.stop_demo()
        if enable is None:
            enable = not self.source.active
        if not enable:
            self.prefs.sync = False
            self.source.stop()
            self.anim.reset(time.monotonic())
            if self.access_guide:
                self.access_guide.hide()
        else:
            self.prefs.sync = True
            self.start_source()
            if self.source.needs_permission and self.source.can_request:
                self.source.request()
                self.start_source()
            if not self.source.active:
                if self.kind == "mac" and hasattr(self.source, "access"):
                    self.show_input_setup()
                else:
                    self.notify(self.source.reason)
        self.remember()

    def toggle_labels(self):
        if self.source.labels:
            self.source.protect()
            self.update()
            return
        box = QMessageBox(self)
        box.setWindowTitle(APP_NAME)
        box.setText("仅本次运行显示真实键名？")
        box.setInformativeText(
            "按键名称会短暂出现在小鼠旁边。旁观者和共享屏幕的观众可能看到输入。"
            "输入密码或验证码前，请切回装饰特效。应用不会保存或发送按键。"
        )
        accept = box.addButton("仅本次开启", QMessageBox.ButtonRole.AcceptRole)
        cancel = box.addButton("保留装饰", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(cancel)
        box.setEscapeButton(cancel)
        box.exec()
        if box.clickedButton() == accept and not self.source.set_labels(True):
            self.notify(
                getattr(self.source, "label_reason", "当前无法安全显示键名，已保留装饰特效。"), 4200
            )

    def tray_action(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger and self.kind != "mac":
            self.open_menu(QCursor.pos())

    def refresh_tray_menu(self):
        # Keep a native context menu for desktop shells that do not emit activation events.
        menu = self.tray_menu
        for action in menu.actions():
            if action.menu():
                action.menu().deleteLater()
        menu.clear()
        self.fill_menu(menu)

    def open_menu(self, pos):
        if self.menu and self.menu.isVisible():
            return
        if self.menu:
            self.menu.deleteLater()
        self.menu = QMenu(self)
        self.fill_menu(self.menu)
        self.menu.aboutToHide.connect(self._menu_closed)
        self.menu.popup(pos)
        self.update()

    def _menu_closed(self):
        # aboutToHide fires while isVisible() is still true.
        if self.isVisible() and not self.quit_started:
            self._leave.start()
            self.update()

    def fill_menu(self, menu):
        menu.setSeparatorsCollapsible(True)

        def item(label, action, parent=menu, icon=None, check=None):
            a = parent.addAction(icon, label) if icon else parent.addAction(label)
            if check is not None:
                a.setCheckable(True)
                a.setChecked(check)
            a.triggered.connect(lambda checked=False: action())
            return a

        def style_menu():
            submenu = menu.addMenu("画风 · " + STYLES[self.prefs.style])
            choices = QActionGroup(submenu)
            choices.setExclusive(True)
            for style, title in STYLES.items():
                choices.addAction(
                    item(
                        title,
                        lambda key=style: self.set_art_style(key),
                        submenu,
                        check=style == self.prefs.style,
                    )
                )

        if self.isVisible():
            group = menu.addMenu(self.icons[self.anim.selected], "换班 · " + NAMES[self.anim.selected])
            for which in CHARACTERS:
                item(
                    NAMES[which],
                    lambda key=which: self.change(key),
                    group,
                    self.icons[which],
                    which == self.anim.selected,
                )
            style_menu()
            if self.demo_start is None:
                item("预览动作  ·  10 秒", self.play_demo)
            else:
                item("停止预览", self.stop_demo)
            menu.addSeparator()
            if (
                not self.preview
                and type(self.source) is not inputs.Source
                and self.kind in ("mac", "x11", "windows")
            ):
                if self.demo_start is None:
                    label = "键鼠联动"
                    if self.source.needs_permission:
                        label = "允许键鼠联动…" if self.source.can_request else "检查键鼠联动…"
                    # Authorization can change while the menu is open. An old
                    # Enable action must not turn off the newly granted source.
                    enable = not self.source.active
                    item(label, lambda: self.toggle_sync(enable=enable), check=self.source.active)
                    item(
                        "显示真实键名" + ("" if self.source.labels else "…"),
                        self.toggle_labels,
                        check=self.source.labels,
                    ).setEnabled(self.source.active)
            else:
                menu.addAction("预览模式" if self.preview else self.source.reason).setEnabled(False)
            menu.addSeparator()
            managed = self.kind == "wayland"
            prefix = "请求" if managed else ""
            item(prefix + "置顶显示", lambda: self.set_pinned(True), check=self.prefs.pinned)
            item(prefix + "仅桌面显示", lambda: self.set_pinned(False), check=not self.prefs.pinned)
            if managed:
                menu.addAction("实际层级由桌面环境管理").setEnabled(False)
            sizes = menu.addMenu("小鼠大小")
            for text, width in (("迷你", 192), ("标准", DEFAULT_WIDTH), ("大号", 456), ("特大", 648)):
                item(text, lambda w=width: self.preset(w), sizes, check=self.width() == width)
            if not managed:
                item("恢复大小与位置", self.reset_location)
            if self.tray:
                item("暂时隐藏", self.hide)
        else:
            item("显示小鼠", self.show)
            style_menu()
            item("恢复大小与位置", self.reset_location)
        menu.addSeparator()
        item(f"退出 {APP_NAME}", self.close)

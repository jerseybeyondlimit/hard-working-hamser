"""Exercise permission transitions with simulated status only, never a live input device."""

import plistlib
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest
from PySide6.QtCore import QPoint

from desk_rat import APP_NAME, inputs, mac_access
from desk_rat.settings import Preferences
from desk_rat.window import PetWindow


@pytest.fixture
def running(qt, monkeypatch, tmp_path):
    mac = pytest.importorskip("desk_rat.inputs.mac")
    state = Mock()
    state.CGPreflightListenEventAccess.return_value = False
    hid = Mock(return_value=2)
    center = Mock()
    monkeypatch.setattr(mac, "CG", state)
    monkeypatch.setattr(mac, "_listen_check", lambda: hid)
    monkeypatch.setattr(mac, "NSDistributedNotificationCenter", Mock(defaultCenter=lambda: center))
    monkeypatch.setattr(mac, "set_mac_panel", Mock())
    monkeypatch.setattr(mac.MacSource, "_counts", Mock(return_value=(0, 0, 0)))
    monkeypatch.setattr(inputs, "session_type", lambda: "mac")
    monkeypatch.setattr("desk_rat.window.QSystemTrayIcon.isSystemTrayAvailable", lambda: False)
    monkeypatch.setattr(mac_access, "open_settings", Mock(return_value=True))
    monkeypatch.setattr(mac_access, "reveal", Mock(return_value=True))
    bundle = tmp_path / "版本 0.3.1" / (APP_NAME + ".app")
    monkeypatch.setattr(mac_access, "running_bundle", lambda: bundle)
    pet = PetWindow(tmp_path / "prefs.json")
    pet.notify = Mock()
    try:
        pet.show()
        qt.processEvents()
        pet.ticker.stop()
        assert not pet.source.active
        state.CGRequestListenEventAccess.assert_not_called()
        yield pet, state, hid, center
    finally:
        pet.close()
        pet.deleteLater()
        qt.processEvents()
        state.CGEventTapCreate.assert_not_called()


@pytest.mark.parametrize(("code", "status"), [(1, "denied"), (0, "reopen"), (2, "undecided")])
def test_denial_relaunch_and_prompt_are_distinct(running, code, status):
    pet, cg, hid, _ = running
    hid.return_value = code
    for _ in range(3):
        pet.toggle_sync(enable=True)
    guide = pet.access_guide
    src = pet.source
    assert guide.isVisible() and not src.active and src.needs_permission
    assert src.access == status and not src.can_request
    assert cg.CGRequestListenEventAccess.call_count == (1 if code == 2 else 0)
    src._counts.assert_not_called()
    hid.assert_called_with(1)
    assert guide.location.text() == str(mac_access.running_bundle())
    assert guide.finder.isVisible() and guide.retry.isVisible()
    guide.finder.click()
    mac_access.reveal.assert_called_once_with(mac_access.running_bundle())
    if code == 0:
        assert guide.primary.text() == "重开此版本"
        mac_access.open_settings.assert_not_called()
    else:
        guide.primary.click()
        mac_access.open_settings.assert_called_once_with()
    assert not src.active and not src.labels
    cg.CGPreflightListenEventAccess.return_value = True
    pet.next_access_check = 0
    pet.tick()
    assert src.active and not src.labels and not src.needs_permission and not guide.isVisible()
    assert pet.notify.call_args.args[0] == "键鼠联动已开启"
    pet.tap()
    assert pet.anim.action == "type" and not pet.anim._caption


def test_setup_dialog_requires_explicit_click_and_respects_pause(running):
    pet, cg, _, _ = running
    pet.show_input_setup()
    guide = pet.access_guide
    assert guide.isVisible() and not guide.restart.isVisible() and not guide.finder.isVisible()
    cg.CGRequestListenEventAccess.assert_not_called()
    guide.primary.click()
    cg.CGRequestListenEventAccess.assert_called_once()
    assert "等待" in guide.title.text()
    pet.toggle_sync(enable=False)
    cg.CGPreflightListenEventAccess.return_value = True
    pet.next_access_check = 0
    pet.tick()
    assert not guide.isVisible() and not pet.source.active and not Preferences.read(pet.path).sync


def test_grant_while_menu_open_cannot_switch_sync_off(running):
    pet, cg, _, _ = running
    pet.open_menu(QPoint(14, 22))
    action = next(a for a in pet.menu.actions() if "允许键鼠联动" in a.text())
    cg.CGPreflightListenEventAccess.return_value = True
    pet.next_access_check = 0
    pet.tick()
    assert pet.source.active
    pet.menu.close()
    action.trigger()
    assert pet.source.active and pet.prefs.sync and pet.access_guide is None
    cg.CGRequestListenEventAccess.assert_not_called()


def test_failure_after_grant_cleans_partial_observer_without_permission_nag(running):
    pet, cg, _, center = running
    cg.CGPreflightListenEventAccess.return_value = True
    token = object()
    register = center.addObserverForName_object_queue_usingBlock_
    register.side_effect = [token, RuntimeError("simulated setup failure")]
    pet.toggle_sync(enable=True)
    src = pet.source
    assert src.access == "granted" and not src.needs_permission and not src.active
    assert "已获准" in pet.access_guide.detail.text()
    center.removeObserver_.assert_called_once_with(token)
    assert src.lock_token is src.unlock_token is None
    cg.CGRequestListenEventAccess.assert_not_called()
    register.side_effect = None
    pet.access_guide.primary.click()
    assert src.active and not pet.access_guide.isVisible()


def test_failed_check_and_revocation_stop_feedback(running):
    pet, cg, _, _ = running
    src = pet.source
    cg.CGPreflightListenEventAccess.side_effect = OSError("no status")
    pet.toggle_sync(enable=True)
    assert not src.active and not src.needs_permission and src.access == "error"
    assert "无法检查" in pet.access_guide.detail.text()
    cg.CGRequestListenEventAccess.assert_not_called()
    cg.CGPreflightListenEventAccess.side_effect = None
    cg.CGPreflightListenEventAccess.return_value = True
    pet.access_guide.primary.click()
    assert src.active
    cg.CGPreflightListenEventAccess.return_value = False
    assert not src.set_labels(True)
    assert src.needs_permission and not src.active and not src.labels


def test_reopen_targets_only_running_bundle(running):
    pet, _, hid, _ = running
    hid.return_value = 0
    pet.toggle_sync(enable=True)
    pet.access_guide.primary.click()
    assert pet.quit_started and pet.reopen_bundle == mac_access.running_bundle()


def test_only_frozen_app_can_reopen_itself(monkeypatch, tmp_path):
    bundle = tmp_path / (APP_NAME + ".app")
    binary = bundle / "Contents" / "MacOS" / APP_NAME
    monkeypatch.setattr(sys, "executable", str(binary))
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    assert mac_access.running_bundle() is None
    monkeypatch.setattr(sys, "frozen", True)
    assert mac_access.running_bundle() == bundle.resolve()
    monkeypatch.setattr(sys, "executable", str(Path("python")))
    assert mac_access.running_bundle() is None


def test_mac_build_preserves_explicit_identity_and_bundle_id(monkeypatch, tmp_path):
    import build

    run = Mock()
    monkeypatch.setattr(build.subprocess, "run", run)
    info = tmp_path / "Contents" / "Info.plist"
    info.parent.mkdir()
    for identity in (None, "Apple Development: Example"):
        info.write_bytes(plistlib.dumps({}))
        build.mac_info(tmp_path, identity)
        manifest = plistlib.loads(info.read_bytes())
        assert manifest["CFBundleIdentifier"] == "io.deskrat.desktop"
        sign, verify = run.call_args_list[-2:]
        assert sign.args[0][3] == (identity or "-")
        assert "--verify" in verify.args[0] and "--deep" in verify.args[0]
        assert sign.kwargs["check"] and verify.kwargs["check"]

import json

import pytest

from desk_rat.settings import MAX_WIDTH, MIN_WIDTH, Preferences


def test_atomic_allow_list_and_restart(tmp_path):
    p = tmp_path / "nested" / "settings.json"
    original = Preferences(character="fancy", x=-824, y=105, pinned=False, width=477, sync=False)
    original.save(p)
    assert Preferences.read(p) == original
    assert set(json.loads(p.read_bytes())) == {"character", "width", "x", "y", "pinned", "sync", "style"}
    assert list(p.parent.iterdir()) == [p]
    original.character = "golden"
    original.save(p)
    assert Preferences.read(p).character == "golden"


@pytest.mark.parametrize("data", [b"{", b"[]", b"\xff", b"z" * 20000, b"null", b"[" * 5000])
def test_corrupt_or_oversized_preferences_fall_back(tmp_path, data):
    p = tmp_path / "p.json"
    assert Preferences.read(p) == Preferences()
    p.write_bytes(data)
    assert Preferences.read(p) == Preferences()


def test_settings_sanitize_types_and_ignore_extraneous_values(tmp_path):
    p = tmp_path / "p.json"
    values = dict(
        x=9,
        y=1_000_000,
        width=False,
        character=[],
        pinned="true",
        sync=0,
        labels=True,
        history=["Space"],
        user_ref="extraneous",
    )
    p.write_text(json.dumps(values))
    saved = Preferences.read(p)
    assert saved == Preferences()
    saved.save(p)
    assert "labels" not in p.read_text() and "Space" not in p.read_text()
    for raw, expected in [(-5, MIN_WIDTH), (4300, MAX_WIDTH)]:
        p.write_text(json.dumps({"width": raw}))
        assert Preferences.read(p).width == expected


def test_failure_during_replace_preserves_previous_preferences(tmp_path, monkeypatch):
    p = tmp_path / "p.json"
    Preferences().save(p)

    def fail(src, dest):
        raise OSError("simulated write protection")

    monkeypatch.setattr("desk_rat.settings.os.replace", fail)
    with pytest.raises(OSError):
        Preferences(character="gerbil").save(p)
    assert Preferences.read(p) == Preferences()
    assert list(tmp_path.iterdir()) == [p]


def test_branding_preserves_legacy_location_locks_and_preferences(qt, tmp_path, monkeypatch):
    import release

    from desk_rat import APP_NAME, __version__, app

    assert APP_NAME == release.NAME == "Hard-working Hamster"
    assert __version__ == release.VERSION
    assert release.asset("macos", "arm64") == f"Hard-working-Hamster-{__version__}-macos-arm64.zip"
    original = qt.applicationName()
    monkeypatch.setattr(
        app.QStandardPaths, "writableLocation", lambda _: str(tmp_path / qt.applicationName())
    )
    try:
        qt.setApplicationName("Desk Rat")
        legacy = app.settings_path()
        prefs = Preferences(character="dwarf", x=-14, y=20, width=456, pinned=False, sync=False)
        prefs.save(legacy)
        qt.setApplicationName(APP_NAME)
        new = app.settings_path()
        assert new == legacy and Preferences.read(new) == prefs
        old = app.SingleInstance(legacy.parent)
        second = app.SingleInstance(new.parent)
        assert old.acquire()
        try:
            assert not second.acquire() and old.signal.exists()
        finally:
            old.release()
    finally:
        qt.setApplicationName(original)


@pytest.mark.parametrize("invalid", [None, 1, True, "pastel", [], {}, ""])
def test_missing_or_unrecognized_style_preserves_old_desktop_preferences(tmp_path, invalid):
    path = tmp_path / "prefs.json"
    legacy = dict(character="golden", pinned=False, width=456, x=-80, y=90, sync=False)
    for raw in (legacy, {**legacy, "style": invalid}):
        path.write_text(json.dumps(raw), encoding="utf-8")
        assert Preferences.read(path) == Preferences(**legacy, style="crayon")
    changed = Preferences(**legacy, style="classic")
    changed.save(path)
    assert Preferences.read(path) == changed

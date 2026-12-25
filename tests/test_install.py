"""Offline release, installation, rollback and preservation tests. No network is used."""

import json
import os
import shutil
import stat
import tarfile
import urllib.error
import zipfile
from types import SimpleNamespace

import install
import payload
import pytest
import release


@pytest.mark.parametrize(
    ("platform", "machine", "pair"),
    [
        ("darwin", "arm64", ("macos", "arm64")),
        ("darwin", "x86_64", ("macos", "x86_64")),
        ("win32", "AMD64", ("windows", "x86_64")),
        ("linux", "aarch64", ("linux", "arm64")),
        ("linux", "x64", ("linux", "x86_64")),
    ],
)
def test_machine_names(platform, machine, pair):
    assert release.target(platform, machine) == pair
    assert release.asset(*pair).endswith(".tar.gz" if platform == "linux" else ".zip")


@pytest.mark.parametrize(
    "valid",
    [
        "owner/desk_rat",
        "https://github.com/owner/desk_rat/",
        "git@github.com:owner/desk_rat.git",
        "ssh://git@github.com/owner/desk_rat.git",
    ],
)
def test_normalize_repo(valid):
    assert payload.repository(valid) == "owner/desk_rat"


@pytest.mark.parametrize(
    "unsafe",
    [
        "file:///tmp/demo",
        "https://user:token@github.com/user/x",
        "https://github.com/x/../p",
        "user/repo?query",
        "https://github.example.org/a/b",
        "user/../anything",
        "x/.",
        "/root",
    ],
)
def test_invalid_repositories_are_not_used(unsafe):
    with pytest.raises(ValueError):
        payload.repository(unsafe)


def app(root, contents="app"):
    bundle = root / release.NAME
    bundle.mkdir(parents=True)
    (bundle / release.NAME).write_text(contents, encoding="utf-8")
    (bundle / release.NAME).chmod(0o755)
    (bundle / "hard-working-hamster.png").write_bytes(b"image")
    return bundle


def test_roundtrip_linux_and_tamper(tmp_path):
    source = app(tmp_path / "source")
    if os.name != "nt":
        (source / "link").symlink_to("hard-working-hamster.png")
    archive = release.archive(source, "linux", "arm64", tmp_path / "out")
    stage = tmp_path / "stage"
    stage.mkdir()
    result = payload.extract_verified(archive, stage, "linux", "arm64")
    assert (result / release.NAME).read_text() == "app"
    if os.name != "nt":
        assert (result / "link").is_symlink() and (result / "link").read_bytes() == b"image"
        assert os.access(result / release.NAME, os.X_OK)
    with archive.open("ab") as f:
        f.write(b"tampered")
    with pytest.raises(ValueError, match="SHA-256"):
        payload.checksum(archive)
    with pytest.raises(ValueError, match="平台"):
        payload.extract_verified(archive, stage, "linux", "x86_64")


def test_checksums_must_agree_and_match_exactly(tmp_path):
    p = tmp_path / "test.zip"
    p.write_bytes(b"fixture")
    with pytest.raises(ValueError):
        payload.checksum(p)
    good = release.sha256(p) + "  test.zip\n"
    side = p.with_name(p.name + ".sha256")
    side.write_text(good + good)
    with pytest.raises(ValueError):
        payload.checksum(p)
    side.write_text(good)
    (tmp_path / "SHA256SUMS").write_text("0" * 64 + "  test.zip\n")
    with pytest.raises(ValueError):
        payload.checksum(p)


@pytest.mark.parametrize(
    "name",
    [
        "../outside",
        "Hard-working Hamster/../../outside",
        "/Hard-working Hamster/Hard-working Hamster",
        "other/Hard-working Hamster.exe",
        "Hard-working Hamster/evil:alternate",
        "Hard-working Hamster/..\\outside",
        "Hard-working Hamster/con.txt",
        "Hard-working Hamster/a./README",
    ],
)
def test_reject_zip_traversal_and_invalid_names(tmp_path, name):
    path = tmp_path / "malformed.zip"
    with zipfile.ZipFile(path, "w") as writer:
        writer.writestr(name, b"test")
    with pytest.raises(ValueError):
        payload.unpack(path, tmp_path / "work", "windows")
    assert not (tmp_path / "outside").exists()


def test_reject_tar_links_outside_and_special_files(tmp_path):
    for i, kind in enumerate((tarfile.SYMTYPE, tarfile.LNKTYPE, tarfile.FIFOTYPE)):
        path = tmp_path / f"{i}.tar.gz"
        with tarfile.open(path, "w:gz") as writer:
            entry = tarfile.TarInfo("Hard-working Hamster/payload")
            entry.type = kind
            entry.linkname = "../../outside"
            writer.addfile(entry)
        with pytest.raises(ValueError):
            payload.unpack(path, tmp_path / f"work-{i}", "linux")


def test_reject_zip_symlinks_before_following(tmp_path):
    archive = tmp_path / "bad.zip"
    with zipfile.ZipFile(archive, "w") as z:
        entry = zipfile.ZipInfo("Hard-working Hamster.app/escape")
        entry.external_attr = (stat.S_IFLNK | 0o777) << 16
        z.writestr(entry, "../../outside")
    with pytest.raises(ValueError):
        payload.unpack(archive, tmp_path / "zip-staging", "macos")


def test_release_missing_falls_back_but_bad_checksum_does_not(tmp_path, monkeypatch):
    args = SimpleNamespace(source=False, package=None, repo="owner/desk_rat", release_only=False)
    calls = []

    def missing(url, out, limit):
        raise urllib.error.HTTPError(url, 404, "not found", None, None)

    def fake_build(work, system):
        calls.append("source")
        return work / "mock"

    monkeypatch.setattr(payload, "download", missing)
    monkeypatch.setattr(install, "build_source", fake_build)
    assert install.prepare(args, tmp_path, "linux", "arm64")[1] == "source"
    args.release_only = True
    with pytest.raises(RuntimeError):
        install.prepare(args, tmp_path, "linux", "arm64")
    args.release_only = False

    def invalid(url, out, limit):
        out.write_bytes(b"oops")

    monkeypatch.setattr(payload, "download", invalid)
    with pytest.raises(ValueError):
        install.prepare(args, tmp_path, "linux", "arm64")
    assert calls == ["source"]


def test_mock_github_release_and_combined_sha(tmp_path, monkeypatch):
    path = release.archive(app(tmp_path / "source"), "linux", "arm64", tmp_path / "dist")

    def mirror(url, out, limit):
        assert url.startswith("https://github.com/owner/repo/releases/latest/download/")
        if url.endswith(".sha256"):
            raise urllib.error.HTTPError(url, 404, "not found", None, None)
        shutil.copy2(path.parent / out.name, out)

    monkeypatch.setattr(payload, "download", mirror)
    args = SimpleNamespace(source=False, package=None, repo="owner/repo", release_only=False)
    bundle, method = install.prepare(args, tmp_path, "linux", "arm64")
    assert method == "package"
    assert (bundle / release.NAME).read_text() == "app"


def test_install_rollback_upgrade_uninstall_and_preserve(tmp_path, monkeypatch):
    root = tmp_path / "desktop % 应用"
    root.mkdir()
    other = root / "unrelated.txt"
    other.write_text("keep")
    current = install.Installation("linux", "arm64", root)
    assert not current.inspect()
    monkeypatch.setattr(install, "verify", lambda bundle, system: None)
    with current.transaction() as (work, launcher):
        current.apply(work, launcher, app(work, "v1"), "package")
    before = current.inspect()
    assert before["method"] == "package"
    assert "%%" in current.entry.read_text() and "Terminal=false" in current.entry.read_text()

    def fail_post_install(bundle, system):
        if bundle == current.app:
            raise RuntimeError("self-test failed")

    with monkeypatch.context() as m:
        m.setattr(install, "verify", fail_post_install)
        with (
            pytest.raises(RuntimeError, match="self-test failed"),
            current.transaction() as (work, launcher),
        ):
            current.apply(work, launcher, app(work, "broken"), "source")
    assert current.inspect() == before and (current.app / release.NAME).read_text() == "v1"
    with current.transaction() as (work, launcher):
        current.apply(work, launcher, app(work, "v2"), "source")
    assert current.inspect()["method"] == "source"
    foreign = current.app / "do not remove.txt"
    foreign.write_text("keep me")
    with pytest.raises(ValueError), current.transaction() as (work, launcher):
        current.apply(work, launcher)
    assert foreign.read_text() == "keep me"
    foreign.unlink()
    with current.transaction() as (work, launcher):
        current.apply(work, launcher)
    assert not current.inspect()
    assert list(root.iterdir()) == [other] and other.read_text() == "keep"


def test_existing_directory_is_not_replaced(tmp_path):
    other = app(tmp_path, "existing data")
    current = install.Installation("linux", "arm64", tmp_path)
    with pytest.raises(ValueError, match="未覆盖"):
        current.inspect()
    assert (other / release.NAME).read_text() == "existing data"


def test_source_build_fails_cleanly_when_dependency_runner_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(install.shutil, "which", lambda value: None)
    with pytest.raises(RuntimeError, match="uv"):
        install.build_source(tmp_path, "linux")
    assert not (tmp_path / release.NAME).exists()


def test_untrusted_desktop_entry_is_preserved(tmp_path, monkeypatch):
    current = install.Installation("linux", "arm64", tmp_path)
    monkeypatch.setattr(install, "verify", lambda bundle, system: None)
    with current.transaction() as (work, launcher):
        current.apply(work, launcher, app(work), "package")
    current.entry.write_text("modified by user")
    with pytest.raises(ValueError, match="入口"):
        current.inspect()
    assert current.entry.read_text() == "modified by user"


def test_automatic_install_and_damaged_upgrade(tmp_path, monkeypatch):
    archive = release.archive(app(tmp_path / "fixture"), "linux", "arm64", tmp_path / "release")
    root = tmp_path / "临时应用"
    args = ["--prefix", str(root)]
    starts, requests = [], []

    def mirror(url, out, limit):
        assert url == "https://github.com/owner/desk_rat/releases/latest/download/" + out.name
        requests.append(out.name)
        shutil.copy2(archive.parent / out.name, out)

    monkeypatch.setattr(install, "target", lambda: ("linux", "arm64"))
    monkeypatch.setattr(install, "origin", lambda: "owner/desk_rat")
    monkeypatch.setattr(payload, "download", mirror)
    monkeypatch.setattr(install, "verify", lambda bundle, system: None)
    monkeypatch.setattr(install.Installation, "start", lambda self: starts.append(self.app))

    assert install.main(args) == 0
    current = install.Installation("linux", "arm64", root)
    original = current.inspect()
    assert original["method"] == "package" and current.entry.exists()
    assert requests == [archive.name, archive.name + ".sha256"]
    assert starts == [current.app]
    archive.write_bytes(b"incomplete download")
    with pytest.raises(ValueError, match="SHA-256"):
        install.main(args)
    assert current.inspect() == original and starts == [current.app]
    assert install.main(["status", *args]) == 0
    assert install.main(["uninstall", *args]) == 0
    assert not list(root.iterdir())


def test_installer_can_report_to_non_chinese_windows_pipes(tmp_path):
    import subprocess
    import sys

    result = subprocess.run(
        [sys.executable, "-B", install.__file__, "status", "--prefix", str(tmp_path)],
        capture_output=True,
        env=dict(os.environ, PYTHONIOENCODING="cp1252"),
        check=False,
    )
    assert result.returncode == 1 and b"Traceback" not in result.stderr
    assert "未找到受管安装" in result.stdout.decode("utf-8")
    assert not list(tmp_path.iterdir())


def test_failed_shortcut_creation_restores_prior_install(tmp_path, monkeypatch):
    current = install.Installation("linux", "arm64", tmp_path / "apps")
    monkeypatch.setattr(install, "verify", lambda bundle, system: None)
    with current.transaction() as (work, launcher):
        current.apply(work, launcher, app(work, "original"), "package")
    before = current.inspect()
    original_link = current.entry.read_bytes()

    def unavailable(path, installed, system):
        assert (installed / release.NAME).read_text() == "candidate"
        path.write_bytes(b"partial shortcut")
        raise OSError("shell unavailable")

    monkeypatch.setattr(install, "shortcut", unavailable)
    with pytest.raises(OSError, match="shell unavailable"), current.transaction() as (work, launcher):
        current.apply(work, launcher, app(work, "candidate"), "source")
    assert current.inspect() == before and current.entry.read_bytes() == original_link
    assert (current.app / release.NAME).read_text() == "original"
    assert set(current.base.iterdir()) == {current.marker, current.app, current.entry}


@pytest.mark.skipif(os.name != "nt", reason="requires the Windows Shell Link API")
def test_native_shortcut_uses_the_supplied_unicode_program_path(tmp_path):
    import sys

    directory = tmp_path / "桌宠 安装"
    directory.mkdir()
    program = directory / "Hard-working Hamster.exe"
    shutil.copy2(sys.executable, program)
    link = tmp_path / "Hard-working Hamster.lnk"
    install.windows_shortcut(link, program)
    raw = link.read_bytes()
    assert raw[:4] == b"L\x00\x00\x00"
    assert str(program).encode("utf-16-le") in raw


def managed_legacy(current):
    receipt = dict(
        id=release.APP_ID,
        platform=current.system,
        arch=current.arch,
        version="0.1.0",
        method="package",
        shortcut=None,
    )
    folder, entry = current.paths(receipt)
    assert folder.name == ("Desk Rat.app" if current.system == "macos" else "Desk Rat")
    binary = folder / release.executable(current.system, release.LEGACY_NAME)
    binary.parent.mkdir(parents=True)
    binary.write_bytes(b"original")
    receipt["tree"] = install.fingerprint(folder)
    if entry:
        entry.write_bytes(b"legacy shortcut")
        receipt["shortcut"] = release.sha256(entry)
    current.marker.write_text(json.dumps(receipt))
    return folder, entry, receipt


def candidate(current, work):
    bundle = work / current.app.name
    exe = bundle / release.executable(current.system)
    exe.parent.mkdir(parents=True)
    exe.write_bytes(b"replacement")
    return bundle


@pytest.mark.parametrize("system", ["macos", "windows", "linux"])
def test_rename_upgrades_only_receipted_app_and_link(system, tmp_path, monkeypatch, capsys):
    current = install.Installation(system, "x86_64", tmp_path)
    old, old_entry, before = managed_legacy(current)
    assert current.inspect() == before
    monkeypatch.setattr(install, "target", lambda: (system, "x86_64"))
    monkeypatch.setattr(install, "verify", lambda bundle, system: None)
    monkeypatch.setattr(install, "windows_shortcut", lambda link, exe: link.write_bytes(str(exe).encode()))
    assert install.main(["status", "--prefix", str(tmp_path)]) == 0
    assert "Desk Rat 0.1.0" in capsys.readouterr().out
    with current.transaction() as (work, launcher):
        current.apply(work, launcher, candidate(current, work), "source")
    assert not old.exists() and current.inspect()["name"] == "Hard-working Hamster"
    assert (current.app / release.executable(system)).read_bytes() == b"replacement"
    if current.entry:
        assert b"Hard-working Hamster" in current.entry.read_bytes()
        if system == "windows":
            assert current.entry.name == "Hard-working Hamster.lnk" and not old_entry.exists()
        else:
            assert current.entry == old_entry
    assert install.main(["uninstall", "--prefix", str(tmp_path)]) == 0
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("system", ["macos", "windows", "linux"])
def test_failed_upgrade_restores_original_names_contents_and_receipt(system, tmp_path, monkeypatch):
    current = install.Installation(system, "x86_64", tmp_path)
    old, old_entry, before = managed_legacy(current)
    saved = current.marker.read_bytes()

    def fail_after_swap(bundle, system):
        if bundle == current.app:
            assert not old.exists()
            assert current.inspect()["name"] == release.NAME
            raise RuntimeError("bad replacement")

    monkeypatch.setattr(install, "verify", fail_after_swap)
    monkeypatch.setattr(install, "windows_shortcut", lambda link, exe: link.write_bytes(str(exe).encode()))
    with pytest.raises(RuntimeError, match="bad replacement"), current.transaction() as (work, launcher):
        current.apply(work, launcher, candidate(current, work), "package")
    assert not current.app.exists() and current.inspect() == before and old.exists()
    assert current.marker.read_bytes() == saved
    if old_entry:
        assert old_entry.read_bytes() == b"legacy shortcut"
        if old_entry != current.entry:
            assert not current.entry.exists()


@pytest.mark.parametrize(
    "change", ["new-app", "new-link", "changed-app", "changed-link", "missing-link", "unsafe-name"]
)
def test_rename_conflicts_leave_files_untouched(change, tmp_path, monkeypatch):
    current = install.Installation("windows", "x86_64", tmp_path)
    old, link, before = managed_legacy(current)
    if change == "new-app":
        current.app.write_bytes(b"personal")
    elif change == "new-link":
        current.entry.write_bytes(b"personal")
    elif change == "changed-app":
        (old / "my notes").write_bytes(b"personal")
    elif change == "changed-link":
        link.write_bytes(b"personal")
    elif change == "missing-link":
        link.unlink()
    else:
        current.marker.write_text(json.dumps(dict(before, name="../other")))
    saved = install.fingerprint(tmp_path)
    monkeypatch.setattr(install, "verify", lambda *args: pytest.fail("unexpected verification"))
    with pytest.raises(ValueError), current.transaction() as (work, launcher):
        current.apply(work, launcher, candidate(current, work), "package")
    assert install.fingerprint(tmp_path) == saved


def test_unmanaged_old_directory_survives_new_install_and_uninstall(tmp_path, monkeypatch):
    current = install.Installation("macos", "arm64", tmp_path)
    old = tmp_path / "Desk Rat.app"
    old.mkdir()
    (old / "mine").write_text("keep this")
    monkeypatch.setattr(install, "verify", lambda bundle, system: None)
    with current.transaction() as (work, launcher):
        current.apply(work, launcher, candidate(current, work), "package")
    with current.transaction() as (work, launcher):
        current.apply(work, launcher)
    assert (old / "mine").read_text() == "keep this"
    assert list(tmp_path.iterdir()) == [old]

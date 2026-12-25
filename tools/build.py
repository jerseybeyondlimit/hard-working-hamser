"""Build a native one-folder app and a ready-to-use release archive on this machine."""

import argparse
import os
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from release import (
    APP_ID,
    DIST,
    NAME,
    ROOT,
    VERSION,
    add_notices,
    archive,
    configure_console,
    executable,
    folder,
    target,
)


def mac_info(bundle, identity=None):
    plist = bundle / "Contents" / "Info.plist"
    info = plistlib.loads(plist.read_bytes())
    info.update(
        CFBundleName=NAME,
        CFBundleDisplayName=NAME,
        CFBundleIdentifier=APP_ID,
        CFBundleShortVersionString=VERSION,
        CFBundleVersion=VERSION,
        LSUIElement=True,
        NSHighResolutionCapable=True,
        NSPrincipalClass="NSApplication",
        NSInputMonitoringUsageDescription="小鼠会跟着键鼠动作工作。仅在本机显示动画，不保存或发送输入内容。",
    )
    plist.write_bytes(plistlib.dumps(info))
    # Preserve the explicitly selected identity on the final signature as well
    # as on PyInstaller's nested binaries. Never fall back if signing fails.
    signing = ["/usr/bin/codesign", "--force", "--sign", identity or "-"]
    signing += ["--options", "runtime"] if identity else ["--timestamp=none"]
    subprocess.run([*signing, str(bundle)], check=True)
    subprocess.run(["/usr/bin/codesign", "--verify", "--strict", "--deep", str(bundle)], check=True)


def build(mac_identity=None):
    os_name, arch = target()
    if mac_identity is not None and (
        os_name != "macos" or not mac_identity.strip() or mac_identity.strip() == "-"
    ):
        raise ValueError("请在 macOS 上指定有效的 Apple 签名身份。")
    work = ROOT / "build"
    work.mkdir(exist_ok=True)
    DIST.mkdir(exist_ok=True)
    icon = (
        ROOT
        / "assets"
        / ("hard-working-hamster.icns" if os_name == "macos" else "hard-working-hamster.ico")
    )
    with TemporaryDirectory(dir=work, prefix="freeze-") as d:
        temp = Path(d)
        env = dict(
            os.environ,
            PYINSTALLER_CONFIG_DIR=str(work / "pyinstaller-cache"),
            PYTHONDONTWRITEBYTECODE="1",
            PYTHONNOUSERSITE="1",
        )
        args = [
            sys.executable,
            "-m",
            "PyInstaller",
            "--noconfirm",
            "--onedir",
            "--windowed",
            "--noupx",
            "--log-level",
            "WARN",
            "--name",
            NAME,
            "--paths",
            str(ROOT / "src"),
            "--distpath",
            str(temp / "dist"),
            "--workpath",
            str(temp / "build"),
            "--specpath",
            str(temp),
            "--exclude-module",
            "pytest",
            "--exclude-module",
            "PIL",
            "--exclude-module",
            "tkinter",
            "--exclude-module",
            "PySide6.QtQml",
            "--exclude-module",
            "PySide6.QtQuick",
        ]
        if os_name != "linux":
            args.extend(["--icon", str(icon)])
        if os_name == "macos":
            if mac_identity:
                args.extend(["--codesign-identity", mac_identity])
            args.extend(
                [
                    "--osx-bundle-identifier",
                    APP_ID,
                    "--hidden-import",
                    "Quartz.CoreGraphics",
                    "--hidden-import",
                    "CoreFoundation",
                    "--hidden-import",
                    "Foundation",
                    "--hidden-import",
                    "AppKit",
                ]
            )
        if os_name == "linux":
            args.extend(["--collect-submodules", "Xlib", "--hidden-import", "PySide6.QtDBus"])
        subprocess.run([*args, str(ROOT / "packaging" / "launcher.py")], cwd=ROOT, env=env, check=True)
        bundle = temp / "dist" / folder(os_name)
        add_notices(bundle, os_name)
        if os_name == "macos":
            mac_info(bundle, mac_identity)
        app = bundle / executable(os_name)
        subprocess.run(
            [str(app), "--self-test"],
            cwd=temp,
            check=True,
            timeout=65,
            env=dict(env, QT_QPA_PLATFORM="offscreen"),
        )
        print("Packaged application self-test passed.", flush=True)
        package = archive(bundle, os_name, arch)
        dest = DIST / bundle.name
        if dest.exists() or dest.is_symlink():
            # Only rotate output previously produced by this project.
            owned = (
                (dest / "Contents/Resources" if os_name == "macos" else dest) / "licenses" / "README.txt"
            )
            if (
                dest.is_symlink()
                or not owned.is_file()
                or not owned.read_bytes().startswith(b"Hard-working Hamster uses")
            ):
                raise RuntimeError(f"Refusing to replace unrelated directory {dest}")
            dest.rename(temp / "previous")
        try:
            shutil.move(str(bundle), str(dest))
        except OSError:
            if (temp / "previous").exists() and not dest.exists():
                (temp / "previous").rename(dest)
            raise
        return package


if __name__ == "__main__":
    configure_console()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mac-identity", help="macOS 本机签名身份，更新时使用同一身份")
    build(parser.parse_args().mac_identity)

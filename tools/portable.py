"""Assemble an x64 portable edition from a matching CPython 3.12 runtime and locked wheels.

This companion to build.py is for hosts that cannot natively run the target PyInstaller.
Never use the host's Python or site-packages for the target payload.
"""

import argparse
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from release import NAME, ROOT, VERSION, add_notices, archive, configure_console, executable, folder

EXCLUDE = shutil.ignore_patterns(
    "site-packages",
    "__pycache__",
    "*.pyc",
    "*.pyo",
    "*.a",
    "*.lib",
    "*.pdb",
    "*.h",
    "*.pyi",
    "tcl*.dll",
    "tk*.dll",
    "_tkinter.*",
    "tkinter",
    "idlelib",
    "turtledemo",
    "lib2to3",
    "include",
    "test",
    "tests",
    "_test*",
    "*_test.*",
    "ensurepip",
    "config-3.12-*",
    "venv",
)
MODULES = ("QtCore", "QtGui", "QtWidgets", "QtDBus")
LINUX_LIBS = (
    "Core",
    "Gui",
    "Widgets",
    "DBus",
    "XcbQpa",
    "WaylandClient",
    "Network",
    "OpenGL",
    "Svg",
)


def copy_selected(src, dst, patterns):
    dst.mkdir(parents=True, exist_ok=True)
    for pattern in patterns:
        for f in src.glob(pattern):
            if f.is_file():
                shutil.copy2(f, dst / f.name)


def libs(packages, site, os_name):
    site.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / "src" / "desk_rat", site / "desk_rat", ignore=EXCLUDE)
    shutil.copytree(packages / "shiboken6", site / "shiboken6", ignore=EXCLUDE)
    qt = packages / "PySide6"
    out = site / "PySide6"
    copy_selected(qt, out, ("*.py",))
    if os_name == "linux":
        shutil.copytree(packages / "Xlib", site / "Xlib", ignore=EXCLUDE)
        shutil.copy2(packages / "six.py", site)
        copy_selected(qt, out, ["libpyside6.abi3.so.*", *(f"{name}.abi3.so" for name in MODULES)])
        qt, out = qt / "Qt", out / "Qt"
        copy_selected(qt / "lib", out / "lib", ["libicu*.so.*", *(f"libQt6{k}.so.6" for k in LINUX_LIBS)])
        plugins = [
            "wayland-shell-integration",
            "wayland-decoration-client",
            "wayland-graphics-integration-client",
            "platforminputcontexts",
            "xcbglintegrations",
            "iconengines",
        ]
        platforms = ["libqxcb.so", "libqwayland.so", "libqoffscreen.so", "libqminimal.so"]
    else:
        copy_selected(
            qt,
            out,
            [
                "pyside6.abi3.dll",
                "*140*.dll",
                "msvcp*.dll",
                *(f"{m}.pyd" for m in MODULES if m != "QtDBus"),
                *(f"Qt6{k}.dll" for k in ("Core", "Gui", "Widgets", "Svg", "Network", "OpenGL")),
            ],
        )
        plugins = ["styles", "iconengines"]
        platforms = ["qwindows.dll", "qoffscreen.dll", "qminimal.dll"]
    for plug in plugins:
        shutil.copytree(qt / "plugins" / plug, out / "plugins" / plug, ignore=EXCLUDE)
    copy_selected(
        qt / "plugins" / "imageformats",
        out / "plugins" / "imageformats",
        ("*qico.*", "*qsvg.*", "*qjpeg.*"),
    )
    copy_selected(qt / "plugins" / "platforms", out / "plugins" / "platforms", platforms)
    for name in platforms:
        if not (out / "plugins" / "platforms" / name).is_file():
            raise FileNotFoundError(name)
    copy_selected(qt / "translations", out / "translations", ["qtbase_zh_CN.qm", "qtbase_en.qm"])


def linux_bundle(bundle, runtime, packages):
    target = bundle / "runtime"
    copy_selected(runtime / "bin", target / "bin", ["python3.12"])
    copy_selected(runtime / "lib", target / "lib", ["libpython3.so", "libpython3.12.so*"])
    dest = target / "lib" / "python3.12"
    shutil.copytree(runtime / "lib" / "python3.12", dest, ignore=EXCLUDE)
    libs(packages, dest / "site-packages", "linux")
    launcher = bundle / executable("linux")
    launcher.write_text(
        '#!/bin/sh\nset -eu\nhere=$(CDPATH= cd -P -- "$(dirname -- "$0")" && pwd)\n'
        'exec "$here/runtime/bin/python3.12" -I -B -m desk_rat "$@"\n',
        encoding="ascii",
    )
    launcher.chmod(0o755)


def windows_bundle(bundle, runtime, packages, zig):
    copy_selected(runtime, bundle, ["python3.dll", "python312.dll", "vcruntime*.dll", "LICENSE.txt"])
    shutil.copytree(runtime / "DLLs", bundle / "DLLs", ignore=EXCLUDE)
    shutil.copytree(runtime / "Lib", bundle / "Lib", ignore=EXCLUDE)
    libs(packages, bundle / "Lib" / "site-packages", "windows")
    (bundle / "python312._pth").write_bytes(b"Lib\r\nDLLs\r\nLib\\site-packages\r\n")
    source = ROOT / "packaging" / "windows"
    temp = bundle.parent
    for f in ("app.manifest", "entry.c"):
        shutil.copy2(source / f, temp / f)
    resources = (source / "entry.rc").read_text(encoding="ascii")
    resources = resources.replace("@APP_NAME@", NAME).replace("@VERSION@", VERSION)
    resources = resources.replace("@FILE_VERSION@", VERSION.replace(".", ",") + ",0")
    (temp / "entry.rc").write_text(resources, encoding="ascii")
    shutil.copy2(ROOT / "assets" / "hard-working-hamster.ico", temp)
    env = dict(
        os.environ,
        ZIG_LOCAL_CACHE_DIR=str(ROOT / "build" / "zig-local"),
        ZIG_GLOBAL_CACHE_DIR=str(ROOT / "build" / "zig-global"),
    )
    rc = shutil.which("llvm-rc")
    compiler = [rc, "/no-preprocess"] if rc else [zig, "rc"]
    subprocess.run([*compiler, "/fo", "entry.res", "entry.rc"], cwd=temp, env=env, check=True)
    subprocess.run(
        [
            zig,
            "cc",
            "-target",
            "x86_64-windows-gnu",
            "-municode",
            "-Wl,--subsystem,windows",
            "-Os",
            "-s",
            "entry.c",
            "entry.res",
            str(runtime / "libs" / "python312.lib"),
            "-lshell32",
            "-o",
            str(bundle / executable("windows")),
        ],
        cwd=temp,
        env=env,
        check=True,
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("system", choices=("linux", "windows"))
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--packages", type=Path, required=True)
    parser.add_argument("--zig", default="zig")
    args = parser.parse_args()
    build = ROOT / "build"
    build.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=build, prefix="portable-") as tmp:
        bundle = Path(tmp) / folder(args.system)
        bundle.mkdir()
        runtime = args.runtime.resolve(strict=True)
        packages = args.packages.resolve(strict=True)
        if args.system == "linux":
            linux_bundle(bundle, runtime, packages)
        else:
            zig = shutil.which(args.zig)
            if not zig:
                raise ValueError("Windows portable builds require Zig 0.14.1")
            windows_bundle(bundle, runtime, packages, str(Path(zig).resolve()))
        add_notices(bundle, args.system)
        archive(bundle, args.system, "x86_64")


if __name__ == "__main__":
    configure_console()
    main()

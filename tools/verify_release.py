"""Verify local release checksums, directory layout, binary architecture, and the host executable."""

import argparse
import plistlib
import struct
from pathlib import Path
from tempfile import TemporaryDirectory

from install import verify
from payload import checksum, unpack
from release import APP_ID, DIST, NAME, ROOT, VERSION, asset, configure_console, executable, target

MATRIX = (
    ("macos", "arm64"),
    ("macos", "x86_64"),
    ("windows", "x86_64"),
    ("linux", "x86_64"),
    ("linux", "arm64"),
)


def require(test, detail):
    if not test:
        raise ValueError(f"Release verification failed  {detail}")


def header(path):
    with path.open("rb") as f:
        return f.read(4096)


def check_portable_sources(bundle, system, arch):
    binary = bundle / executable(system)
    raw = header(binary)
    if system == "macos":
        info = plistlib.loads((bundle / "Contents/Info.plist").read_bytes())
        for key in ("CFBundleExecutable", "CFBundleName", "CFBundleDisplayName"):
            require(info.get(key) == NAME, key)
        require(info.get("CFBundleIdentifier") == APP_ID, "application identifier")
        require(info.get("CFBundleShortVersionString") == VERSION, "release version")
        require(raw[:4] == b"\xcf\xfa\xed\xfe", binary)
        require(
            struct.unpack_from("<I", raw, 4)[0] == {"arm64": 0x100000C, "x86_64": 0x1000007}[arch], arch
        )
        return
    if system == "linux":
        if raw.startswith(b"#!"):
            raw = header(bundle / "runtime/bin/python3.12")
        require(
            raw[:5] == b"\x7fELF\x02"
            and struct.unpack_from("<H", raw, 18)[0] == {"arm64": 183, "x86_64": 62}[arch],
            binary,
        )
        require(any(bundle.rglob("libqxcb.so")) and any(bundle.rglob("libqwayland.so")), "Qt xcb / Wayland")
        site = bundle / "runtime/lib/python3.12/site-packages"
    elif system == "windows":
        for path in bundle.rglob("*"):
            if path.suffix.lower() not in {".exe", ".pyd", ".dll"}:
                continue
            buf = header(path)
            pe = struct.unpack_from("<I", buf, 60)[0]
            require(buf[:2] == b"MZ" and buf[pe : pe + 4] == b"PE\0\0", path)
            require(struct.unpack_from("<H", buf, pe + 4)[0] == 0x8664, path)
            if path == binary:
                require(struct.unpack_from("<H", buf, pe + 24 + 68)[0] == 2, "Windows GUI subsystem")
        require(any(bundle.rglob("qwindows.dll")), "Qt Windows")
        site = bundle / "Lib/site-packages"
    if site.is_dir():
        for source in (ROOT / "src/desk_rat").rglob("*.py"):
            expected = site / source.relative_to(ROOT / "src")
            require(expected.read_bytes() == source.read_bytes(), f"outdated file {expected}")


def run(base, all_targets):
    host = target()
    count = 0
    for system, arch in MATRIX:
        file = base / asset(system, arch)
        if not file.exists() and not all_targets:
            continue
        digest = checksum(file)
        with TemporaryDirectory() as temp:
            bundle = unpack(file, Path(temp).resolve() / "unpacked", system)
            check_portable_sources(bundle, system, arch)
            if host == (system, arch):
                verify(bundle, system)
            require(not any(bundle.rglob("preferences.json")), "preferences in build")
            require(not any(bundle.rglob("*.log")), "log files in build")
        print(f"OK  {digest[:12]}  {file.name}")
        count += 1
    require(count, "no packages found")


if __name__ == "__main__":
    configure_console()
    parser = argparse.ArgumentParser()
    parser.add_argument("--all", action="store_true", help="require all five release targets")
    parser.add_argument("--dir", type=Path, default=DIST)
    args = parser.parse_args()
    run(args.dir, args.all)

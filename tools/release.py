"""Release naming and packaging shared by native and portable builds. Standard library only."""

import hashlib
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
# Keep the release installer compatible with the system Python 3.9 on older Macs.
VERSION = re.search(
    r'(?m)^version\s*=\s*"([0-9.]+)"', (ROOT / "pyproject.toml").read_text(encoding="utf-8")
)[1]
APP_ID = "io.deskrat.desktop"
NAME = "Hard-working Hamster"
LEGACY_NAME = "Desk Rat"
ASSET_PREFIX = NAME.replace(" ", "-")
SYSTEMS = {"darwin": "macos", "win32": "windows", "linux": "linux"}
ARCHES = {"arm64": "arm64", "aarch64": "arm64", "amd64": "x86_64", "x86_64": "x86_64", "x64": "x86_64"}


def configure_console():
    """Windows pipes may default to cp1252 even when the terminal supports Chinese."""
    for stream in (sys.stdout, sys.stderr):
        encoding = getattr(stream, "encoding", None)
        if encoding and hasattr(stream, "reconfigure") and encoding.lower() not in {"utf-8", "utf8"}:
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")


def target(system=None, machine=None):
    try:
        return SYSTEMS[system or sys.platform], ARCHES[(machine or platform.machine()).lower()]
    except KeyError as e:
        raise ValueError(f"尚不支持的系统或架构 {e.args[0]}") from e


def folder(os_name, name=NAME):
    return name + (".app" if os_name == "macos" else "")


def executable(os_name, name=NAME):
    if os_name == "macos":
        return Path("Contents", "MacOS", name)
    return Path(name + (".exe" if os_name == "windows" else ""))


def asset(os_name, arch, version=VERSION):
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+){2}", version):
        raise ValueError("Unsupported version")
    ext = "tar.gz" if os_name == "linux" else "zip"
    return f"{ASSET_PREFIX}-{version}-{os_name}-{arch}.{ext}"


def sha256(path):
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
        return digest.hexdigest()


def write_sums(dest=DIST):
    lines = []
    for file in sorted(dest.glob(f"{ASSET_PREFIX}-{VERSION}-*")):
        if file.name.endswith((".zip", ".tar.gz")) and ".partial" not in file.name and file.is_file():
            line = f"{sha256(file)}  {file.name}\n"
            file.with_name(file.name + ".sha256").write_bytes(line.encode("ascii"))
            lines.append(line)
    (dest / "SHA256SUMS").write_bytes("".join(lines).encode("ascii"))


def add_notices(bundle, os_name):
    root = bundle / "Contents" / "Resources" if os_name == "macos" else bundle
    shutil.copytree(ROOT / "packaging" / "licenses", root / "licenses", dirs_exist_ok=True)
    if os_name != "macos":
        shutil.copy2(ROOT / "assets" / "hard-working-hamster.png", root / "hard-working-hamster.png")
    if os_name == "windows":
        shutil.copy2(ROOT / "assets" / "hard-working-hamster.ico", root / "hard-working-hamster.ico")


def archive(bundle, os_name, arch, output=DIST):
    """Keep relative symlinks and executable bits. Only the app folder goes into an asset."""
    source = bundle.resolve()
    if source.name != folder(os_name) or not (source / executable(os_name)).is_file():
        raise ValueError(f"Unexpected build layout {source}")
    for f in source.rglob("*"):
        if f.is_symlink() and (
            f.readlink().is_absolute() or not f.resolve(strict=True).is_relative_to(source)
        ):
            raise ValueError(f"Bundle has a non-portable link: {f}")
    output.mkdir(parents=True, exist_ok=True)
    package = output / asset(os_name, arch)
    tmp = package.with_name(package.stem + ".partial" + package.suffix)
    if os_name == "macos":
        subprocess.run(
            [
                "/usr/bin/ditto",
                "-c",
                "-k",
                "--keepParent",
                "--norsrc",
                "--noextattr",
                str(source),
                str(tmp),
            ],
            check=True,
        )
    elif os_name == "linux":

        def clean(info):
            info.uid = info.gid = 0
            info.uname = info.gname = ""
            return info

        with tarfile.open(tmp, "w:gz", compresslevel=6) as writer:
            writer.add(source, arcname=source.name, filter=clean)
    elif os_name == "windows":
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as writer:
            for f in sorted(source.rglob("*")):
                if f.is_file():
                    writer.write(f, f.relative_to(source.parent).as_posix())
    else:
        raise ValueError(os_name)
    tmp.replace(package)
    write_sums(output)
    print(f"Created {package} ({package.stat().st_size / 1024 / 1024:.1f} MiB)")
    return package

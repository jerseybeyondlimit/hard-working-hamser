"""Acquire and validate Hard-working Hamster release assets. No credentials, shell downloads or executable archive paths."""

import os
import re
import shutil
import stat
import subprocess
import tarfile
import urllib.error
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath

from release import ROOT, asset, executable, folder, sha256

LIMIT = 384 * 1024 * 1024
UNPACKED_LIMIT = 1200 * 1024 * 1024


def repository(value):
    """Accept GitHub web/clone URLs and OWNER/REPO. Never reuse credentials or a custom download host."""
    value = value.strip().rstrip("/")
    for start in ("https://github.com/", "git@github.com:", "ssh://git@github.com/"):
        if value.startswith(start):
            value = value[len(start) :]
            break
    value = value.removesuffix(".git")
    if (
        not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}", value)
        or ".." in value
        or value.endswith("/.")
    ):
        raise ValueError("仓库应为 OWNER/REPO 或 github.com 上的仓库链接。")
    return value


def origin():
    if not (ROOT / ".git").exists() or not shutil.which("git"):
        return None
    result = subprocess.run(
        ["git", "-C", str(ROOT), "remote", "get-url", "origin"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        timeout=10,
    )
    try:
        return repository(result.stdout) if result.returncode == 0 else None
    except ValueError:
        return None


class SecureRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.startswith("https://"):
            raise ValueError("安装包下载被重定向到非 HTTPS 地址。")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url, dest, limit):
    req = urllib.request.Request(url, headers={"User-Agent": "Desk-Rat-Installer"})
    opener = urllib.request.build_opener(SecureRedirect())
    total = 0
    with opener.open(req, timeout=45) as response, dest.open("xb") as out:
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > limit:
                raise ValueError("下载文件大小超出限制。")
            out.write(chunk)


def remote_asset(repo, os_name, arch, tmp):
    """A missing archive allows source fallback. Missing or incorrect sums never do."""
    repo = repository(repo)
    name = asset(os_name, arch)
    base = f"https://github.com/{repo}/releases/latest/download/"
    archive = tmp / name
    try:
        download(base + name, archive, LIMIT)
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return None
        raise
    try:
        download(base + name + ".sha256", tmp / (name + ".sha256"), 65536)
    except urllib.error.HTTPError as exc:
        if exc.code != 404:
            raise
        download(base + "SHA256SUMS", tmp / "SHA256SUMS", 65536)
    return archive


def checksum(archive):
    if not archive.is_file() or archive.is_symlink() or not 0 < archive.stat().st_size <= LIMIT:
        raise ValueError(f"安装包不存在、过大或无效 {archive}")
    sums = [archive.with_name(archive.name + ".sha256"), archive.with_name("SHA256SUMS")]
    matched = []
    for path in sums:
        if not path.exists():
            continue
        if not path.is_file() or path.stat().st_size > 65536:
            raise ValueError("SHA-256 校验文件无效。")
        entries = []
        for line in path.read_text(encoding="ascii").splitlines():
            digest, _, name = line.strip().partition(" ")
            if name.lstrip().lstrip("*") == archive.name:
                entries.append(digest.lower())
        if not entries and path.name == "SHA256SUMS" and matched:
            continue
        if len(entries) != 1 or not re.fullmatch(r"[a-f0-9]{64}", entries[0]):
            raise ValueError("SHA-256 校验文件没有唯一的匹配项。")
        matched.extend(entries)
    if not matched or len(set(matched)) != 1 or sha256(archive) != matched[0]:
        raise ValueError("SHA-256 校验失败或缺少校验文件。安装已停止。")
    return matched[0]


def member_path(dest, root_name, name):
    parts = PurePosixPath(name).parts
    if (
        not parts
        or parts[0] != root_name
        or ".." in parts
        or "\\" in name
        or ":" in name
        or any(ord(ch) < 32 for ch in name)
        or any(p.endswith((" ", ".")) for p in parts)
    ):
        raise ValueError("安装包中存在非法路径。")
    if any(
        part.split(".")[0].upper()
        in {
            "CON",
            "PRN",
            "AUX",
            "NUL",
            *(f"COM{i}" for i in range(1, 10)),
            *(f"LPT{i}" for i in range(1, 10)),
        }
        for part in parts
    ):
        raise ValueError("安装包中存在设备路径。")
    return dest.joinpath(*parts)


def unpack(archive, dest, os_name):
    """Extract regular files first, then validate in-bundle symlinks. Never follow an archive link on write."""
    dest.mkdir(mode=0o700)
    bundle = dest / folder(os_name)
    links = []
    total = count = 0

    def entry(name, size, mode, kind, reader=None, link=None):
        nonlocal total, count
        count += 1
        total += size
        if count > 25000 or size < 0 or total > UNPACKED_LIMIT:
            raise ValueError("安装包内文件过多或体积过大。")
        out = member_path(dest, bundle.name, name)
        if kind == "dir":
            out.mkdir(mode=0o755, exist_ok=True, parents=True)
            return
        out.parent.mkdir(mode=0o755, exist_ok=True, parents=True)
        if kind == "link":
            if os_name == "windows" or size > 4096:
                raise ValueError("安装包中的符号链接无效。")
            if link is None:
                with reader() as fp:
                    link = fp.read(4097).decode("utf-8")
            if not link or link.startswith("/") or "\\" in link or ":" in link or "\x00" in link:
                raise ValueError("符号链接指向了非法路径。")
            links.append((out, link))
            return
        if kind != "file":
            raise ValueError("安装包不能包含设备、硬链接或特殊文件。")
        with reader() as src, out.open("xb") as dst:
            shutil.copyfileobj(src, dst, 1024 * 1024)
        if out.stat().st_size != size:
            raise ValueError("安装包文件被截断。")
        out.chmod(0o755 if mode & 0o111 else 0o644)

    if os_name == "linux":
        with tarfile.open(archive, "r:gz") as tf:
            for m in tf:
                kind = "dir" if m.isdir() else "file" if m.isreg() else "link" if m.issym() else "other"
                entry(m.name, m.size, m.mode, kind, lambda item=m: tf.extractfile(item), m.linkname)
    else:
        with zipfile.ZipFile(archive) as z:
            for m in z.infolist():
                mode = m.external_attr >> 16
                kind = "dir" if m.is_dir() else "link" if stat.S_ISLNK(mode) else "file"
                if stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFLNK, stat.S_IFDIR):
                    raise ValueError("安装包包含不支持的文件类型。")
                entry(m.filename, m.file_size, mode, kind, lambda item=m: z.open(item))
    if not bundle.is_dir() or bundle.is_symlink():
        raise ValueError("安装包根目录无效。")
    real = bundle.resolve()
    for out, link in links:
        # At this point all real directories already exist, so a link cannot become a parent.
        if out == bundle or not Path(os.path.abspath(out.parent / link)).is_relative_to(real):
            raise ValueError("安装包中的符号链接越界。")
        out.symlink_to(link)
    for out, _ in links:
        if not out.resolve(strict=True).is_relative_to(real):
            raise ValueError("安装包包含越界的嵌套链接。")
    binary = bundle / executable(os_name)
    if not binary.is_file() or binary.is_symlink():
        raise ValueError("找不到应用入口。")
    return bundle


def extract_verified(archive, work, os_name, arch):
    if archive.name != asset(os_name, arch):
        raise ValueError(f"当前平台需要 {asset(os_name, arch)}")
    # Check a private copy, so a concurrent edit to a local download cannot change what gets extracted.
    digest = checksum(archive)
    private = work / "checked"
    private.mkdir(mode=0o700)
    package = private / archive.name
    shutil.copyfile(archive, package)
    if sha256(package) != digest:
        raise ValueError("安装包在复制期间发生了变化。")
    print(f"SHA-256 通过  {archive.name}")
    return unpack(package, work / "payload", os_name)

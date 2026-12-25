"""Current-user installation of verified releases or self-contained local source builds.

Runs on Python 3.9+ with the standard library. The app itself is isolated and uses 3.12+.
"""

import argparse
import hashlib
import json
import os
import plistlib
import shutil
import subprocess
import sys
import tarfile
import zipfile
from contextlib import ExitStack, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from payload import extract_verified, origin, remote_asset, repository
from release import (
    APP_ID,
    LEGACY_NAME,
    NAME,
    ROOT,
    VERSION,
    asset,
    configure_console,
    executable,
    folder,
    sha256,
    target,
)


def default_prefix(system):
    if system == "macos":
        return Path.home() / "Applications"
    if system == "windows":
        return Path(os.environ["LOCALAPPDATA"]) / "Programs"
    return Path.home() / ".local" / "opt"


def entry_path(system, prefix, custom, name=NAME):
    if system == "macos":
        return None
    if system == "windows":
        menu = prefix if custom else Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs"
        return menu / (name + ".lnk")
    data = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return (prefix if custom else data / "applications") / "io.deskrat.DeskRat.desktop"


def build_source(work, system):
    """Do not put a venv, build outputs or caches into the user's checkout."""
    project = work / "source"
    project.mkdir()
    for name in ("src", "assets", "packaging", "tools"):
        shutil.copytree(
            ROOT / name,
            project / name,
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo", ".DS_Store"),
        )
    for name in ("pyproject.toml", "requirements.txt", "README.md"):
        shutil.copy2(ROOT / name, project / name)
    env = work / "venv"
    python = env / ("Scripts/python.exe" if system == "windows" else "bin/python")
    requirements = project / "packaging" / "build.txt"
    deps = ["--only-binary=:all:", "--require-hashes", "-r", str(requirements)]
    runenv = dict(
        os.environ,
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONNOUSERSITE="1",
        PYTHONUTF8="1",
        PIP_DISABLE_PIP_VERSION_CHECK="1",
    )
    for k in ("PYTHONHOME", "PYTHONPATH", "VIRTUAL_ENV", "CONDA_PREFIX"):
        runenv.pop(k, None)

    def run(cmd):
        subprocess.run(cmd, cwd=work, env=runenv, check=True)

    print("在独立环境构建源码，安装依赖时核对锁定的版本和 SHA-256。", flush=True)
    if uv := shutil.which("uv"):
        run([uv, "venv", "--no-project", "--python", "3.12", str(env)])
        run([uv, "pip", "install", "--python", str(python), *deps])
    else:
        host = None
        for name in ("python3.12", "python3.13", "python3.14", sys.executable):
            if (
                shutil.which(name)
                and subprocess.run(
                    [name, "-I", "-c", "import sys; sys.exit(not ((3,12)<=sys.version_info[:2]<(3,15)))"],
                    cwd=work,
                    env=runenv,
                    check=False,
                ).returncode
                == 0
            ):
                host = name
                break
        if not host:
            raise RuntimeError("源码安装需要 uv 或 Python 3.12–3.14 的 venv 和 pip。也可直接选用免编译包。")
        run([host, "-I", "-m", "venv", str(env)])
        run([str(python), "-I", "-m", "pip", "install", *deps])
    run([str(python), "-B", str(project / "tools" / "build.py")])
    return project / "dist" / folder(system)


def prepare(args, work, system, arch):
    if args.source:
        return build_source(work, system), "source"
    package = args.package
    if not package:
        repo = repository(args.repo) if args.repo else origin()
        if repo:
            print(f"正在检查 {repo} 的 {asset(system, arch)}", flush=True)
            package = remote_asset(repo, system, arch, work)
        if package is None and args.release_only:
            raise RuntimeError(f"没有匹配的免编译包 {asset(system, arch)}。请核对仓库与 Release。")
        if package is None:
            print("未找到对应发布包，将从当前源码构建。", flush=True)
            return build_source(work, system), "source"
    return extract_verified(package.expanduser().absolute(), work, system, arch), "package"


def verify(bundle, system):
    name = LEGACY_NAME if bundle.name == folder(system, LEGACY_NAME) else NAME
    binary = bundle / executable(system, name)
    if not binary.is_file() or binary.is_symlink() or not os.access(binary, os.X_OK):
        raise ValueError(f"应用入口无效 {binary}")
    if system == "macos":
        info = plistlib.loads((bundle / "Contents/Info.plist").read_bytes())
        if info.get("CFBundleIdentifier") != APP_ID or info.get("CFBundleExecutable") != name:
            raise ValueError("macOS 应用标识不匹配。")
        subprocess.run(["/usr/bin/codesign", "--verify", "--strict", "--deep", str(bundle)], check=True)
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    for key in ("PYTHONPATH", "PYTHONHOME", "QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH"):
        env.pop(key, None)
    subprocess.run([str(binary), "--self-test"], cwd=bundle, env=env, check=True, timeout=90)
    print("应用自检通过。")


def windows_shortcut(path, exe):
    """Save a Unicode Shell Link using the Windows shell, without invoking a script host."""
    import ctypes as c
    from uuid import UUID

    def guid(value):
        return c.create_string_buffer(UUID(value).bytes_le, 16)

    clsid = guid("00021401-0000-0000-c000-000000000046")  # ShellLink
    iid_link = guid("000214f9-0000-0000-c000-000000000046")  # IShellLinkW
    iid_file = guid("0000010b-0000-0000-c000-000000000046")  # IPersistFile
    ptr, text = c.c_void_p, c.c_wchar_p
    link, persist = ptr(), ptr()
    ole = c.OleDLL("ole32")
    ole.CoInitializeEx.argtypes = [ptr, c.c_ulong]
    ole.CoCreateInstance.argtypes = [ptr, ptr, c.c_ulong, ptr, c.POINTER(ptr)]
    ole.CoUninitialize.argtypes = []
    ole.CoUninitialize.restype = None
    # The slot numbers follow IUnknown, IShellLinkW and IPersistFile in the Windows SDK.
    # ctypes inserts the interface pointer and checks the HRESULT of each COM call.
    query = c.WINFUNCTYPE(c.HRESULT, ptr, c.POINTER(ptr))(0, "QueryInterface")
    release = c.WINFUNCTYPE(c.c_ulong)(2, "Release")
    set_path = c.WINFUNCTYPE(c.HRESULT, text)(20, "SetPath")
    set_directory = c.WINFUNCTYPE(c.HRESULT, text)(9, "SetWorkingDirectory")
    set_icon = c.WINFUNCTYPE(c.HRESULT, text, c.c_int)(17, "SetIconLocation")
    save = c.WINFUNCTYPE(c.HRESULT, text, c.c_int)(6, "Save")

    ole.CoInitializeEx(None, 2)  # COINIT_APARTMENTTHREADED
    try:
        ole.CoCreateInstance(clsid, None, 1, iid_link, c.byref(link))  # CLSCTX_INPROC_SERVER
        set_path(link, str(exe))
        set_directory(link, str(exe.parent))
        set_icon(link, str(exe), 0)
        query(link, iid_file, c.byref(persist))
        save(persist, str(path), 1)
    finally:
        if persist:
            release(persist)
        if link:
            release(link)
        ole.CoUninitialize()
    if not path.is_file() or path.stat().st_size < 76:
        raise OSError(f"无法创建 Windows 应用快捷方式 {path}")


def shortcut(path, bundle, system):
    exe = bundle / executable(system)
    if system == "windows":
        windows_shortcut(path, exe)
    elif system == "linux":
        if any(ord(ch) < 32 for ch in str(exe)):
            raise ValueError("应用路径中不能有控制字符。")
        value = "".join(("\\" + c if c in '"\\$' + chr(96) else c) for c in str(exe))
        value = value.replace("\\", "\\\\").replace("%", "%%")
        icon = str(bundle / "hard-working-hamster.png").replace("\\", "\\\\")
        path.write_text(
            f'[Desktop Entry]\nType=Application\nName={NAME}\nExec="{value}"\nIcon={icon}\n'
            "Terminal=false\nCategories=Utility;\nStartupNotify=false\n",
            encoding="utf-8",
        )
        path.chmod(0o755)


def fingerprint(bundle):
    """Reject replacing a modified bundle or deleting anything added by its owner."""
    if bundle.is_symlink() or not bundle.is_dir():
        raise ValueError(f"不是受管的应用目录 {bundle}")
    h = hashlib.sha256()
    for path in sorted(bundle.rglob("*")):
        if path.name == ".DS_Store" and path.is_file() and not path.is_symlink():
            continue
        if path.is_symlink():
            value = "link " + os.readlink(path)
        elif path.is_file():
            value = "file " + sha256(path)
        elif path.is_dir():
            value = "dir"
        else:
            raise ValueError(f"应用目录内出现特殊文件 {path}")
        part = path.relative_to(bundle).as_posix()
        h.update(os.fsencode(part) + b"\0" + os.fsencode(value) + b"\0")
    return h.hexdigest()


def exists(path):
    return path.exists() or path.is_symlink()


class Installation:
    def __init__(self, system, arch, prefix=None):
        self.system, self.arch = system, arch
        self.base = (prefix or default_prefix(system)).expanduser().resolve()
        self.custom = prefix is not None
        self.app = self.base / folder(system)
        self.entry = entry_path(system, self.base, self.custom)
        self.marker = self.base / ".io.deskrat.desktop.install.json"

    def paths(self, info):
        """Resolve only two fixed layouts. Never use a receipt as a filesystem path."""
        if info is None or info.get("name") == NAME:
            return self.app, self.entry
        if "name" not in info and info.get("version") == "0.1.0":
            return self.base / folder(self.system, LEGACY_NAME), entry_path(
                self.system, self.base, self.custom, LEGACY_NAME
            )
        raise ValueError("不能识别的安装版本，已保留原文件。")

    def inspect(self):
        if not exists(self.marker):
            for p in (self.app, self.entry):
                if p and exists(p):
                    raise ValueError(f"已有同名文件，未覆盖 {p}")
            return None
        if not self.marker.is_file() or self.marker.is_symlink() or self.marker.stat().st_size > 4096:
            raise ValueError("安装标记无效，已保留原文件。")
        info = json.loads(self.marker.read_text(encoding="utf-8"))
        if (
            not isinstance(info, dict)
            or info.get("id") != APP_ID
            or info.get("platform") != self.system
            or info.get("arch") != self.arch
            or info.get("method") not in ("source", "package")
        ):
            raise ValueError("安装标记不匹配，已保留原文件。")
        app, entry = self.paths(info)
        if info.get("tree") != fingerprint(app):
            raise ValueError(f"已安装的目录内容有变化，已保留原文件 {app}")
        if entry and exists(entry):
            if entry.is_symlink() or not entry.is_file() or info.get("shortcut") != sha256(entry):
                raise ValueError(f"应用入口有变化，已保留 {entry}")
        return info

    @contextmanager
    def transaction(self):
        self.base.mkdir(parents=True, exist_ok=True)
        lock = self.base / ".io.deskrat.desktop.installing"
        try:
            lock.mkdir(mode=0o700)
        except FileExistsError as exc:
            raise RuntimeError(f"已有安装任务或之前的安装中断，请确认 {lock}。") from exc
        try:
            with ExitStack() as stack:

                def directory(at):
                    return Path(stack.enter_context(TemporaryDirectory(prefix=".desk-rat-", dir=at)))

                work = directory(self.base)
                launcher = None
                if self.entry:
                    self.entry.parent.mkdir(parents=True, exist_ok=True)
                    launcher = directory(self.entry.parent)
                yield work, launcher
        finally:
            lock.rmdir()

    def apply(self, work, launcher, bundle=None, method=None):
        """Swap only fixed, managed paths. If any step fails, put back the old installation."""
        previous = self.inspect()
        if bundle is None and not previous:
            print(f"当前目录未安装 {NAME}。")
            return
        prior_app, prior_entry = self.paths(previous)
        record = work / "receipt.json"
        staged = None
        if bundle:
            if bundle.name != self.app.name or method not in ("source", "package"):
                raise ValueError("安装包名称或来源无效。")
            for old, new in ((prior_app, self.app), (prior_entry, self.entry)):
                if new and old != new and exists(new):
                    raise ValueError(f"已有同名文件，未覆盖 {new}")
            if prior_app != self.app and prior_entry and not exists(prior_entry):
                raise ValueError(f"旧版应用入口缺失，已保留原安装 {prior_app}")
            verify(bundle, self.system)
            if self.entry:
                staged = launcher / self.entry.name
            info = {
                "id": APP_ID,
                "name": NAME,
                "platform": self.system,
                "arch": self.arch,
                "version": VERSION,
                "method": method,
                "tree": fingerprint(bundle),
                "shortcut": None,
            }
        moves = [(prior_app, self.app, bundle, work / "old-app")]
        if self.entry:
            moves.append((prior_entry, self.entry, staged, launcher / "old-entry"))
        moves.append((self.marker, self.marker, record if bundle else None, work / "old-receipt"))
        # A source build or a self-test may take time. Recheck ownership before the swap.
        if bundle and self.inspect() != previous:
            raise ValueError("安装期间原目录有变化，已保留原文件。")
        done = []
        try:
            for prior, dest, new, backup in moves:
                # Let the shell inspect the installed executable when creating its link.
                if bundle and dest == self.entry:
                    shortcut(staged, self.app, self.system)
                    info["shortcut"] = sha256(staged)
                if bundle and dest == self.marker:
                    record.write_text(json.dumps(info, indent=2), encoding="utf-8")
                if previous and exists(prior):
                    prior.rename(backup)
                    done.append((backup, prior))
                if new:
                    if exists(dest):
                        raise ValueError(f"已有同名文件，未覆盖 {dest}")
                    new.rename(dest)
                    done.append((dest, new))
            if bundle:
                verify(self.app, self.system)
        except BaseException:
            for current, old in reversed(done):
                current.rename(old)
            raise

    def start(self, info=None):
        app, _ = self.paths(info)
        name = NAME if app == self.app else LEGACY_NAME
        if self.system == "macos":
            subprocess.run(["/usr/bin/open", str(app)], check=True)
        else:
            p = subprocess.Popen(
                [str(app / executable(self.system, name))],
                cwd=app,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=self.system == "linux",
            )
            try:
                result = p.wait(timeout=1.2)
            except subprocess.TimeoutExpired:
                result = 0
            if result != 0:
                raise RuntimeError(
                    f"启动失败 ({result})。请检查图形桌面和运行库，或在终端直接运行应用入口。"
                )
        print(f"已请求启动 {app}")


def main(argv=None):
    configure_console()
    parser = argparse.ArgumentParser(description=f"安装、启动、检查或卸载当前用户的 {NAME}")
    parser.add_argument(
        "command", choices=["install", "start", "status", "uninstall"], nargs="?", default="install"
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--source", action="store_true", help="用锁定的依赖从当前源码构建")
    group.add_argument("--package", type=Path, help="使用本地的发布压缩包和同目录 SHA-256 文件")
    group.add_argument("--release-only", action="store_true", help="没有匹配的版本时停止")
    parser.add_argument("--repo", help="GitHub 上的 OWNER/REPO 或仓库链接，默认从 git origin 读取")
    parser.add_argument("--prefix", type=Path, help="自定义安装父目录，同时将应用入口放在该目录下")
    parser.add_argument("--no-start", action="store_true", help="安装后仅自检，不打开窗口")
    args = parser.parse_args(argv)
    system, arch = target()
    current = Installation(system, arch, args.prefix)
    prior = current.inspect()
    if args.command == "install":
        with current.transaction() as (work, launcher):
            bundle, method = prepare(args, work, system, arch)
            current.apply(work, launcher, bundle, method)
        print(f"已安装 {NAME} {VERSION} ({system} {arch})  {current.app}")
        if not args.no_start:
            current.start()
    elif not prior:
        print(f"未找到受管安装 {current.app}")
        return 0 if args.command == "uninstall" else 1
    elif args.command == "uninstall":
        with current.transaction() as (work, launcher):
            current.apply(work, launcher)
        print(f"已卸载 {prior.get('name', LEGACY_NAME)}，用户偏好已保留。")
    elif args.command == "start":
        current.start(prior)
    else:
        app, entry = current.paths(prior)
        verify(app, system)
        print(f"{prior.get('name', LEGACY_NAME)} {prior.get('version')} ({prior.get('method')})  {app}")
        if entry:
            print(f"应用入口 {entry}" if entry.is_file() else "应用入口已被移走，重新安装可恢复。")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (
        ValueError,
        OSError,
        RuntimeError,
        subprocess.SubprocessError,
        tarfile.TarError,
        zipfile.BadZipFile,
        plistlib.InvalidFileException,
    ) as exc:
        print(f"{NAME} 操作未完成。{exc}", file=sys.stderr)
        raise SystemExit(1) from None

# 构建、校验与发布 Hard-working Hamster

日常使用请先看 [README](../README.md) 或 [AI 安装指南](../AI_INSTALL.md)。本页给需要复现构建、维护源码或准备 GitHub Releases 的人。所有命令都从仓库根目录运行。

## 本机开发

本次使用 CPython 3.12.14、PySide6 Essentials 6.11.3 和 PyInstaller 6.22.3。项目用 `uv.lock` 锁定依赖，`.python-version` 指向 3.12。用 [uv](https://docs.astral.sh/uv/) 创建独立环境。

```sh
uv sync --locked --group build
uv run --locked --group build ruff check .
uv run --locked --group build ruff format --check .
uv run --locked --group build python -m pytest -q
uv run --locked --group build python -m desk_rat --self-test
uv run --locked --group build python -m desk_rat --demo
```

演示窗口可以直接点 × 关闭。要看真实互动去掉 `--demo`。普通运行会读写当前用户的偏好，且在有权限、联动开启、组件可见时接收输入。开发及测试用例见 [验证记录](TESTING.md)。

## 平台条件

| 目标 | 当前包的运行条件 |
| --- | --- |
| macOS ARM64 / Intel | 当前 PySide6 与 Shiboken 动态库标明最低 macOS 15.0。构建需要系统的 `codesign` 和 `ditto`。两个架构独立打包 |
| Windows x64 | 面向 Windows 10 / 11 的 64 位桌面。需系统提供对应的图形库和运行库。使用 64 位 Python 构建 |
| Linux x86_64 | glibc 2.34 或更新，libstdc++ 提供 GLIBCXX_3.4.29，以及下述桌面库 |
| Linux ARM64 | 当前构建的依赖涉及 glibc 2.39 和 GLIBCXX_3.4.33。已在 Debian 13 测试，其他发行版需核对运行库 |

这些版本来自本批构建产物的依赖检查，更旧系统和所有满足最低版本的组合都没有逐一实测。安装前可在 Linux 使用 `uname -m` 和 `getconf GNU_LIBC_VERSION` 查看系统。需要 glibc 环境，musl 环境不在本批包的验证范围内。

Linux 需要桌面会话、字体、OpenGL/EGL、GLib、DBus、XCB、XKB、Wayland 等运行库。缺少中文时检查中文字体。Debian 13 示例与完整包名见 [Dockerfile](../packaging/linux/Dockerfile)。其中 `binutils` 用于构建，`xvfb`、`openbox`、`weston` 与 `dbus-x11` 用于测试。应用本身无需管理员权限。出现 Qt 平台插件加载问题时，可以在终端用 `QT_DEBUG_PLUGINS=1` 启动 `--self-test` 并显式指定 `QT_QPA_PLATFORM=xcb` 或 `wayland`，按缺失的库诊断。无图形桌面时只做离屏检查。

## 按平台打包

在各目标平台上使用本机 Python 和对应架构的依赖，运行相同的命令。建议在独立、干净的检出目录中构建。`build/`、`dist/` 为可重新生成的输出目录，请把自用文件放在别处。

```sh
uv run --locked --group build python tools/build.py
uv run --locked --group build python tools/verify_release.py
```

[build.py](../tools/build.py) 调用 PyInstaller 生成单目录应用，放入软件声明和图标，执行打包后自检，然后生成可解压运行的压缩包、对应 `.sha256` 及 `SHA256SUMS`。macOS 应用在 `dist/Hard-working Hamster.app`，其他系统为 `dist/Hard-working Hamster`。名称、归档规则与架构判定见 [release.py](../tools/release.py)。

本地临时签名使用代码哈希标识构建，重打包后可能需要用户重新确认输入监控。[Apple 关于代码签名要求的说明](https://developer.apple.com/documentation/technotes/tn3127-inside-code-signing-requirements)解释了更新时的身份匹配。有本机 Apple 签名身份并希望沿用时，可以显式运行 `uv run --locked --group build python tools/build.py --mac-identity "签名身份名称"`。同一身份会传给 PyInstaller 和最终签名步骤。签名失败将中止构建。默认不选用个人证书。

单独验证 0.3.1 的一个或多个包时，使用 `uv run --locked --group build python tools/verify_release.py --dir dist/0.3.1` 验证。下文的 `--all` 用于五个平台包齐备的完整发布。

在独立 Linux 构建环境中也可以使用随仓库提供的镜像配方。下面只给容器提供只读源码与两个可写输出目录。容器架构由当前 Docker 环境决定。

```sh
mkdir -p build dist
docker build -t desk-rat-build -f packaging/linux/Dockerfile packaging
docker run --rm --network none -v "$PWD:/work:ro" -v "$PWD/build:/work/build" -v "$PWD/dist:/work/dist" desk-rat-build
docker run --rm --network none -v "$PWD:/work:ro" desk-rat-build sh tools/linux_smoke.sh
```

## 从其他系统组装 x64 便携包

本批 macOS 两包和 Linux ARM64 采用上面的原生构建。Windows x64 和 Linux x64 通过 [portable.py](../tools/portable.py) 组装，携带目标平台的 CPython、Qt 动态库、所需平台插件和应用源码。无需用户自行安装 Python。与原生打包方式使用相同的启动入口和校验流程。

以下是构建机上的示例。两处 `--target` 目录应为空。`uv python dir` 中的目录名取决于 uv 版本，请以实际路径为准。

```sh
uv python install --no-bin 3.12.14-windows-x86_64-none 3.12.14-linux-x86_64-gnu
runtimes="$(uv python dir)"
uv pip install --target build/win-wheels --python-platform x86_64-pc-windows-msvc --python-version 3.12 --only-binary=:all: --require-hashes -r requirements.txt
uv pip install --target build/linux-wheels --python-platform x86_64-manylinux_2_34 --python-version 3.12 --only-binary=:all: --require-hashes -r requirements.txt
uv run --locked --group build python tools/portable.py windows --runtime "$runtimes/cpython-3.12.14-windows-x86_64-none" --packages build/win-wheels --zig zig
uv run --locked --group build python tools/portable.py linux --runtime "$runtimes/cpython-3.12.14-linux-x86_64-gnu" --packages build/linux-wheels
```

Windows 安装助手通过 [系统 Shell Link 接口](https://learn.microsoft.com/en-us/windows/win32/shell/links) 和 [Python ctypes 的 COM 调用](https://docs.python.org/3/library/ctypes.html#function-prototypes) 创建当前用户的快捷方式。可以用 PowerShell 入口启动安装器，也可以直接用 Python 启动安装器。

Windows 构建使用 Zig 0.14.1 编译 [图形启动程序](../packaging/windows/entry.c)。确保 `zig` 可用或通过 `--zig` 传入实际路径。本次 Mac 构建同时将 LLVM 的 `llvm-rc` 放在 PATH 中编译图标和清单。Windows 目录必须保留 `Lib`、`DLLs` 及运行库。跨架构构建后应在目标平台重新跑启动和交互检查。

## 维护依赖与插画

更新 `pyproject.toml` 后运行 `uv lock`，确认锁定的变更，再同步导出运行与构建依赖。源码安装和跨架构组包使用这些文件校验每个下载项。

```sh
uv export --frozen --no-dev --no-emit-project --no-header --no-annotate -o requirements.txt
uv export --frozen --no-dev --no-emit-project --no-header --no-annotate --group build -o packaging/build.txt
```

[core.py](../src/desk_rat/core.py) 把键鼠输入和单调时钟转换为动作帧。[art.py](../src/desk_rat/art.py) 用同一组肩、爪、键帽和交接位置调用[蜡笔绘本](../src/desk_rat/crayon.py)或[软糖插画](../src/desk_rat/classic.py)。[pastel.py](../src/desk_rat/pastel.py) 用固定种子绘制纸纹和绒毛，按造型缓存透明图层。尺寸变化时选用合适的分辨率。缓存只接受固定画稿参数，不接收键名或用户输入。

在已安装中文字体的开发机上运行 `uv run --locked python tools/illustrate.py --static` 重建图标和角色图。去掉 `--static` 会一并导出 GIF。加 `--video` 会通过带 libx264 的 ffmpeg 生成两段无声视频，分别为[常规互动](hard-working-hamster.mp4)和[六次换班](handover.mp4)。脚本通过应用内的绘制函数生成[两种画风对照](styles.png)、[蜡笔绘本正侧面](profiles.png)和[软糖插画正侧面](profiles-classic.png)。输出会覆盖同名文件。

运行 `uv run --locked python tools/check_art.py --all` 对两种画风、三种尺寸和全部 30 种有方向的换班组合做离屏检查。省略 `--all` 时每组换班只检查交接时刻。

## 准备 GitHub Releases

1. 使 [pyproject.toml](../pyproject.toml) 与 [应用版本](../src/desk_rat/__init__.py) 一致，在同一版本源码上分平台构建。使用规范的三段式版本号，如 `0.3.1`。
2. 将各平台生成的五个压缩包与每个对应的 `.sha256` 收集到空的 `dist/`。文件全名见 [AI 安装指南](../AI_INSTALL.md)。先核对各平台原始校验值和打包来源，再生成汇总。以下命令以 macOS 为例，Linux 可用 `sha256sum -c`。

```sh
(cd dist && for f in *.sha256; do shasum -a 256 -c "$f" || exit 1; done)
uv run --locked python -c "import sys; sys.path.insert(0, 'tools'); from release import write_sums; write_sums()"
uv run --locked --group build python tools/verify_release.py --all
(cd dist && shasum -a 256 -c SHA256SUMS)
```

3. `--all` 会检查五个文件的摘要、目录和程序架构，以及两个 macOS 包的显示名称、可执行文件名、标识与版本。它还检查便携包源码与仓库是否相同，并在本机架构上运行应用自检。仍需参考 [验证记录](TESTING.md) 在其他目标系统复测。
4. 本项目的 Mac 构建使用本地临时签名，Windows 可执行文件未做发布者签名。对外分发前，维护者可按自己的发布要求准备 [Apple Developer ID 与公证](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution) 和 Windows 代码签名。签名或更改文件后，应重新归档、自检并生成校验值。不要将证书或凭据加入仓库。确认第三方声明及自有代码和插画的授权范围，见 [组件说明](../packaging/licenses/README.txt)。
5. 在维护者决定发布时，将源码上传 GitHub，创建匹配的正式版本，例如 `v0.3.1`，将五个压缩包、它们的 `.sha256` 和 `SHA256SUMS` 放入同一份最新正式 [Release](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases)。`dist/` 由 Git 忽略。仅上传源码也能使用源码安装。
6. 在新检出目录使用 `--release-only --no-start` 复验真实下载路径。安装助手按检出版本请求最新正式 Release 的同名资产。没有发布包时用 `--source --no-start` 复核源码安装，检查 `status` 后卸载临时版本。

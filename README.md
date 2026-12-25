# Hard-working Hamster · 鼠鼠上班

你敲下第一个键，小鼠就落爪，眼睛却偷偷瞟向一边。连敲时它埋头忙活，停手又抬眼装乖。移动鼠标时，它探出一只爪子，点下去还会弹一下耳朵。闲下来它会啃奶酪、趴在键盘上打盹。窗口背景透明，平时隐藏边框。

<p align="center"><img src="docs/preview.gif" width="480" alt="小家鼠敲键、移动鼠标，和金丝熊碰鼻换班。金丝熊啃奶酪、打盹，再把位置交还给小家鼠。"></p>

[用 Agent 安装](#用-agent-安装) · [Mac](#macos) · [Windows](#windows) · [Linux](#linux) · [下载最新版](https://github.com/jerseybeyondlimit/hard-working-hamser/releases/latest) · [高清动作预览](docs/hard-working-hamster.mp4) · [六鼠换班](docs/handover.mp4)

## 用 Agent 安装

把下面这段话复制给**能在你电脑上执行命令**的 Agent，例如本机的 Codex。桌宠是独立的桌面应用，装好后可以关闭 Agent。

```text
请从 https://github.com/jerseybeyondlimit/hard-working-hamser 安装并启动最新版 Hard-working Hamster。先读仓库根目录的 AI_INSTALL.md，识别本机系统和处理器架构，用项目自带的安装助手安装到当前用户目录。优先使用同版本的发布包并核对 SHA-256，只有缺少匹配包时才从源码构建，校验失败立即停止。安装后运行 status，告诉我版本、路径和自检结果。不要替我授予系统权限或开启真实键名。
```

只想安装、暂时不打开窗口，可以再加一句「安装时加 `--no-start`，完成自检后停止」。详细流程见 [Agent 安装指南](AI_INSTALL.md)。

## 自己安装

以下命令从一个**没有同名子目录**的位置开始执行，先取得最新源码，再由安装助手选择对应的发布包。需要 Git 和 **Python 3.9+ 或 [uv](https://docs.astral.sh/uv/getting-started/installation/)**。安装成功默认打开小鼠，`status` 只做离屏自检。已有旧版时，请先完全退出。

没有 Git、Python 或 uv 也可以从 [Releases](https://github.com/jerseybeyondlimit/hard-working-hamser/releases/latest) 下载本机对应的压缩包及同名 `.sha256`，按[手动安装步骤](AI_INSTALL.md#手动安装)核验后解压。请保留完整的应用目录。

### macOS

支持 macOS 15 及以上。Apple 芯片选 `macos-arm64.zip`，Intel 选 `macos-x86_64.zip`。在「终端」执行以下命令。

```sh
git clone --depth 1 https://github.com/jerseybeyondlimit/hard-working-hamser.git &&
cd hard-working-hamser &&
sh install.sh &&
sh install.sh status
```

安装位置为 `~/Applications/Hard-working Hamster.app`。在访达中打开应用即可再次启动。Mac 包使用临时签名，未经 Apple 公证。如果系统阻止运行，请保留系统保护设置，确认信任源码后可在仓库内用 `sh install.sh --source` 本机构建。

如果下载时出现 `CERTIFICATE_VERIFY_FAILED`，先按 [Mac 下载证书排查](AI_INSTALL.md#mac-下载证书排查)检查 Python 是否加载了系统根证书。不要关闭 HTTPS 校验。

想让小鼠跟着键鼠动作，右键小鼠选择「允许键鼠联动…」，自行决定是否在「系统设置 → 隐私与安全 → 输入监控」中授权。没有授权也能看自主动画。已开启但没有反应时，见[输入监控排查](#mac-输入监控已打开仍然无法联动)。

### Windows

支持 Windows 10 / 11 x64，选 `windows-x86_64.zip`。在普通 PowerShell 窗口执行以下命令。

```powershell
git clone --depth 1 https://github.com/jerseybeyondlimit/hard-working-hamser.git
if ($LASTEXITCODE -ne 0) { throw "Clone failed" }
Set-Location -LiteralPath .\hard-working-hamser -ErrorAction Stop
.\install.ps1
if ($LASTEXITCODE -eq 0) { .\install.ps1 status }
```

安装位置为 `%LOCALAPPDATA%\Programs\Hard-working Hamster`，以后可从开始菜单打开 **Hard-working Hamster**。Windows 包未做发布者签名。如果 PowerShell 禁止执行脚本，已安装 Python 启动器时可改用 `py -3 -B tools\install.py` 和 `py -3 -B tools\install.py status`，无需修改系统执行策略。

### Linux

支持带图形桌面的 64 位 Linux。用 `uname -m` 确认架构，用 `getconf GNU_LIBC_VERSION` 检查 glibc。x86_64 选 `linux-x86_64.tar.gz`，需要 glibc 2.34+。aarch64 / arm64 选 `linux-arm64.tar.gz`，需要 glibc 2.39+。还需安装 [Qt 桌面运行库](docs/BUILD.md#平台条件)。

```sh
git clone --depth 1 https://github.com/jerseybeyondlimit/hard-working-hamser.git &&
cd hard-working-hamser &&
sh install.sh &&
sh install.sh status
```

安装位置为 `~/.local/opt/Hard-working Hamster`，以后可从应用菜单启动。X11 使用 XInput2 联动。Wayland 下支持自主动画和窗口内互动，无法监听其他应用的全局输入。没有图形会话时，将安装行改为 `sh install.sh --no-start &&`，稍后在桌面会话中启动。

### 检查、启动与卸载

在保留的仓库目录执行对应命令。卸载前先完全退出小鼠，脚本保留个人偏好。

| 操作 | macOS / Linux | Windows PowerShell |
| --- | --- | --- |
| 检查版本、路径与自检结果 | `sh install.sh status` | `.\install.ps1 status` |
| 启动或唤回 | `sh install.sh start` | `.\install.ps1 start` |
| 仅安装并自检 | `sh install.sh --no-start` | `.\install.ps1 --no-start` |
| 卸载受管安装 | `sh uninstall.sh` | `.\uninstall.ps1` |

从 GitHub 的 **Code → Download ZIP** 下载的是源码。解压后进入含 `install.sh` 的目录，跳过克隆步骤，安装时附加 `--repo jerseybeyondlimit/hard-working-hamser`。没有匹配包时，源码构建需要 uv 或带 venv 和 pip 的 Python 3.12–3.14。下载或校验报错时请先核实原因。使用过 `--prefix` 的安装在之后的命令中要沿用同一路径。手动解压的版本退出后可直接移走应用目录。

## 两种画风

右键小鼠或点击 `⋯`，打开「画风」即可切换。也可以用系统托盘或菜单栏里的同名子菜单。切换立即生效，正在输入、演示或换班时都不会从头开始。普通模式会记住选择。

- **蜡笔绘本**是默认画风。小鼠有蓬松毛边、粉色小爪和各自的表情，搭配手绘蓝色键盘、彩色键帽和圆鼠标。
- **软糖插画**保留原来的圆脸、柔和渐变和白色键鼠。两种画风都能看到新的偷瞄、探爪和收手动作。

![同一敲键、点击和递奶酪动作在两种画风下的效果](docs/styles.png)

预览中的底色方便看清透明边缘，桌面上只显示小鼠、键鼠和动作特效。「蜡笔绘本」参考了「是咖啡的咖呀」发布的[《🟤 是鼠鼠呀！》](https://xhslink.com/o/Aq4KWAnIUlH)，角色、动作和道具由项目代码独立绘制。

## 从旧版升级

先点旧版右上角的 `×` 完全退出，再打开新版。0.2.0 起应用名为 **Hard-working Hamster**，更早版本名为 Desk Rat。各版本共用偏好目录和单实例锁，直接打开新版可能唤起仍在运行的旧版。没有画风记录时，首次打开新版会显示「蜡笔绘本」。

- 直接解压使用的版本可从新目录打开。安装助手只会迁移由旧版安装助手管理且文件与收据匹配的安装，遇到同名冲突会停下。
- 原来的角色、位置、大小、窗口层级和键鼠联动设置继续有效。每次启动默认使用装饰特效。若 Mac 的输入监控开关已经打开但联动未生效，请按下方的[授权排查步骤](#mac-输入监控已打开仍然无法联动)核对应用。

## 怎么玩

| 操作 | 效果 |
| --- | --- |
| 拖住小鼠或键盘 | 移动组件 |
| 将指针移入组件，包括周围空白处 | 显示边框。拖动四边中央的短条或四角的圆点可以缩放，拖动时边框保持可见。也可从「小鼠大小」选择预设 |
| 轻点小鼠 | 小鼠向你眯眼、送一颗心 |
| 右键或点击悬浮的 `⋯` | 打开菜单，选择「换班」后新同伴从左侧进场，两只小鼠碰鼻、递奶酪，再各自就位 |
| 选择「画风」 | 在「蜡笔绘本」和「软糖插画」之间切换，小鼠、键鼠、菜单头像及换班画面一起更新 |
| 选择「预览动作」 | 播放 10 秒演示，期间暂停跨应用联动 |
| 选择「置顶显示」或「仅桌面显示」 | 默认浮在普通应用前面。仅桌面模式下，普通应用可以盖住它 |
| 选择「暂时隐藏」 | 有系统托盘时可用。暂停动画和输入监听，通过菜单栏、托盘或重新启动应用找回 |
| 点击右上角 `×` 或「退出 Hard-working Hamster」 | 完全退出，停止动画与输入监听 |

<p align="center"><img src="docs/resize.png" width="360" alt="四边的拖动条和四角的缩放圆点"><img src="docs/key-name.png" width="360" alt="显示 A 的同时小鼠正在敲下左爪"></p>

## 六只小鼠

每对图左边是工作时的正脸，右边是换班时的侧脸。选择「换班」即可看它们碰鼻、传递奶酪。另见[日常动作图](docs/lineup.png)和[软糖插画正侧面对照](docs/profiles-classic.png)。

![小家鼠、花枝鼠、金丝熊、三线仓鼠、沙鼠和长耳跳鼠的正侧面对照](docs/profiles.png)

首次打开时尽量放在主屏右下角。应用会记住角色、画风、大小、窗口层级、联动开关和系统允许设置的位置。找不到小鼠时，使用托盘里的「恢复大小与位置」。移除显示器后，组件会尝试回到当前可见区域。

## 键鼠联动与隐私

- **默认只放装饰特效。** 按键触发星星和奶酪碎屑。打开「显示真实键名」并确认后，画面只短暂显示当前物理键名，约 0.48 秒。输入法转换结果、组合文本和剪贴板内容不参与动画。
- **动作和键名分开处理。** 在 macOS 上，按键计数驱动敲击。仅当你选择「显示真实键名」并确认「仅本次开启」后，才会尝试显示当前键名。若有敲键信号却持续收不到键名，应用提示后恢复装饰。macOS 开启安全输入时，键盘反馈暂停。
- **共享屏幕或输入密码前，请关掉真实键名。** 任何看到屏幕的人都可能看到当前按键。关闭键名、暂停联动、隐藏、退出、接到锁屏通知，或在 macOS 检测到安全输入和权限撤销时，都会清除键名。并非所有密码框或锁屏程序都会提供这类通知。重启后默认恢复装饰特效。
- **运行中的桌宠无需联网。** 不写入或上传按键、文本、点击历史和鼠标轨迹，不带统计服务。安装工具只在查找发布包或安装软件依赖时访问网络。
- **macOS** 首次可以直接看自主动画。从菜单选择「允许键鼠联动…」，由你在「系统设置 → 隐私与安全 → 输入监控」决定是否允许。小鼠会自动复查。[Apple 输入监视说明](https://support.apple.com/zh-cn/guide/mac-help/mchl4cedafb6/mac)
- **Windows** 在小鼠可见且联动开启时注册 Raw Input。按键仍交给正在工作的应用。系统安全桌面和更高权限的应用可能不会提供事件。
- **Linux X11** 使用 XInput2。窗口层级和透明度依赖窗口管理器与合成器。没有可用的锁屏通知通道时保留装饰模式。
- **Linux Wayland** 自动保留自主动画、局部鼠标互动、换班、菜单、系统拖动与缩放。桌面环境控制全局输入、窗口位置与层级，菜单会显示限制。不会通过 XWayland、读取输入设备或申请管理员权限来绕过限制。

### Mac 输入监控已打开仍然无法联动

1. 右键小鼠选择「允许键鼠联动…」或「检查键鼠联动…」。默认只驱动动作，真实键名仍需另行确认。
2. 点击「打开输入监控」，在系统中核对当前应用的开关。版本不同的本地临时签名可能不同，即使同名，旧版的授权也可能不适用于新版。[Apple 代码签名说明](https://developer.apple.com/documentation/technotes/tn3127-inside-code-signing-requirements)
3. 如果同名开关已经打开，先用「在访达中显示此版本」定位正在运行的应用。确认旧版已退出，移除设置里失效的旧条目，再用 ＋ 添加这份应用并自行确认。部分系统会提示退出并重新打开。
4. 回到小鼠，等待自动复查，或点击「重新检查」。如果显示需要重开，选择「重开此版本」。右键菜单中「键鼠联动」打勾就表示已启动。若已获准但启动失败，应用会单独提示，不会重复请求授权。

应用不会自动重置系统权限。开启普通联动无需打开真实键名。若未授权，仍能使用自主动画和组件内互动。

## 开发与排查

[构建与发布](docs/BUILD.md) · [验证记录](docs/TESTING.md)

```sh
uv sync --locked --group build
uv run --locked --group build python -m desk_rat --demo
uv run --locked --group build python -m desk_rat --self-test
uv run --locked --group build python -m pytest -q
uv run --locked --group build python tools/build.py
```

`--demo` 循环播放示范。`--self-test` 依次检查两套画风的绘制与退出。这两种模式都不启动全局监听，也不读写个人偏好。日常运行可用 `uv run --locked hard-working-hamster` 或 `uv run --locked python -m desk_rat`。

[art.py](src/desk_rat/art.py) 负责场景和动作位置，[crayon.py](src/desk_rat/crayon.py) 与 [classic.py](src/desk_rat/classic.py) 分别绘制两种画风。动作时序在 [core.py](src/desk_rat/core.py)，窗口交互在 [window.py](src/desk_rat/window.py)。各平台的输入实现位于 [inputs](src/desk_rat/inputs)。所有角色、图标和动作均由本项目的绘制代码生成。第三方软件声明见 [packaging/licenses](packaging/licenses/README.txt)。

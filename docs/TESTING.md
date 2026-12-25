# Hard-working Hamster 0.3.1 验证记录

2026-12-25，使用同一份 0.3.1 源码核对五个[发布包](https://github.com/jerseybeyondlimit/hard-working-hamser/releases/tag/v0.3.1)。源代码仓库不包含构建产物。五个包均核对了 SHA-256、应用入口与处理器架构，并检查了日志、偏好和系统附加文件。Windows 与 Linux x64 包内的 Python 源码逐文件匹配本次源码。

| 平台 | 本次发布验证 | 范围 |
| --- | --- | --- |
| Mac · Apple 芯片 | 168 项通过，1 项 Windows 专用测试跳过。压缩包安装、源码安装、状态查询和卸载均在临时路径通过 | 本地临时签名，未公证 |
| Mac · Intel | 签名、版本、架构、Rosetta 下的离屏自检通过 | 未在 Intel Mac 实机验证 |
| Linux · ARM64 | Debian 13 容器内 152 项通过，17 项跳过。安装、状态查询、应用菜单入口、卸载和离屏、X11、Wayland 自检通过 | 虚拟 X11 桌面验证合成输入。无头 Weston 的光标和弹出菜单抓取有局限 |
| Linux · x64 | 在 QEMU 下运行包内解释器，确认版本和离屏、X11、Wayland 自检 | 未在 x64 实机验证 |
| Windows · x64 | 已检查 EXE 架构与版本、Qt 插件和文件完整性。在 Wine 10 虚拟桌面下通过离屏与窗口自检，并用 Python 入口验证安装、开始菜单快捷方式、状态查询和卸载 | Wine 环境补充了[微软 ICU 运行库](https://www.nuget.org/packages/Microsoft.ICU.ICU4C.Runtime.win-x64/72.1.0.3)和测试适配层，两者均未随包发布。未在原生 Windows 或 PowerShell 实测，未做发布者签名 |

## Mac 输入监控修复

- Apple 芯片原生环境与 Rosetta 的 Intel 环境各通过 168 项，分别跳过 1 项 Windows 专用测试。两个安装包均通过 SHA-256、代码签名、版本检查以及离屏与 Cocoa 自检。每个安装包内的 16 个冻结应用模块与本次源码编译结果一致。两个包均使用本地临时签名，未公证。
- 检查用户尚未决定、系统拒绝、当前进程需要重新打开和已授权四种情况。在同一轮待确认状态连续操作，只请求一次。仅当 Core Graphics 确认当前进程已获准才启动。检查接口异常和观察器注册失败不会触发重复授权请求。启动过程只完成部分注册时会释放已取得的资源。
- 在隔离的 Cocoa 测试窗口中用模拟的系统返回值检查设置窗口、手动复查与自动恢复。授权生效后引导关闭，装饰模式继续可用。窗口菜单打开期间授权生效，再点击原有开启选项也不会误关。另测恢复后暂停、撤销授权、重开指定版本、显示键名与清除，以及原有悬停、拖动和关闭操作。
- 以上自动化测试未向个人桌面发送按键、请求系统授权或读取个人输入。用户在系统中的实际授权与跨应用体验需单独确认。稳定签名参数仅检查了调用路径，未使用开发者证书。

复测可在项目根目录运行。其他平台无需运行 Mac 窗口探针。最后一行需要先按[构建说明](BUILD.md)将五个包和校验文件放入 `dist/0.3.1/`。

```sh
uv run --locked --group build python -m pytest -q
uv run --locked --group build python tools/mac_probe.py
uv run --locked --group build python tools/desktop_probe.py
uv run --locked --group build python tools/verify_release.py --all --dir dist/0.3.1
```

<details>
<summary>历史测试记录（0.3.0，仅供回归对照，复现时需要对应版本源码）</summary>

2026-12-25 在隔离环境完成。本次交付的五个安装包、单包校验值、汇总清单 `SHA256SUMS` 和 Apple 芯片版应用都位于 `dist/0.3.0/`。旧包保留在原位置。未安装到个人应用目录，未发布到 GitHub。

## 画风与动作

| 场景 | 验证结果 |
| --- | --- |
| 旧设置与首次启动 | 新用户、旧版没有画风记录、画风字段无效时默认使用「蜡笔绘本」。选择「软糖插画」后重新加载仍为原版画风。旧版角色、位置、大小、层级和联动选择保留。偏好白名单仅新增 `style` |
| 菜单与切换 | 检查小鼠菜单、托盘菜单、隐藏和恢复。两项互斥，头像随选择更新。敲键、演示、两只小鼠碰鼻和已有下一次换班排队时切换，动画时间与队列保留。演示模式不落盘 |
| 敲键 | 首击立即落爪，连续输入时两爪交替，眼神随整段输入变化，停手后抬头。按每秒 18 和 24 次的节奏模拟连续敲击，检查爪子抬落、键名、装饰和动作结束 |
| 摸鼠标 | 移动时先偷瞄再探爪，手比肩先伸到鼠标。原地点击时手指在按下的一刻已到按键，松开后回弹。点击和敲键交替时检查动作优先级 |
| 六只小鼠 | 两种画风分别在宽 164、296、860 像素下检查全部 30 种换班顺序，每组取 71 帧，共 12,780 帧。另取 9,720 帧检查敲键、左右点击和轻点小鼠。共 22,500 帧，检查画面裁切、键盘位置和换班碰鼻区域，全部通过 |
| 原画风保留 | 与 0.2.0 的同一时刻逐像素比较，待机、进食、睡眠、轻点互动和换班的 360 帧均一致。按要求改动的敲键和摸鼠标动作另行检查 |

[两套画风对照](styles.png) · [蜡笔绘本正侧面](profiles.png) · [软糖插画正侧面](profiles-classic.png) · [键鼠动作](hard-working-hamster.mp4) · [六鼠换班](handover.mp4)

## 窗口与输入

- 实测非激活窗口、透明区域悬停、边框恢复、拖动、菜单、层级和退出。另有四边与四角缩放、拖到窗口外、菜单关闭、暂停联动和隐藏后恢复的回归测试。
- Mac 测试在进程内创建未投递的 Quartz 事件，覆盖 A、B、Y、T、空格、左方向键和回调与计数的两种到达顺序。每次事件只敲一次，中途切换画风仍显示对应键名。另测回调缺失、权限变化、锁屏、安全输入、关闭键名和停止联动。
- [缩放边框](resize.png)和[键名气泡](key-name.png)取自 Cocoa 测试窗口。测试没有连接用户的真实输入监听器、发送按键到个人桌面、读写个人偏好或请求系统隐私权限。授权后的跨应用输入仍取决于实际系统。

## 平台与打包

| 环境 | 结果 | 验证边界 |
| --- | --- | --- |
| macOS Apple 芯片 | 158 个测试通过，跳过 1 个 Windows 专属测试。Cocoa 窗口交互、离屏与 Cocoa 自检、签名和版本检查通过 | 仅本地临时签名，未经 Apple 公证。系统授权与输入注册使用测试替身 |
| macOS Intel | Intel 应用的架构、签名、版本和 Rosetta 下的离屏及 Cocoa 自检通过 | 未在 Intel Mac 实机验证 |
| Linux ARM64 | Debian 13 容器内 150 个测试通过，跳过 9 个。Xvfb 与 Openbox 下合成键鼠、锁屏与释放通过，Weston 下局部交互通过。打包后离屏、X11 和 Wayland 自检通过 | 无头 Weston 报告光标和弹出菜单抓取限制。Wayland 的层级、托盘、窗口位置和拖动取决于桌面环境 |
| Linux x86_64 | QEMU 下解包验证，包内解释器与程序在离屏、X11、Wayland 下自检通过 | 未在独立 x64 Linux 物理桌面试装 |
| Windows x64 | Wine 10 和 QEMU 下 151 个测试通过，跳过 8 个。独立验证发布包中的 EXE 和 Qt 窗口交互。首次测试缺少图标资源且便携解释器限制测试脚本导入，在完整开发环境复测通过 | 兼容环境使用测试专用的 Microsoft ICU 库，未随包发布。未在原生 Windows 或 PowerShell 实测，包未做发布者签名 |

五个包均核对了 SHA-256、解压结构、应用入口、架构、平台插件，并排查了偏好及日志文件。两个 Mac 包和 Linux ARM64 包内各 15 个冻结应用模块与交付源码编译结果一致。Windows 与 Linux x64 便携包逐文件核对了应用源码。

在包含中文与空格的 Mac 临时路径，将 0.2.0 受管安装升级至 0.3.0，再查询状态并卸载。使用本地缓存的锁定依赖另测了离线源码安装、自检、状态查询和卸载。两条流程均通过，均使用 `--no-start`。

## 复测

按[构建说明](BUILD.md)准备环境，在项目根目录执行。

```sh
uv run --locked --group build python -m pytest -q
uv run --locked --group build python -m desk_rat --self-test
uv run --locked --group build python tools/check_art.py --all
uv run --locked --group build python tools/desktop_probe.py
uv run --locked --group build python tools/verify_release.py --all --dir dist/0.3.0
```

Mac 另可运行 `uv run --locked --group build python tools/mac_probe.py`。如需导出窗口截图，把 `DESK_RAT_CHECK_DIR` 指向已有的临时目录。Linux 的 `sh tools/linux_smoke.sh` 仅在隔离测试环境运行。自行构建到默认的 `dist/` 时，去掉最后一条命令的 `--dir dist/0.3.0`，只有当前平台包时再去掉 `--all`。

在个人桌面体验时，先完全退出旧应用再打开新版。右键选择「预览动作」，播放中切换「画风」。也可在「换班」时切换，观察交接是否连贯。若自行授权联动，请在空白编辑器中使用测试字母，先看默认装饰，再选择「显示真实键名」并确认「仅本次开启」。避开密码、验证码和共享屏幕。重新启动后，画风应保留，键名恢复为装饰模式。

</details>

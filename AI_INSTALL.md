# Hard-working Hamster · 本机 Agent 安装指南

适用于用户明确要求安装、启动、检查或卸载 Hard-working Hamster 时。只在当前用户目录操作，不修改系统 Python，不设置开机自启。任何系统隐私授权都由用户本人决定。

## 最短流程

1. 代码来自 [jerseybeyondlimit/hard-working-hamser](https://github.com/jerseybeyondlimit/hard-working-hamser)。用户要求最新版时，先核对已有检出的来源、版本和工作区状态。推荐在全新目录执行以下命令，不要覆盖已有文件。

   ```sh
   git clone --depth 1 https://github.com/jerseybeyondlimit/hard-working-hamser.git
   cd hard-working-hamser
   ```

   仅在克隆成功后进入目录。没有 Git 时可下载[主分支源码 ZIP](https://github.com/jerseybeyondlimit/hard-working-hamser/archive/refs/heads/main.zip)，解压到新目录，安装时附加 `--repo jerseybeyondlimit/hard-working-hamser`。没有 Python 和 uv 时请看[手动安装](#手动安装)。
2. 进入含 `pyproject.toml`、`install.sh`、`install.ps1` 的仓库根目录。检查系统、处理器架构与图形会话。当前版本见 `pyproject.toml` 的 `version`。
3. **按用户要求只运行对应的命令。** 安装默认会校验、试启动并在成功后显示小鼠。如果用户只要求安装，加 `--no-start`。

| 操作 | macOS / Linux | Windows PowerShell |
| --- | --- | --- |
| 自动安装并启动 | `sh install.sh` | `.\install.ps1` |
| 安装当前源码 | `sh install.sh --source` | `.\install.ps1 --source` |
| 安装已有压缩包 | `sh install.sh --package "/path/to/package.zip"` | `.\install.ps1 --package "C:\Downloads\package.zip"` |
| 检查已安装版本 | `sh install.sh status` | `.\install.ps1 status` |
| 启动或唤回 | `sh install.sh start` | `.\install.ps1 start` |
| 卸载，保留个人偏好 | `sh uninstall.sh` | `.\uninstall.ps1` |

`--package` 后面使用原始文件名和实际路径。Linux 使用 `.tar.gz`。`--release-only` 只允许使用发布包。用户指定独立位置时，在每个命令中传入相同的 `--prefix "父目录"`。

安装助手只依赖 Python 3.9+ 标准库，可使用已有的 uv 引导。Windows 的脚本执行受限时可以直接执行 `py -3 -B tools\install.py`，其他参数保持一致。不要调整系统执行策略。安装完成后用 `status` 再次检查。该命令只做离屏自检，不连接键鼠，不改变偏好。

## Mac 下载证书排查

在 macOS 上，如果安装助手使用的是 `python3`，可在首次下载前或遇到 `CERTIFICATE_VERIFY_FAILED` 时执行以下检查。它只读取本机的默认证书配置。

```sh
python3 -I -c 'import ssl; print(ssl.get_default_verify_paths().cafile, ssl.create_default_context().cert_store_stats()["x509_ca"])'
```

如果输出为 `None 0`，且没有自定义证书配置或组织指定的信任策略，可仅为本次安装使用 macOS 自带的根证书。下面的命令会保留 HTTPS 和 SHA-256 校验，不会更改系统设置。只安装不启动时，在 `sh install.sh` 后加 `--no-start`。其他已选参数也应保留。

```sh
test -z "${SSL_CERT_FILE:-}" && test -z "${SSL_CERT_DIR:-}" &&
test -r /etc/ssl/cert.pem &&
SSL_CERT_FILE=/etc/ssl/cert.pem sh install.sh
```

如果已有自定义证书配置、检查条件不满足或仍报错，停下并说明原因。不要跳过 TLS 校验、替换系统证书或改用其他下载源。安装包 SHA-256 不匹配时立即停止，这个步骤只用于排查下载前的证书问题。

## 脚本如何选包

- 自动识别平台和架构，从 `git remote get-url origin` 或 `--repo` 解析公开 GitHub 仓库。仅识别 `github.com` 的 HTTPS 地址、常见 Git SSH 地址或 `jerseybeyondlimit/hard-working-hamser` 这样的仓库名。
- 在[最新正式发布](https://github.com/jerseybeyondlimit/hard-working-hamser/releases/latest)中按当前检出版本精确匹配文件名，文件名里的版本号不含 `v`。从这个公开仓库安装无需 GitHub 令牌。
- 下载压缩包后取同名 `.sha256`，缺少单包校验时尝试 `SHA256SUMS`。手动下载时将校验文件放在安装包旁边。只使用来自用户认可仓库的文件。哈希一致能检测下载损坏，不能单独证明发布者身份。
- 没有 Git 远端或目标包返回 404 时，从当前检出的源码构建。出现 TLS、超时、权限错误、校验损坏、校验文件缺失、解压路径异常或自检失败时，报告原始原因。**校验失败后停止，不要改走其他下载源。**
- 源码路径优先使用 [uv](https://docs.astral.sh/uv/getting-started/installation/) 准备 Python 3.12。没有 uv 时使用已有的 Python 3.12–3.14、venv 和 pip。依赖来自 `packaging/build.txt`，逐个校验 SHA-256。PyInstaller 在临时目录生成自带解释器的应用，成功后可以移走源码目录。
- 即使正在运行的版本可用，更新前也要先退出小鼠。安装器先在暂存区检查程序，再替换已经识别的旧版。安装后的自检失败时会回滚。已有同名目录、入口被修改或目录中增加了个人文件时，脚本保留原文件并报错。

## 升级至 0.3.1

从 0.3.0、0.2.0 的 Hard-working Hamster 或 0.1.0 的 Desk Rat 更新时，原来的角色、位置、层级、大小和联动偏好继续有效。若用户没有画风记录，应用默认展示「蜡笔绘本」。用右键或托盘菜单「画风 → 软糖插画」可恢复原版外观，此后会记住选择。不要改写用户偏好文件。

1. 提醒用户先完全退出旧程序。新旧版沿用同一偏好目录和单实例锁，隐藏旧窗口仍会占用锁。保持 `desk_rat` 源码路径、内部标识和原有偏好不变。
2. 对用安装助手安装的旧版，先运行 `status`，沿用原先的安装父目录和参数。新版助手按固定路径检查旧收据、应用文件和快捷方式。核对通过后才会改用新名称。Windows 同步更新开始菜单快捷方式，Linux 沿用原桌面文件标识并更改显示名。
3. 收据不匹配、存在同名文件、旧入口缺失或已有文件被改动时，保留现场并说明冲突。手动安装的旧版由用户管理。不要代替用户删除旧程序、修改系统授权或移走用户文件。
4. 安装后再次运行 `status`。确认名称为 **Hard-working Hamster**，版本为 `0.3.1`。每次运行的真实键名选项默认关闭。

Mac 只对正在运行的版本检查输入监控。用户希望排查时，按 [README](README.md#mac-输入监控已打开仍然无法联动) 核对设置和应用路径。在应用已退出时，`open -n "/当前路径/Hard-working Hamster.app" --args --setup-input` 可以直接打开引导窗口。不要自动批准权限。重置会撤销旧授权，不能当作日常安装步骤。

## 系统和文件名

下表列出 [0.3.1 发布页](https://github.com/jerseybeyondlimit/hard-working-hamser/releases/tag/v0.3.1)对应的五个文件名。选择与系统和处理器匹配的一项。若缺少对应文件，用本次源码构建，不要换用旧版压缩包。

| 系统 | 识别方式 | 发布资产 |
| --- | --- | --- |
| macOS Apple 芯片 | `arm64` | `Hard-working-Hamster-0.3.1-macos-arm64.zip` |
| macOS Intel | `x86_64` | `Hard-working-Hamster-0.3.1-macos-x86_64.zip` |
| Windows x64 | `AMD64` / `x86_64` | `Hard-working-Hamster-0.3.1-windows-x86_64.zip` |
| Linux 64 位 Intel / AMD | `x86_64` | `Hard-working-Hamster-0.3.1-linux-x86_64.tar.gz` |
| Linux 64 位 ARM | `aarch64` / `arm64` | `Hard-working-Hamster-0.3.1-linux-arm64.tar.gz` |

本批 Mac 动态库要求 macOS 15 或更新版本。Linux x64 和 ARM64 的 glibc 分别需要 2.34 和 2.39 或更新版本。选包前请核对[平台条件](docs/BUILD.md)，源码构建也需要与本机兼容的依赖。

- macOS 的安装路径为 `~/Applications/Hard-working Hamster.app`。本机构建版使用本地临时签名，尚无 Developer ID 公证。公开下载的版本被系统阻止时，说明签名状态。保留 Gatekeeper 和隔离属性，优先使用用户信任的源码在本机构建。
- Windows 的安装路径为 `%LOCALAPPDATA%\Programs\Hard-working Hamster`，默认创建当前用户开始菜单的 `Hard-working Hamster.lnk`。便携包内的 `Hard-working Hamster.exe` 和旁边的 `Lib`、`DLLs` 等文件必须一起保留。
- Linux 的安装路径为 `~/.local/opt/Hard-working Hamster`。应用菜单入口默认位于 `~/.local/share/applications/io.deskrat.DeskRat.desktop`，支持 `XDG_DATA_HOME`。依赖检查见 [构建说明](docs/BUILD.md)。若没有图形会话，只做 `--no-start` 安装与自检，并在交付中说明没有打开桌面窗口。

## 手动安装

在 [Releases](https://github.com/jerseybeyondlimit/hard-working-hamser/releases/latest) 的 **Assets** 里下载上表对应的压缩包和同名 `.sha256` 到同一空目录。无需 Python 或 uv。确认校验文件指向相同的文件名，并用系统命令核对 SHA-256。结果不一致立即停止。只解压到全新临时目录，确认只包含预期的应用与相对路径，保留原有文件。手动安装不使用脚本收据，之后也要按手动方式更新或卸载。

- **macOS** 使用 `shasum -a 256 -c 文件名.zip.sha256`。使用归档实用工具或 `ditto -x -k` 保留应用符号链接。用 `codesign --verify --deep --strict "Hard-working Hamster.app"` 检查完整性。将应用放到没有同名项目的 `~/Applications`，运行 `"$HOME/Applications/Hard-working Hamster.app/Contents/MacOS/Hard-working Hamster" --self-test` 自检，通过后用 `open "$HOME/Applications/Hard-working Hamster.app"` 启动。
- **Windows** 在 PowerShell 里用 `Get-FileHash -Algorithm SHA256 -LiteralPath .\Hard-working-Hamster-0.3.1-windows-x86_64.zip` 计算摘要，与校验文件的完整 64 位十六进制值比较。通过后用 `Expand-Archive` 解压，保留整个 `Hard-working Hamster` 目录，放入当前用户程序目录。根据用户要求创建指向 `Hard-working Hamster.exe` 的快捷方式。在解压后的应用目录执行 `Start-Process -FilePath ".\Hard-working Hamster.exe" -ArgumentList '--self-test' -Wait -PassThru` 检查退出码，再启动应用。
- **Linux** 在下载目录执行 `sha256sum -c 文件名.tar.gz.sha256`，用 `tar -tzf` 先检查内容，再将目录完整解压到用户可写位置。保留可执行位，运行 `"./Hard-working Hamster/Hard-working Hamster" --self-test` 再正常启动。可以参照 [安装器](tools/install.py) 的 `shortcut` 函数创建桌面入口。

## 完成交付

报告安装来源、系统和架构、版本、应用路径以及自检结果。区分「已通过离屏自检」「已看见窗口」和「已验证跨应用联动」。没有实际验证的项目不要写成通过。在 macOS 上提醒用户可以右键选择「允许键鼠联动…」。默认保留装饰特效，不代替用户开启真实键名、录制屏幕或输入密码。

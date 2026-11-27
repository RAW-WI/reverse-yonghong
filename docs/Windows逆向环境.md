# Windows 逆向环境（2026-11-22 安装）

这份文档记录本机（Windows 10 Pro 19045 / AMD64）按 Mac 上 [macOS 本地环境记录](Mac本地环境.md) 的
「核心逆向链」对齐安装的结果，以及 Windows 与 macOS 的差异和已知坑。

> 范围：JDK + Ghidra + Rizin + CFR + REA + Playwright + Reqable/Bruno + Python
> 逆向库。**未安装**：Docker/WSL2、Android/iOS 工具、Wireshark/mitmproxy、
> rz-ghidra 插件、Capstone/Zydis 命令行（原因见文末）。

## 1. 已安装

全部通过 scoop（用户级，无需管理员）或 npm 安装：

| 工具 | 版本 | 位置 / 命令 |
|---|---|---|
| OpenJDK (Temurin) | 25.0.5.1 LTS | `%USERPROFILE%\scoop\apps\temurin25-jdk\current`（`JAVA_HOME` 已设） |
| Ghidra | 12.2 | `%USERPROFILE%\scoop\apps\ghidra\current`（`GHIDRA_INSTALL_DIR` 已设） |
| Rizin | 0.9.1 | `rizin`（`%USERPROFILE%\scoop\apps\rizin\current`） |
| CFR | 0.152 | `cfr`（`%USERPROFILE%\scoop\apps\cfr\current\cfr.jar`） |
| REA (rea-agents) | 6.9.0 | npm 全局；已注册为 Claude Code MCP `rea` |
| Playwright Chromium | 156.0.8078.4 (v1248) | `%LOCALAPPDATA%\ms-playwright` |
| Reqable | 3.3.14 | 开始菜单 / scoop |
| Bruno | 4.3.0 | 开始菜单 / scoop |
| Python | 3.15.2 | `%USERPROFILE%\scoop\apps\python\current` |
| Node.js | 24.22.3 | fnm（`scoop\apps\fnm\current\aliases\default`） |
| Google Chrome | 158.x | 系统已装 |

Python 逆向库（pip）：

```
capstone 5.0.9 · pefile 2024.8.26 · pyelftools 0.33
lief 1.0.0 · z3-solver 5.4.1.0 · dnfile 0.18.0
```

## 2. 实测结果

| 检查 | 结果 |
|---|---|
| `java -version` | Temurin 25.0.5.1 ✅ |
| `analyzeHeadless.bat` | 正常打印用法 ✅ |
| `rizin -v` / `pd` 反汇编 | `rizin 0.9.1 @ windows-x86-64` ✅ |
| `javac` + `cfr Smoke.class` | 反编译出源码 ✅ |
| Playwright 启动 + 截图 | Chromium 156.0.8078.4 ✅ |
| `rea mcp doctor` | server 6.9.0、255 tools、request-flow ok ✅ |
| REA -> Ghidra provider | configured/available，Ghidra 12.2 ✅ |
| `vdbi build`（无元素 spec） | build + verify 通过（`page_roundtrip: true`）✅ |
| `vdbi build`（真实页面） | ⚠️ 需要 `bihome` 组件模板，见 §4.2 |

## 3. 使用方式

安装后**新开一个终端**（`JAVA_HOME`、`GHIDRA_INSTALL_DIR`、scoop shims 才会进入
PATH）。当前已开的终端可临时执行：

```powershell
$env:JAVA_HOME="$env:USERPROFILE\scoop\apps\temurin25-jdk\current"
$env:GHIDRA_INSTALL_DIR="$env:USERPROFILE\scoop\apps\ghidra\current"
$env:Path="$env:JAVA_HOME\bin;$env:Path"
```

常用命令：

```powershell
java -version
rizin -v
cfr C:\abs\path\Some.class            # 注意：Windows 上必须传绝对路径，见 §4.4
ghidraRun                             # Ghidra GUI
& "$env:GHIDRA_INSTALL_DIR\support\analyzeHeadless.bat" ...
rea doctor
rea mcp doctor
```

REA 已写入 `~/.claude.json` 的 `mcpServers.rea`，并把 skill 安装到
`~/.claude/skills/reverse-engineer-anything`。**重启 Claude Code 后**
才会出现 `mcp__rea__*` 工具。

注册命令使用稳定路径（不是 fnm 的临时 shell 目录）：

```
C:/Users/yingwi/scoop/apps/fnm/current/aliases/default/node.exe
  .../node_modules/rea-agents/scripts/rea.mjs mcp
```

## 4. Windows 与 macOS 的差异 / 已知坑

### 4.1 `python` / `python3` 被 Windows 商店存根挡住

`%LOCALAPPDATA%\Microsoft\WindowsApps\python.exe`（0 字节 App Execution Alias）
在 PATH 中排在 scoop 前面，直接运行会报 `No installed Pythons found!`。
该存根受系统保护，普通权限无法删除/改名。

**修复（一次性，推荐）**：设置 → 应用 → 高级应用设置 → 应用执行别名 →
关闭 `python.exe` 和 `python3.exe`。之后 `python` / `python3` 即指向 scoop 3.15。

**临时替代**：用 `py`（不受影响）：

```powershell
py -m pip --version
cd vdbi_tool; $env:PYTHONPATH='.'; py -m vdbi.cli --help
```

### 4.2 `vdbi build` 需要 bihome 的组件模板

`vdbi_tool/vdbi/build.py` 的 `DEFAULT_BIHOME` 写死为 macOS 路径
`/Applications/vividimeBI/vividime/bihome`。真实页面要用到
`dashboard/__component__` 下的元素模板（文字/表格/图表），Windows 上默认没有。

把 Mac（或任意 vividime 安装）里的 `bihome` 目录拷到本机，例如
`C:\Users\yingwi\vividime-bihome`，然后：

```powershell
py -m vdbi.cli build spec.json -o out.jar --bihome C:\Users\yingwi\vividime-bihome
py -m vdbi.cli verify out.jar
```

`data.mode = "live"` 的 spec 在构建时不需要连数据库；非 live 且带 `data.sql`
的 spec 需要本地 MySQL（当前未装 Docker，见 §4.3）。

### 4.3 没有 Docker / WSL2 / 本地 MySQL

本机未启用 WSL2，安装 Docker Desktop 需要管理员权限且通常要重启，本次按选择跳过。
因此 `data.sql` 取数、`vdbi import`、`mysql_query()` 都不可用。
交付工厂的路径不受影响：只产出 jar，由用户手动导入。

需要时再装 Docker Desktop，并按 [macOS 本地环境记录](Mac本地环境.md) 起 `local-mysql84` 容器。

### 4.4 CFR 在 Windows 上要用绝对路径

CFR 0.152 对 Windows 相对路径处理有 bug，`cfr Smoke.class` 会报
`No such file Smoke.class`。用绝对路径即可：

```powershell
cfr C:\abs\path\Smoke.class
java -jar "$env:USERPROFILE\scoop\apps\cfr\current\cfr.jar" C:\abs\path\Smoke.class
```

### 4.5 Playwright 浏览器下载走国内镜像

官方 `cdn.playwright.dev` 本机经常 `ECONNRESET`，改用 npmmirror：

```powershell
$env:PLAYWRIGHT_DOWNLOAD_HOST='https://cdn.npmmirror.com/binaries/playwright'
$env:PYTHONPATH='.'
node "$env:USERPROFILE\scoop\apps\fnm\current\aliases\default\node_modules\rea-agents\node_modules\playwright-core\cli.js" install chromium
```

已下载到 `%LOCALAPPDATA%\ms-playwright`。自己写截图脚本时可以直接用系统 Chrome
（`executablePath: 'C:/Program Files/Google/Chrome/Application/chrome.exe'`），
也可以用上面的 Playwright Chromium。

### 4.6 未安装的组件（与 Mac 一致或有替代）

| 组件 | 状态 | 说明 |
|---|---|---|
| rz-ghidra (`pdg`) | 未装 | 官方只发源码，Windows 无预编译；用 Ghidra 自带反编译器替代 |
| Capstone `cstool` | 未装 | 只有源码/包管理构建；已装 Python `capstone 5.0.9`，命令行可用 `rizin`/`rasm2` 替代 |
| Zydis `ZydisInfo` | 未装 | 无 Windows 预编译；x86 反汇编用 Rizin/Ghidra |
| Xcode / LLDB / otool / Instruments | 不适用 | Apple 专属；Windows 用 WinDbg（本机已有 MCP）、Ghidra、Rizin |
| Docker / WSL2 | 未装 | 见 §4.3 |
| Android (jadx/apktool/adb) / Frida / mitmproxy / Wireshark | 未装 | Mac 上也没有；需要时 `scoop install jadx apktool adb mitmproxy wireshark` |

## 5. 文件备份

REA 写入 Claude 配置前的备份：`%USERPROFILE%\.claude.json.rea.backup`。
如需回滚 MCP 注册，恢复该文件即可。

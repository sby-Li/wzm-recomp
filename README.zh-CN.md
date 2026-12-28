# Warzone Mobile 重编 · 中文改版

[English](README.md) | **简体中文**

> **改编声明**：本仓库改编自 **Warzone Mobile Recompiled**（作者 **DevCatLink** /
> [Warzone-Mobile-Recompiled](https://github.com/Warzone-Mobile-Recompiled)，从 **WZM-RC62**
> 起步，当前源码树已同步至上游最新的 **WZM-RC66**）。改编与维护使用 **OpenAI Codex**；
> 启动器与游戏内界面重做为**明日方舟（Arknights）风格**。本仓库不是上游官方项目，与原作者及
> Activision 均无关联或背书关系；若原作者对署名或分发方式有异议，会立即配合调整。

为《使命召唤：战区手游 3.10》社区保存项目，使用 Lab 模组，官方服务器已关闭后，可以带机器人离线游玩：

- **PC（Windows）**：将安卓游戏静态重编译为原生 Windows 程序，支持键盘 + 鼠标和手柄，具备 PC 风格菜单和图形设置；界面已由本改编版改为明日方舟风格。
- **源码**：本仓库是 PC 版（Windows）的工具链源码与干净工具包；Android 版请参见[上游项目](https://github.com/Warzone-Mobile-Recompiled/wzm-releases)。

本工具包支持本地对战机器人（多人模式和大逃杀）、装备配置和干员，并支持按 IP 地址托管或加入游戏。

> 这里不分发任何游戏文件。你需要自己一套 Warzone Mobile 3.10 Lab 模组（`.apks`）。
> PC 版是基于你的电脑上的它构建的。游戏内容是从游戏自有服务器下载的。与动视无任何关联。

## 效果展示

![界面预览](docs/media/preview.gif)

| 启动器（黑黄战术风） | WZM 作战终端（主菜单） |
|---|---|
| ![启动器](docs/media/01-launcher.jpg) | ![WZM 作战终端](docs/media/02-main-menu.jpg) |
| **电脑设置（F10）** | **游戏内设置** |
| ![电脑设置](docs/media/03-pc-settings.jpg) | ![游戏内设置](docs/media/04-game-settings.jpg) |

> 截图均来自本改编版（WZM-RC66）实际运行画面；界面为明日方舟风格。

## PC（Windows）

### 你需要

- Windows 10 / 11，64 位；
- 配备 Vulkan 的 GPU；
- 安装时约需 10 GB 可用空间，游戏内容需约 16 GB；
- 你的《战区手游 3.10 Lab》`.apks`。

### 安装

1. 从 [Releases](https://github.com/sby-Li/wzm-recomp/releases/tag/WZM-RC66-cn-ark) 下载 `WZM-RC66-CN-ARK-Clean-Toolkit.zip` 并解压到任意位置。
2. 启动 `WZM Launcher.exe`。
3. 把你的 `.apks` 放到启动器上（或点击浏览），然后点击「安装」。安装包含三个步骤：
   - 编译器（约 1 GB，仅下载一次）；
   - 构建游戏（用你的 `.apks` 在本机编译，20–60 分钟，视 CPU 而定）；
   - 下载游戏内容（从游戏自有服务器，约 16 GB）。
4. 点击「开始游戏（Play）」。

游戏内按 **F10** 打开 PC 设置（图形、鼠标、按键、手柄）。

> 每一步的截图、键位表与常见问题（中文输入法、DEV ERROR 10486、硬盘占用等）见
> **[docs/INSTALL.zh-CN.md](docs/INSTALL.zh-CN.md) 图文安装教程**。

### 关于更新与升级

- 本工具包已与上游 **WZM-RC66** 同步（上游 2026-12-28 发布）。**不要**用上游的
  `WZM-RC66.zip` 直接覆盖你已改过明日方舟 UI 的安装目录，否则界面会被换回官方原版。
- 本包**不包含** `wzm.exe`、`libgame.so`、APK/APKS、游戏内容，也不包含 PGO 画像
  （`tools/wzm.profdata`）、冬季地图转换数据（`runtime/winter/*`）与游戏菜单截图
  （`runtime/menu_bg/menu_bg.rgba`）。游戏本体由启动器用**你自己的** `.apks` 在本机生成。

## 本改编版改了什么

- **界面**：启动器与游戏内菜单重做为**明日方舟（Arknights）风格**——深色战术面板、克制的
  橙/青点缀色、窄体字与硬朗几何排版。
- **中文**：新增本中文 README 与中文说明；英文 README 保留。
- **开源整理**：只收录可公开的源码与文档；排除所有二进制、APK、构建产物与个人路径；新增
  MIT 许可、第三方许可声明与 CI 仓库守卫。
- **署名**：首页与文档显著标注上游项目、作者 **DevCatLink**，以及 AI 协作 **OpenAI Codex**。

## 从源码构建

```text
# Windows（需要 llvm-mingw + Python 3.10+）
py build.py --game path\to\libgame.so --toolchain path\to\llvm-mingw --out build

# Linux（需要 clang、lld、llvm-objdump 与 SDL2 开发包）
python3 build.py --game libgame.so --out build-linux
```

完整依赖、选项（`--opt` / `--pgo` / `--extra` / `--release`）与环境变量见
[docs/BUILDING.md](docs/BUILDING.md)；架构见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)；
性能说明见 [docs/PERFORMANCE.md](docs/PERFORMANCE.md)。

## 许可与合规

- 项目代码采用 **MIT 许可证**（见 [LICENSE](LICENSE)）；随附第三方组件保留各自许可
  （astcenc Apache-2.0，AMD FidelityFX FSR/FSR4 SDK MIT），详见
  [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
- 你必须拥有该游戏的合法副本。本仓库不包含任何游戏文件、密钥或解密/转储工具，也不包含
  游戏代码与游戏数据；请勿在 issue 中索要 APK、`libgame.so` 或内存转储。
- 详见 [docs/COMPLIANCE.md](docs/COMPLIANCE.md) 与 [docs/CREDITS.md](docs/CREDITS.md)。

## 贡献者

- **sby-Li** — 本改编版维护者（[github.com/sby-Li](https://github.com/sby-Li)）
- **DevCatLink（Takeru）** — 上游 *Warzone Mobile Recompiled* 作者（[github.com/DevCatLink](https://github.com/DevCatLink)）
- **OpenAI Codex** — AI 编程协作：改编、中文文档、仓库整理与发布

## 致谢

- 上游项目：[Warzone Mobile Recompiled](https://github.com/Warzone-Mobile-Recompiled/wzm-releases)
  及其作者 **DevCatLink**；本仓库从 **WZM-RC62** 起步，当前源码树与上游 **WZM-RC66** 同步。
- 完整中英文署名与来源说明：[docs/CREDITS.md](docs/CREDITS.md)。

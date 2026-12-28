# WZM Recomp（中文）

[English](README.md) | **简体中文**

> ## 来源说明 / 改编声明
>
> 本仓库是 **Warzone Mobile Recompiled** 的**改编版（fork）**，最初基于 **WZM-RC62**、当前代码树已与上游最新的 **WZM-RC66** 同步，
> 原作者为 **DevCatLink** / [Warzone-Mobile-Recompiled](https://github.com/Warzone-Mobile-Recompiled)
> 组织（上游发布页：[WZM-RC62](https://github.com/Warzone-Mobile-Recompiled/wzm-releases/releases/tag/WZM-RC62)，最新 [WZM-RC66](https://github.com/Warzone-Mobile-Recompiled/wzm-releases/releases/tag/WZM-RC66)）。
>
> - **改编方式**：使用 **OpenAI Codex** 在上游源码基础上完成改编与维护（从 RC62 起步，现为 RC66 同源）。
> - **界面改动**：启动器与游戏内界面已重做为 **明日方舟（Arknights）风格**——深色战术面板、
>   克制的点缀色、窄体字与硬朗几何排版。
> - 本仓库**不是**上游官方项目，与原作者及 Activision 均无关联或背书关系。原项目的全部
>   功劳归 **DevCatLink** 所有；若原作者希望调整署名方式、改名或撤下仓库，我们会立即配合。

将 **《使命召唤：战区手游》（Call of Duty: Warzone Mobile）3.10**（Lab / `wzm310x` 构建）
从 AArch64 Android **静态重编译**为原生 x86-64 PC 程序的工具链。

本仓库只包含**工具链**，不分发游戏。与 Savage Wind / NX2navi 采用相同的静态重编译模式：

- 仓库内**不含任何游戏代码与游戏数据**；
- 它把你**自己合法拥有**的 `libgame.so`（从你自己安装的游戏中提取）翻译为 C 源码，编译为原生
  可执行文件，并链接一个代替 Android 的运行时（Vulkan、音频、输入、网络等）；
- 由游戏生成的一切——翻译出的 C 文件、目标文件、`wzm.exe`、APK、游戏内容——都必须留在本地，
  **不得提交到仓库或公开分享**。

当前状态：**候选发布版 WZM-RC66**。完整更新记录见 [RELEASE-NOTES.txt](RELEASE-NOTES.txt)，
详细文档见 [docs/](docs)。

---

## 本改编版的变化

| 项目 | 说明 |
|---|---|
| 中文文档 | 新增本中文 README，保留英文原版 README；关键文档提供中文导读 |
| 界面重做 | 启动器与游戏内菜单改为**明日方舟风格**：深灰/黑战术底色、细线分隔、斜切角、低饱和点缀色（橙/青）、等宽数字信息栏 |
| 署名透明 | 首页与文档显著标注上游项目、原作者 DevCatLink 以及改编所用的 Codex |
| 发布整理 | 只收录可公开的源码与文档；排除所有二进制、APK、构建产物与个人路径；新增 LICENSE、合规声明与 CI 仓库守卫 |

## 功能亮点（RC66 基础）

- **用你自己的安装包离线构建**：启动器从你提供的 `.apks` 中提取库文件，本地翻译并编译
  （首次构建约 2–2.5 CPU 小时），随后从游戏自有服务器拉取串流内容。
- **像普通 PC 游戏一样运行**：原生 Vulkan 渲染、无边框窗口、FSR 超分、帧生成、录制、
  手柄与键鼠绑定（默认 Modern Warfare II 键位）、游戏内「高级图形」设置菜单。
- **离线游玩**：机器人对战、DMZ、单人 / 生存以及私人房间，不依赖早已下线的官方后端。
- **局域网 / 私人联机**：支持 PC 到 PC 的私网对战（`wzmnet.c`，密码保护房间）。
- **仓库内没有任何专有二进制或游戏资源**：只有翻译器、运行时与工具。

> 翻译管线是逐字节等价的：完整开发树中的差分测试会对同一输入分别运行 ARM64 与 x86-64
> 代码并比较结果（数十亿次断言，0 失败）。这些测试不在此源码快照内；验证思路见
> [docs/DESIGN-NOTES.md](docs/DESIGN-NOTES.md)。

## 下载（干净工具包）

不想自己从源码构建？在 [Releases](https://github.com/sby-Li/wzm-recomp/releases/tag/WZM-RC66-cn-ark)
下载 **`WZM-RC66-CN-ARK-Clean-Toolkit.zip`**（约 49 MB）——源码快照 + `WZM Launcher.exe` + AMD 官方
签名运行库 DLL。它**不包含**任何游戏文件或游戏衍生数据（无 `wzm.exe`、无 APK、无 PGO 画像、无冬季
地图转换数据、无游戏菜单背景截图）；游戏本体由启动器用**你自己的** `.apks` 在本机编译生成。

## 快速开始

```text
# Windows（需要 llvm-mingw + Python 3.10+，或使用官方打包的构建器）
py build.py --game path\to\libgame.so --toolchain path\to\llvm-mingw --out build

# Linux（需要 clang、lld、llvm-objdump 与 SDL2 开发包）
python3 build.py --game libgame.so --out build-linux
```

完整说明（依赖、`--opt` / `--pgo` / `--extra` / `--release` 选项、环境变量与整体流程）见
[docs/BUILDING.md](docs/BUILDING.md)；架构说明见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

## 仓库结构

```text
build.py                 端到端构建脚本（反汇编 -> 翻译 -> 并行编译 -> 链接）
recomp_lab/              运行时内嵌的 Lua 脚本（离线驱动、图形菜单、各模式）
runtime/                 可移植运行时：加载器、CPU/NEON 辅助、Android/Vulkan/音频/窗口适配层
  rt.c / rt.h            客机加载、重定位、调度器、间接调用缓存、FP/NEON 辅助
  main.c                 启动流程、运行时设置、进程/线程初始化
  shims_window.c         Win32 窗口、原始鼠标输入、键鼠到手柄的映射
  shims_vulkan.c         Vulkan 设备/交换链、呈现、GPU 特性检测
  shims_io.c             bionic 风格文件描述符、资源访问、管道、stat/dirent
  shims_android.c        ALooper、AAssetManager、ANativeWindow、AAudio、传感器、dlopen/dlsym
  shims_audio.c          音频后端与混音桥接
  shims_pthread.c        pthread/信号量/TLS/原子操作桥接
  shims_libc.c           libc/libm/字符串辅助
  shims_misc.c           fortify 字符串函数、fnmatch、网络原语
  wzmnet.c               局域网/私网联机（纯 C 实现 X25519 + secretbox）
  lab_offline.c          离线 / Lab 运行时钩子（机器人、DMZ、各模式）
  gfx_settings.c         图形设置与帧率节流
  record.c               引擎内视频编码管线
  jni.c                  模拟 JNI 层
  astc/, astc_gpu/       ASTC/BC7 解码器（Apache-2.0 / BSD）
  fsr/, fsr4/, ffx_sdk/  AMD FidelityFX 超分 / 帧生成 SDK（MIT）
tools/                   翻译器与构建工具
  arm64rec.py            ARM64 -> C 翻译式重编译
  elfmodel.py            ELF / eh_frame / 重定位读取器
  builder.py             构建编排辅助
  make_release.py        发布打包
  update.py              更新 / 内容辅助
  launcher/wzm_launcher.c  原生启动器界面与设置编辑器
  android/, weapons452/  配套工具与生成的资源表
docs/                    架构、构建、性能、合规与中文导读
```

## 合规与许可

- 本项目代码采用 **MIT 许可证**（见 [LICENSE](LICENSE)）。
- 随附的第三方组件保留各自许可证：**astcenc**（Apache-2.0）、**AMD FidelityFX FSR / FSR4 /
  Frame Generation SDK**（MIT），详见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
- 你必须拥有该游戏的合法副本。本仓库不包含任何游戏文件、密钥或解密/转储工具。请勿在
  issue 中索要 APK、`libgame.so` 或内存转储，详见 [docs/COMPLIANCE.md](docs/COMPLIANCE.md)。
- 上游 *Warzone Mobile Recompiled* 仓库未声明开源许可证；本改编版仅用于学习与个人存档目的，
  如原作者有异议会立即配合调整。

## 参与贡献

欢迎问题报告、文档修正与聚焦的 PR，请先阅读 [CONTRIBUTING.md](CONTRIBUTING.md)。请勿在
issue 或 PR 中附带游戏二进制或生成的代码。

## 致谢

- **上游项目**：*Warzone Mobile Recompiled* —— 作者 **DevCatLink** 及贡献者
  （<https://github.com/Warzone-Mobile-Recompiled>，发布页
  <https://github.com/Warzone-Mobile-Recompiled/wzm-releases>）。本仓库最初基于 **WZM-RC62**
  版本、当前源码树与上游 **WZM-RC66** 同步，并用 **OpenAI Codex** 改编。
- **本改编版（sby-Li）**：简体中文文档、明日方舟风格界面重做、仓库整理与发布打包。
- 内置第三方组件见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
- 完整中英文署名与来源说明：[docs/CREDITS.md](docs/CREDITS.md)。

# UI 风格说明 · Arknights-inspired restyle

本改编版把**启动器**与**游戏内 PC 界面**从官方原版风格重做为**明日方舟（Arknights）风格**的
视觉语言。改动属于本 fork 的 UI 层（`tools/launcher/wzm_launcher.c`、`recomp_lab/*.lua`、
`runtime/` 内的界面渲染与着色器），不改变游戏逻辑与存档格式。

## 设计语言 / Design language

| 元素 | 做法 |
|---|---|
| 底色 | 深灰／近黑战术面板（低明度中性灰），大面积留白与细线分隔 |
| 点缀色 | 克制的橙色 + 青色强调，仅用于选中态、数值与关键按钮 |
| 字体 | 窄体无衬线标题 + 等宽数字，信息密度高、对齐严格 |
| 几何 | 硬朗直角与斜切角、细描边卡片、标签式小标题（类似罗德岛终端 UI） |
| 反馈 | 高亮条、细进度线、状态标签（ENABLED / LOCKED）代替大色块 |

## 涉及位置

- `tools/launcher/wzm_launcher.c` — 启动器（安装、设置、Controls、修复、内容下载）的布局、
  配色、控件绘制与字体层级。
- `recomp_lab/wzmGraphics.lua` — 游戏内「高级图形」设置菜单；`recomp_lab/defaultLua.lua` 等
  Lua 界面脚本的文案、配色与排版。
- `runtime/` — 菜单背景绘制与叠加层样式；菜单背景图（`menu_bg.rgba`）为游戏美术素材，
  **不随本仓库或 Release 分发**，缺失时自动回退到 3D 场景。

## 英文 / English summary

The launcher and in-game PC menus in this fork are restyled in an **Arknights-inspired** look:
dark tactical panels, restrained orange/teal accents, condensed headings with tabular numerals,
thin rules and angular geometry. The change lives in the UI layer only; gameplay logic and save
formats are untouched.

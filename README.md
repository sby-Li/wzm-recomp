# WZM Recomp

**English** | [简体中文](README.zh-CN.md)

> ## Attribution / fork notice
>
> This repository is an **adapted fork** of **Warzone Mobile Recompiled** — specifically
> started from its **WZM-RC62** release and now tracking **WZM-RC66** — by **DevCatLink** / the
> [Warzone-Mobile-Recompiled](https://github.com/Warzone-Mobile-Recompiled) organisation
> (upstream releases: [WZM-RC62](https://github.com/Warzone-Mobile-Recompiled/wzm-releases/releases/tag/WZM-RC62),
> latest [WZM-RC66](https://github.com/Warzone-Mobile-Recompiled/wzm-releases/releases/tag/WZM-RC66)).
>
> - **Adapted with OpenAI Codex**: the fork started from the upstream RC62 source and the
>   current tree already tracks upstream **WZM-RC66**; it is maintained using Codex.
> - **UI restyled**: the launcher and in-game interface have been redesigned in an
>   **Arknights-style (明日方舟风格)** look — dark tactical panels, restrained accent
>   colours, condensed typography and angular geometry.
> - This is **not** the upstream project and is not endorsed by or affiliated with its
>   author or Activision. All credit for the original work belongs to **DevCatLink**;
>   code in this fork keeps the upstream authorship and credits in mind. If the upstream
>   author prefers different attribution, a rename or a takedown, we will comply promptly.

Static recompilation of **Call of Duty: Warzone Mobile 3.10** (the "Lab" / `wzm310x` build)
from AArch64 Android to native x86-64 PC code.

This repository is a **toolkit**, not a game distribution. In the spirit of the
Savage Wind / NX2navi static-recompilation model:

- it contains **no game code and no game data**;
- it turns **your own** `libgame.so` (extracted from a copy of the game you legally own)
  into C source, compiles it into a native executable, and links it against a runtime
  that stands in for Android, Vulkan, audio, input and networking;
- anything generated from the game — the translated C files, object files, `wzm.exe`,
  APKs, content — must stay on your machine and **must not be committed or published**.

Status: **release candidate WZM-RC66**. See [RELEASE-NOTES.txt](RELEASE-NOTES.txt) for the
full change history and [docs/](docs) for details.

---

## Screenshots

![UI preview](docs/media/preview.gif)

| Launcher (black/yellow tactical) | WZM Operations Hub (main menu) |
|---|---|
| ![Launcher](docs/media/01-launcher.jpg) | ![Main menu](docs/media/02-main-menu.jpg) |
| **PC Settings (F10)** | **In-game settings** |
| ![PC settings](docs/media/03-pc-settings.jpg) | ![In-game settings](docs/media/04-game-settings.jpg) |

> Captured from this fork (WZM-RC66) running for real; UI restyled after Arknights.

## Highlights (RC66)

- **Install from your own copy**: the launcher extracts the libraries from your `.apks`,
  translates and compiles them locally (first build is CPU-bound, roughly 2–2.5 CPU-hours),
  then fetches the streamed content from the game's own servers.
- **Runs as a normal PC game**: native Vulkan renderer, borderless window, FSR upscaling,
  frame generation, recording, controller and keyboard+mouse bindings (Modern Warfare II
  defaults), in-game *Advanced Graphics* menu.
- **Offline play**: bots, DMZ, single-player/survival and private matches without the
  original (now retired) backend.
- **LAN / private multiplayer** between PCs, and a REPL-free launcher UI with install,
  settings and repair tools.
- **No proprietary binaries or game assets in this repository** — only the translator,
  runtime and tools.

> The translation pipeline is byte-exact: the differential test suites in the full dev
> tree compare ARM64-built and x86-64-built code on the same inputs (billions of checks,
> 0 failures). They are not part of this snapshot; see `docs/DESIGN-NOTES.md` for a
> summary of the verification approach.

## Download (clean toolkit package)

Prefer not to build from source? Grab the ready-to-run **clean toolkit package** from
[Releases](https://github.com/sby-Li/wzm-recomp/releases/tag/WZM-RC66-cn-ark):
`WZM-RC66-CN-ARK-Clean-Toolkit.zip` (~49 MB) — source snapshot, `WZM Launcher.exe` and AMD's
signed FidelityFX runtime DLLs. It contains **no game files or game-derived data** (no
`wzm.exe`, no APK, no PGO profile, no converted map data, no game menu screenshot); the
launcher builds the game locally from your own `.apks`.

## Quick start

```text
# Windows (needs llvm-mingw + Python 3.10+, or use the bundled builder)
py build.py --game path\to\libgame.so --toolchain path\to\llvm-mingw --out build

# Linux (needs clang, lld, llvm-objdump and SDL2 dev packages)
python3 build.py --game libgame.so --out build-linux
```

See [docs/BUILDING.md](docs/BUILDING.md) for requirements, options (`--opt`, `--pgo`,
`--extra`, `--release`), environment switches and the end-to-end pipeline. See
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for how the pieces fit together.

## Repository layout

```text
build.py                 end-to-end build driver (disassemble -> translate -> compile -> link)
recomp_lab/              Lua scripts embedded by the runtime (offline driver, graphics menu, modes)
runtime/                 portable runtime: loader, CPU/NEON helpers, Android/Vulkan/audio/window shims
  rt.c / rt.h            guest loader, relocations, dispatcher, indirect-call cache, FP/NEON helpers
  main.c                 boot sequence, runtime settings, process/thread setup
  shims_window.c         Win32 window, raw mouse input, keyboard+mouse -> controller mapping
  shims_vulkan.c         Vulkan device/swapchain, presentation, GPU feature detection
  shims_io.c             bionic-style file descriptors, assets, pipes, stat/dirent
  shims_android.c        ALooper, AAssetManager, ANativeWindow, AAudio, sensors, dlopen/dlsym
  shims_audio.c          audio backend, mixer bridge
  shims_pthread.c        pthread/semaphore/TLS/atomics bridge
  shims_libc.c           libc/libm/string helpers
  shims_misc.c           fortified string functions, fnmatch, networking primitives
  wzmnet.c               LAN/private game networking (X25519 + secretbox, pure C)
  lab_offline.c          offline/Lab runtime hooks (bots, DMZ, modes)
  gfx_settings.c         graphics settings + frame pacing
  record.c               in-engine video encoder pipeline
  jni.c                  emulated JNI layer
  shims_*.inc, *.h       kernel-level modules and generated tables
  astc/, astc_gpu/       ASTC/BC7 decoders (BSD/Apache-2.0)
  fsr/, fsr4/, ffx_sdk/  AMD FidelityFX upscaling/frame-generation SDK (MIT)
tools/                   translator and build helpers
  arm64rec.py            ARM64 -> C translating recompiler
  elfmodel.py            ELF / eh_frame / relocation reader
  builder.py             build orchestration helpers
  make_release.py        release packaging
  update.py              update/content helpers
  code_patches.txt       instruction-level patches applied to the private copy read by the translator
  hooks.txt, hot_functions.txt, slow_files.txt, known_entries.txt   build hints
  launcher/wzm_launcher.c  native launcher UI and settings editor
  android/               companion Android tooling
docs/                    architecture, building, performance, compliance notes
```

## Compliance and licence

- Project code is released under the **MIT Licence** ([LICENSE](LICENSE)).
- Bundled third-party code keeps its own licence: **astcenc** (Apache-2.0),
  **AMD FidelityFX FSR / FSR4 / Frame Generation SDK** (MIT), see
  [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
- You must own a legitimate copy of the game. This project ships no game files, no keys
  and no decryption/dumping tools. Do not open issues asking for APKs, `libgame.so` or
  dumps. See [docs/COMPLIANCE.md](docs/COMPLIANCE.md).

## Credits

- **Upstream project**: *Warzone Mobile Recompiled* by **DevCatLink** and contributors —
  <https://github.com/Warzone-Mobile-Recompiled>, releases in
  <https://github.com/Warzone-Mobile-Recompiled/wzm-releases>. This fork started from the
  **WZM-RC62** release, its current source tree matches upstream **WZM-RC66**, and it is
  adapted with **OpenAI Codex**.
- **This fork (sby-Li)**: maintainer — Simplified Chinese documentation, Arknights-inspired UI
  restyle for the launcher and in-game menus, repository cleanup and release packaging.
- **OpenAI Codex**: AI coding collaborator — adaptation, Chinese documentation, repository
  cleanup and release engineering.
- Bundled third-party components: see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
- Full bilingual credit statement: [docs/CREDITS.md](docs/CREDITS.md).

## Contributing

Bug reports, documentation fixes and focused pull requests are welcome — please read
[CONTRIBUTING.md](CONTRIBUTING.md) first. Never attach game binaries or generated code
to issues or PRs.

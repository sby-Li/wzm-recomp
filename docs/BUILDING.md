# Building

`build.py` performs the whole pipeline from **your own** `libgame.so`:

```
libgame.so ──llvm-objdump──▶ libgame.dis ──arm64rec.py──▶ gen/*.c ──clang──▶ obj/*.o ──link──▶ wzm.exe
```

Nothing generated is part of this repository; keep `--out` outside the source tree
(for example `build/`), and never commit it.

## Requirements

**Windows**

- Python 3.10+ (64-bit)
- [llvm-mingw](https://github.com/mstorsjo/llvm-mingw) (`ucrt-x86_64` zip, unpacked anywhere;
  pass its folder with `--toolchain`)
- About 6 GB free space in the build directory and plenty of RAM for the large generated
  translation units (see "Memory" below).

**Linux**

- `clang`, `clang++`, `lld`, `llvm-objdump`, Python 3.10+
- SDL2 development files (Linux window/input backend)
- Example: `sudo apt install clang lld llvm libsdl2-dev python3`

## Commands

```bash
# Windows
py build.py --game E:\WZM\lib\libgame.so --toolchain C:\llvm-mingw --out E:\wzm-build

# Linux
python3 build.py --game libgame.so --out build-linux
```

Extra protected modules (optional, needed by the retail 3.10 build):

```bash
python build.py --game libgame.so --out build \
  --extra libzgslppm.so:1 --extra libvmpc.so:2
```

### Options

| Option | Meaning |
|---|---|
| `--game PATH` | Path to your `libgame.so` (required). |
| `--out DIR` | Build directory; generated C, objects and the linked executable go here (required). |
| `--toolchain DIR` | llvm-mingw root on Windows. |
| `--jobs N` | Parallel compile jobs (default: `os.cpu_count()`). |
| `--opt LEVEL` | Optimisation for generated code (default `-O2`, overridable with `WZM_OPT`). Huge functions automatically fall back to `-O1`/`-O0` when the compiler would need too much memory. |
| `--pgo MODE` | Profile-guided optimisation: `gen` (instrumented build that writes `wzm-pgo-*.profraw`), `use` (default when `tools/wzm.profdata` exists), or `off`. Also `WZM_PGO`. |
| `--release` | Release runtime (`-DWZM_RELEASE`, no development tools). Also `WZM_RELEASE=1`. |
| `--skip-translate` | Reuse existing generated C. |
| `--extra LIB.so:N` | Translate another AArch64 library from the game as module `N` (repeatable). |

### Performance tips for the build itself

- Keep the build directory on an SSD; the first build is dominated by clang compiling the
  largest generated files.
- Later builds are incremental: only changed files are recompiled.
- A PGO profile from real gameplay (`--pgo gen` run, then `--pgo use`) gives a free
  frame-rate boost of roughly 10–20% on the generated code (see `docs/PERFORMANCE.md`).
- `tools/hot_functions.txt` marks functions that get `-O2` even when `--opt` is lower.
- `tools/slow_files.txt` records files that were slow to compile in earlier runs.
- On Windows, excluding the build directory and the game folder from Defender real-time
  scanning (the launcher offers this in its "…" menu) substantially speeds up writing the
  many small generated files.

## Runtime environment switches

`wzm.exe` understands these variables (useful when running outside the launcher):

| Variable | Effect |
|---|---|
| `WZM_RUN_SECONDS` | Exit after N seconds (used by automated test runs). |
| `WZM_ROOT` | Folder that stands in for the Android file system (default `fs` next to `wzm.exe`). |
| `WZM_APKS` | APK list instead of `apk_paths.txt`. |
| `WZM_IO_LOG=1` | Log every file and asset access. |
| `WZM_JNI_QUIET=1` | Quiet JNI layer logging. |
| `WZM_ENCRYPTED=stop` | Stop on the first call into an encrypted function instead of returning 0. |
| `WZM_TRACE=1` | Trace execution. |
| `WZM_OFFLINE=1` | No network. |
| `WZM_PGO` | Same as `--pgo` for build. |

Settings live in `wzm_settings.ini` next to `wzm.exe` (written by the launcher, read live by
the game): `[display]`, `[graphics]`, `[game_graphics]`, `[input]`, `[keybinds]`, `[overlay]`,
`[perf]`, `[dvars]` and others. Keys in `[keybinds]` map the game's controller layout to
keyboard/mouse/mouse-button names; see `runtime/shims_window.c` (`KBM_ACT`) for the full list.

## Troubleshooting

- **"DEV ERROR 10486"** — content is missing or incomplete. The game needs the CDNi zones
  built from its own manifest; run the launcher's content download step with network access.
- **A build file is killed for running out of memory** — the build script already lowers
  `-O2`→`-O1`→`-O0` for the largest translation units; reduce `--jobs` to lower peak memory.
- **`[crash]` report** — the runtime prints the faulting address, guest LR and every
  thread's state. Please attach that block (and not binaries) to a bug report.
- **No keyboard input in-game / keys typing into an IME box** — switch your input method
  to English (or add an `ENG` keyboard layout) before launching; a Chinese IME eats
  `WM_KEYDOWN` as composition. Holding CapsLock works around it.

## What not to commit

`build/`, `output/`, `gen/`, `obj/`, `*.dis`, `*.o`, `*.exe`, `*.dll`, `*.so`, `*.zip`,
`*.apk*`, `*.profraw`, `*.profdata`, `wzm_settings.ini`, logs, `fs/`, downloaded content and
anything under `_toolchain/`. `.gitignore` covers these; the CI workflow rejects tracked
binaries larger than 5 MB.

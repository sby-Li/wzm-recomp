# Architecture

WZM Recomp translates a 64-bit ARM shared library into C, compiles that C for x86-64 and
runs it inside a native runtime that re-implements the Android surfaces the game touches.
No instruction is interpreted at run time: every guest function becomes a host function.

## 1. Translation pipeline

```
libgame.so
  │  tools/elfmodel.py      parse ELF64, segments, relocations, .eh_frame, exported entries
  │  tools/arm64rec.py      one C function per guest function; virtual registers -> locals
  │  tools/code_patches.txt instruction-level patches applied to a private copy for translation
  ▼
gen/rec_XXXX.c + headers     ~200k functions, ~18.4M instructions
  │  clang / llvm-mingw     -O2 (hot functions), -O1/-O0 fallback for huge units
  ▼
gen/*.h (tables) + obj/*.o
  │  ld                     ThinLTO + optional PGO (profile from real sessions)
  ▼
wzm.exe + runtime shims
```

Design choices worth knowing:

- **Registers in locals.** Each translated function keeps guest X0–X30/V0–V31 in C locals and
  writes them back to the CPU context only when needed; N/Z/C/V flags are materialised only
  for instructions that consume them.
- **Hot/cold code split.** `tools/hot_functions.txt` lists functions observed by the sampling
  profiler; those always get `-O2`. Oversized or pathological functions are compiled at a
  lower optimisation level so peak compiler memory stays bounded and code stays inside the
  x86-64±2 GB addressing window.
- **Indirect calls** go through a small per-callsite/inline cache in `runtime/rt.c`, with the
  full target table built at load time from relocations.
- **Protector stubs.** Encrypted functions are detected by `arm64rec.py` and emitted as
  guards that log `[enc] call #N ...` and return a safe value (or stop with
  `WZM_ENCRYPTED=stop`). Functions exported by the separate protected modules
  (`libzgslppm.so`, `libvmpc.so`) are translated as extra modules and resolved through an
  emulated `dlopen`/`dlsym` path at run time.
- **Data-driven behaviour.** Runtime hooks into specific guest addresses implement the
  Lab/offline behaviour, graphics options, recording and graphics settings; the hooks are
  ordinary C functions (`runtime/lab_offline.c`, `rt.c`), kept separate from generated code.

## 2. Runtime (`runtime/`)

| Area | Files | Notes |
|---|---|---|
| Guest core | `rt.c`, `rt.h`, `rt_input.h`, `rt_random.h` | loader, relocations, module bases, `setjmp`/`longjmp` across recompiled frames, Arm-exact FP/NEON/atomic helpers, AES/SHA/CRC, platform detection (AVX2/AVX-512, CPU threads) |
| Boot | `main.c` | maps the image, runs static constructors (≈1,970), emulated `JNI_OnLoad`, Android activity lifecycle, thread bring-up, argument/env parsing |
| Android shims | `shims_android.c`, `jni.c`, `shims_core.c` | `ALooper`, `AAssetManager`, `ANativeWindow`, `AAudio`, sensors, `dl*`, JNI table |
| POSIX/Linux shims | `shims_io.c`, `shims_pthread.c`, `shims_sys.c`, `shims_libc.c`, `shims_libm_str.c`, `shims_misc.c`, `shims_proc.c` | bionic-layout syscalls and structs, file descriptors mapped into `fs/`, pipes/poll, pthreads, semaphores, TLS, fortify string wrappers, `fnmatch`, time/process |
| Graphics | `shims_vulkan.c`, `gfx_settings.c`, `astc*`, `fsr*`, `ffx_sdk/` | Vulkan instance/device/swapchain on Win32 or SDL, feature detection, ASTC/BC7 decoding, FSR/FSR4 upscaling and frame generation, frame pacing and presentation |
| Window & input | `shims_window.c`, `shims_window_sdl.inc` | Win32 window + raw mouse input; keyboard/mouse → virtual Xbox controller (WASD, fire/aim, jump/crouch/prone, reload/interact, switch, tactical/lethal, melee, field upgrade, armour, map/backpack, D-pad, auto-move); IMGUI-free overlay via the same window |
| Audio | `shims_audio.c`, `shims_core.c` | AAudio/OpenSL bridge to the host output, device hot-plug handling |
| Networking | `wzmnet.c`, `wzmnet.h` | LAN/private game discovery and match traffic; X25519 + XSalsa20-Poly1305 in plain C (NaCl-style, no secret-dependent branches), password-protected games |
| Gameplay features | `lab_offline.c`, `lab_default_lua.h`*, `wzm_*_lua.h`*, `omni*.inc`, `winter*.inc`, `rain_*.inc`, `dmz_*.inc`, `helmet_cam.inc`, `w452_zones.inc`, `tpp.inc` | offline lobby/bots, DMZ mode, omnimovement, winter weather, rain, helmet cam, weapon variants, Lab UI scripts |
| Utilities | `record.c`, `record_gpu.inc`, `settings.c`, `console.c`, `inflate.c`, `oldmap_tool.c`, `sl_pool.c` | in-engine video recording, live settings, console/day-one tooling, DEFLATE for assets, script pool |

\* The embedded Lua scripts are generated from `recomp_lab/*.lua` by `tools/gen_lab_lua.py`.

## 3. Tools (`tools/`)

- `arm64rec.py` – translator: decodes AArch64, classifies functions, emits C.
- `elfmodel.py` – ELF/eh_frame/relocation model used by the translator and patcher.
- `builder.py` – extracts libs from APKs, drives translation/compilation, writes manifests.
- `make_release.py`, `update.py`, `beta_client.py`, `content_setup.py` – release packaging,
  updater and content/beta helpers for the launcher.
- `launcher/wzm_launcher.c` – native launcher (install, settings, Controls tab, repair, content download).
- `tools/android/`, `tools/weapons452/` – companion tooling and generated asset headers.
- Text tables: `hooks.txt`, `code_patches.txt`, `hot_functions.txt`, `slow_files.txt`,
  `known_entries.txt` – addresses, patches and profiling guidance.

## 4. Documentation index

- [BUILDING.md](BUILDING.md) – building from your own copy.
- [PERFORMANCE.md](PERFORMANCE.md) – what already makes it fast and where the remaining headroom is.
- [CONTENT.md](CONTENT.md) – the CDNi shard/content system and how the game assembles its zones.
- [DESIGN-NOTES.md](DESIGN-NOTES.md) – early-stage design notes (relocations, JNI, encrypted functions).
- [COMPLIANCE.md](COMPLIANCE.md) – legal position, what must never be committed.

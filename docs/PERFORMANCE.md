# Performance notes

## Short answer: is another 100× possible?

**No — and the question is the wrong shape for this codebase.** A static recompiler's job
is to make the *translated* code fast enough that the GPU, not the CPU, sets the frame
rate; this port is already there. Measured on the development machine
(AMD Ryzen AI 7 H 350 + RTX 5060 Laptop, 2560×1440, `render_scale=98`):

```
[boot] still running after 620 s | 101.5 fps (frame 9.8 ms avg, 184 ms worst, 64900 frames)
       CPU 322% of 1600% | mem: private 10122 MB, working set 1849 MB
```

A match is GPU-bound at ~100 fps while the CPU sits at ~20% of its 16 hardware threads.
Menu screens run at 400–480 fps. Nothing in `runtime/` can make a GPU-bound frame 100×
faster; the only way to a 100× *number* would be to change what is measured (e.g. an
empty scene or the overlay). Honest remaining headroom is **tens of percent**, not orders
of magnitude.

## What is already optimised

| Area | Mechanism (where) |
|---|---|
| Generated code | `-O2` baseline, `-march=x86-64-v3` (AVX2/FMA/BMI2), ThinLTO across translation units, hot functions compiled `-O2` first (`tools/hot_functions.txt`), automatic `-O1/-O0` fallback for oversized units |
| Flags & registers | Only flags consumed by a following instruction are materialised; values live in C locals and are written back only at boundaries |
| Profile-guided optimisation | `--pgo gen` / `--pgo use` with `tools/wzm.profdata`; release builds are PGO'd (+10–20% fps on the dev machine) |
| Dispatch | Inline/per-callsite indirect-call cache, direct calls for remaining targets (`runtime/rt.c`) |
| Scheduling | Worker counts tuned (`[perf] engine_workers`, `prefetch_threads`), UI logic rate-limited (`ui_rate`, `ui_logic`), HUD script GC deferred (`luigc`), thread wake-ups batched |
| I/O | Prefetch of ~16k content files on parallel threads at boot (`[io] prefetch`), direct I/O path for large assets (`shims_io.c`), Defender exclusion offered by the launcher |
| GPU | Native Vulkan, ASTC/BC7 decode on GPU where available, FSR upscaling, FSR4 frame generation, presets in *Advanced Graphics* |
| Settings | `wzm_settings.ini` read once; callers cache values per generation counter (`rt_settings_gen()`) |

The per-minute `[hitch]` summary in `wzm_log.txt` exposes frame-time distribution and
per-frame counters (wait-idle, ASTC, submits, uploads, file opens, memory commits). Use it
before touching anything: it is the ground truth for where a slow frame comes from.

## Where the remaining headroom is

Ordered by expected value:

1. **PGO profile quality (5–20%).** Build with `--pgo gen`, play representative matches
   (battle royale + DMZ + menu navigation), merge the `.profraw` files — the next build
   picks up `tools/wzm.profdata` automatically. A profile from menus only helps menus.
2. **Frame generation / upscaling settings (largest user-visible gain).** FSR upscaling and
   frame generation already exist in *Advanced Graphics*; on the dev GPU the frame budget is
   GPU-bound, so these settings — not runtime code — are what raise the displayed rate.
3. **Shader/pipeline warm-up (reduces the 184 ms worst frame, not average fps).** Shader
   and pipeline caches are written on first use; pre-warming from the recorded
   `boot_prefetch.txt` during the loading screen shortens first-match hitches.
4. **`rt_setting()` lookup (micro-optimisation, <1%).** 433 call sites; hot callers cache
   per generation, but uncached per-call/per-frame readers still do a linear `strcmp` scan
   over up to ~220 entries. A lazily built open-addressed index keyed by
   `(section, key)` — rebuilt when `rt_settings_gen()` changes — turns that into O(1).
   Sketch:

   ```c
   /* settings.c: keep ents[] as is; add */
   #define SET_HASH 512
   static int h_idx[SET_HASH];            /* entry index + 1, 0 = empty */
   static int h_gen = -1;
   static unsigned h_hash(const char *s, const char *k) { /* FNV-1a over "s\0k" */
       unsigned h = 2166136261u;
       for (; *s; s++) h = (h ^ (unsigned char)*s) * 16777619u;
       h = (h ^ 0xffu) * 16777619u;
       for (; *k; k++) h = (h ^ (unsigned char)*k) * 16777619u;
       return h & (SET_HASH - 1);
   }
   /* in rt_setting(): if (h_gen != set_gen) rebuild (linear probe);
      probe from h_hash(sec,key), verify with strcmp — O(1) amortised */
   ```

   This is safe and easy to test with a 30-line harness, but it is not worth a rebuild on
   its own; fold it into the next functional change.
5. **Avoid new per-frame work.** The rule that keeps the 100 fps number is the one already
   followed in the code: read settings only when `rt_settings_gen()` changes, never call
   `fprintf`/`fflush` unconditionally in a frame path (dev builds gate them behind `WZM_DEV`),
   and keep hooks that touch every frame tiny.

## Profiling recipe

- Run a match with the in-game overlay on (`[overlay] fps=1 frametime=1 cpu=1 threads=1`).
- Read the `[hitch]` line in `wzm_log.txt` after a minute.
- For code-level profiles, build with `--pgo gen` and run `llvm-profdata merge` /
  `llvm-profdata show` on the `.profraw` files; the sample profiler output previously fed
  `tools/hot_functions.txt` and `tools/slow_files.txt`.
- Treat any global compiler-flag change as an experiment: some generated units are
  memory-hungry at `-O2`, and the build already chooses optimisation level per unit to
  keep compiles within budget.

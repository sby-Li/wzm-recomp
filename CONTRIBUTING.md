# Contributing

Thanks for considering a contribution. This project lives in a legally sensitive area, so
a few rules come first.

## Ground rules

1. **Never upload game code, game data or generated output.** No `libgame.so`, no APK/APKS,
   no translated `gen/*.c`, no `wzm.exe`, no `output/`, no screenshots that embed assets, no
   dumps. This includes issues, PRs, discussions and release assets. CI rejects large or
   binary files; maintainers will remove anything that slips through.
2. **No requests for pirated content.** Issues asking for APKs, game files or bypasses are
   closed without discussion.
3. **Do not add dumping or decryption tooling.** The project assumes you supply a library
   you are entitled to use.

## Pull requests

- Keep changes focused; one logical change per PR.
- Match the existing style: C99/GNU C with explanatory block comments (`/* ... */`) at the
  top of non-trivial functions, terse naming, no new dependencies unless unavoidable.
- Runtime changes must not add per-frame `fprintf`/file I/O outside `#if WZM_DEV` or
  equivalent debug switches, and settings reads inside hot paths must cache on
  `rt_settings_gen()`.
- For bug fixes, state how you verified it (build + short game session, which mode).
- Do not reformat whole files; it hides real diffs.

## Reporting bugs

Include:

- Windows/Linux version, GPU, CPU/thread count;
- the relevant lines from `wzm_log.txt` (the `[crash]` block if present, the `[hitch]`
  summary for performance issues);
- exact reproduction steps and whether it also happens with controller / keyboard input.

## Documentation

Docs live in `docs/`. Update `README.md`, `docs/ARCHITECTURE.md` or `docs/PERFORMANCE.md`
in the same PR when behaviour, options or layout changes.

## AI-assisted changes

AI-assisted contributions are fine when you have understood, tested and can explain the
change. Unreviewed bulk-generated code will be rejected.

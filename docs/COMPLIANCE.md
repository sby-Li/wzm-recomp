# Compliance

## What this repository is

WZM Recomp is a **static recompilation toolkit**: translator, runtime and build tooling.
It is published on the same terms as comparable projects (Savage Wind, NX2navi): the
repository ships **only the tooling**, never the game.

## What this repository deliberately excludes

| Excluded | Why |
|---|---|
| `libgame.so`, `libzgslppm.so`, `libvmpc.so` and any other game binary | copyrighted game code |
| `.apks` / `.apk` / `.xapk`, `split_asset_pack.apk`, `cdn_cache/`, `fs/`, `zone/` | copyrighted game assets and user data |
| `gen/` (translated C), `obj/`, `wzm.exe`, `output/`, `*.zip` release bundles | generated from game code — "don't share generated code or builds" |
| `wzm.profdata` / `*.profraw` | profiles derived from running the game |
| Windows registry dumps, launcher tokens, beta credentials | personal / account data |
| Dumping or decryption tools | out of scope; bring a memory image you produced yourself if you patch a library |

All of the above are covered by `.gitignore`; CI fails if a tracked file looks like a game
binary or a large artifact.

## What users must provide

- A legitimate copy of *Call of Duty: Warzone Mobile* 3.10 (the `wzm310x` build) and the
  matching `libgame.so` from their own installation, and any companion libraries.
- Network access for content download during install (the game's own CDN remains reachable
  for content). Offline play requires content already installed.

This repository contains no keys or DRM circumvention; it does not crack accounts or
unlock purchases. It re-implements the Android platform layer so that code you already own
can execute natively on a PC you own.

## Releases

Release notes in this repository (`RELEASE-NOTES.txt`) describe behaviour; they are not a
distribution of binaries. Do not upload compiled builds or generated sources to this
repository, forks, issues, discussions or release assets. If you redistribute a build of
your own, you do so at your own risk and under your own responsibility.

## Third-party components

Bundled under their original licences — see [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).
These licences apply only to those subdirectories; the rest of the project is MIT.

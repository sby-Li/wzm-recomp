# Third-party notices

The project as a whole is MIT-licensed (see `LICENSE`). The following components are
bundled under their own licences; the original licence texts are kept next to the code.

| Component | Location | Licence | Copyright |
|---|---|---|---|
| ARM ASTC Encoder (`astcenc`, decompression-only configuration) | `runtime/astc/` (`LICENSE-astcenc.txt`) | Apache License 2.0 | Arm Limited |
| AMD FidelityFX Super Resolution (FSR 1) | `runtime/fsr/` (`LICENSE-FidelityFX-FSR.txt`) | MIT | Advanced Micro Devices, Inc. |
| AMD FidelityFX SDK — FSR upscalers / frame generation headers | `runtime/ffx_sdk/` (`LICENSE-AMD-FSR-SDK.md`) | MIT | Advanced Micro Devices, Inc. |
| FSR4 shader variants | `runtime/fsr4/` | MIT (same terms as the FSR SDK) | Advanced Micro Devices, Inc. |

Notes:

- `runtime/astc/LICENSE-astcenc.txt`, `runtime/fsr/LICENSE-FidelityFX-FSR.txt` and
  `runtime/ffx_sdk/LICENSE-AMD-FSR-SDK.md` contain the full texts.
- The Linux build additionally links against system SDL2 at build time; SDL2 is not
  vendored in this repository (zlib licence).
- `runtime/wzmnet.c` implements X25519/XSalsa20-Poly1305-style primitives in plain C in the
  style of TweetNaCl (public domain); it contains no code copied from a third-party library.
- Everything else (translator, runtime, tools, launcher, Lua scripts in `recomp_lab/`) is
  original project code under the root `LICENSE`.

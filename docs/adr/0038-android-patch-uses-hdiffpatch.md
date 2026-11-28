# Android incremental updates diff the APK directly with HDiffPatch, not ApkDiffPatch

Android patch updates reuse the desktop's HDiffPatch (`hdiffz -f -c-lzma2` together with the official Android SDK JNI `libhpatchz.so`) and do a file-level diff directly on the release APK signed by Gradle. [ApkDiffPatch](https://github.com/sisong/ApkDiffPatch) is not used.

`android/app/build.gradle.kts` sets `jniLibs.useLegacyPackaging = true`, so all `.so` files (about 20.3 MiB) are stored with `DEFLATE` and rarely change in a routine release, while the files that do change in a routine release, `classes.dex`, `resources.arsc`, `app.imy` and `requirements-common.imy`, are all `STORE` (uncompressed). Measured on the real release packages `v4.5.8 -> v4.5.11` (full package 45.08 MiB), HDiffPatch produced a 2.03 MiB patch (4.5% of the full package), almost identical to `ApkDiffPatch` (2.03 MiB). The on-device `libhpatchz.so` is only 98.5 KB (already 16 KB aligned, depending only on `libc.so`), applying the patch needs no recompression, and Gradle's APK v2/v3 signing chain is untouched.

## Considered Options

- **ApkDiffPatch v1.8.1 (`ApkNormalized` + `apksigner` + `ZipDiff/ZipPatch`)**: it saves another 1–2 MiB only when a release happens to upgrade a large `.so` (such as `libkelpie.so` or `libffmpeg.so`). But the release process would have to be reworked to re-sign after `ApkNormalized`; v1.8.1 is incompatible with Android SDK `apksigner` v35/v36 (Issue #96; PR #109 not yet merged), so CI would have to pin `build-tools` v34; and applying the patch on the device has to rerun zlib compression, which takes longer.
- **sfpatcher**: needs no re-signing and supports nested archives, but is closed source under a commercial licence.

## Consequences

- If a release upgrades a large `DEFLATE` `.so`, that version's patch grows by the compressed size of that `.so` (about 1–3 MiB), still far smaller than the full package.
- `app.patches` in `versions.json` keeps the same four-field structure on desktop and Android, with no new `baseSha256`. After applying the patch, Android verifies the result against `app.full["Android-arm64"].sha256`, and any failure falls back automatically to a full download.

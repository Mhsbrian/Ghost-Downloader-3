# m3u8 subtitles are Side Files only and are not muxed into the output

m3u8_pack always downloads subtitles as Side Files: each selected language gets its own Step that runs N_m3u8DL-RE with `--sub-only`, the main Step downloads no subtitles, and no subtitles are selected by default. For N_m3u8DL-RE to mux subtitles into an mp4 it needs `mov_text`, and into an mkv `srt`/`webvtt`; both need subtitle encoders, and the minimal FFmpeg of [ADR 0002](./0002-minimal-lgpl-self-built-ffmpeg.md) ships no encoders. After a failed mux only a silent video track is left (#1031). Subtitle Steps access the network independently so that a completed Task can Revive when subtitles are newly enabled, without depending on the Part Path that was deleted on completion.

## Considered Options

- **Add subtitle codecs to the self-built FFmpeg**: crosses ADR 0002's "no transcoding" boundary, needs a release across repositories and makes users download FFmpeg again; and the private `<X-word-ms>` tags in X's automatic subtitles would still end up in the output.
- **Have the main Step move the .srt out of the Part Path when it finishes**: there is no Placeholder, which violates [ADR 0014](./0014-disk-is-the-truth-for-name-conflict.md), and Revive is impossible.

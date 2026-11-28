# The notice sound does not use QtMultimedia

The Popup sound is played with the standard library's `winsound.PlaySound` on Windows, and on Linux by trying `pw-play`, `paplay` and `canberra-gtk-play` in turn with the audio stream tagged with the event role. `QSoundEffect` is not used. The package size does not grow, and the sound follows the volume and mute state of the system's "system sounds" channel.

## Considered Options

- **`QSoundEffect`**: cross-platform, a single code path. Measured on PySide6 6.10, playing only WAV does not need the FFmpeg backend, but it still means packaging `libQt6Multimedia` and its binding, about 2.5 MB; and as soon as Nuitka's default plugin list pulls in the `multimedia` family, FFmpeg (about 19 MB) comes with it.
- **libcanberra / GSound**: the canonical approach on Linux, but PySide has no binding and upstream is no longer maintained.
- **`aplay`**: goes straight to ALSA and bypasses the sound server, so the user's system sound settings have no effect on it.

## Consequences

- Whether there is sound on Linux depends on whether one of these players is on the user's PATH. If none is, only a debug log entry is written and no error is raised.
- `winsound` cannot play asynchronously from memory, so the wav is first extracted from the qrc to a temporary directory.

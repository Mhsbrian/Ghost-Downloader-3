# In-app self-update on Linux covers only installs in a writable directory

Official Linux releases are now only `.tar.xz` (used with `scripts/install.sh` or extracted by hand into a user directory) and `.AppImage`; there are also community-maintained system packages such as the AUR one. The decision on whether self-update is available is gathered into `UpdateService.canSelfUpdate()`. On Linux, in-app self-update as on Windows / macOS is enabled only when the `updater` binary exists, the process is not in an `APPIMAGE` environment, and both the `App Dir` and its parent directory are writable by the current user (preferring an HDiffPatch directory-level incremental `Patch`, and falling back automatically to the full `.tar.xz` across versions). Every other form (`.AppImage`, a read-only system directory, running from source) falls back to downloading the release package.

## Considered Options

- **Add in-place single-file replacement for `.AppImage`**: it needs one more single-file branch in each of `versions.json`, `UpdateService` and `updater.c`, cannot reuse the directory-level HDiffPatch patches, and a user who chooses `.AppImage` already prefers managing a single install-free file.
- **Elevate with `pkexec` to update a read-only system directory**: official `.deb` releases have stopped, so read-only system directories essentially come from a distribution's package manager (such as the AUR), and an app that bypasses the package manager to overwrite `/usr` breaks the package database. Relaunching a GUI process after elevation in a Wayland/D-Bus session also loses session environment variables very easily.
- **Full `.tar.xz` self-update only on Linux, with no incremental `Patch`**: the full package is about 70 MB while a directory-level `Patch` is usually under 10 MB. `UpdateService`, `updater.c` and `finalize` already have a complete incremental chain, so the extra maintenance cost of plugging in `hdiffz` / `hpatchz` is very low.

## Consequences

- `build-ubuntu` compiles and adds `updater`, `hpatchz` and `logo.png` after `Build .AppImage`, so the `.AppImage` carries no useless updater binary, and `hdiffz` lines up directly with the contents of the `.tar.xz`.
- On Linux the `Updater` keeps a single responsibility: `Patch` and `Install` of the `App Dir` (preferring an atomic swap with `renameat2(RENAME_EXCHANGE)`, and falling back to a two-step `moveDir` where that is unsupported) and restart. It does not touch XDG `.desktop` or icon files.
- Until the first version carrying `updater` is released, users of older versions (such as `v4.5.11`) still upgrade through `install.sh` or by overwriting manually. Once on that version, later versions can self-update in the app.

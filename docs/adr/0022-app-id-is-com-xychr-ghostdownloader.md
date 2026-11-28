# The app ID is `com.xychr.ghostdownloader` everywhere

The Linux `.desktop` file and D-Bus service name, the macOS `CFBundleIdentifier` and LaunchAgent label, and the Android package name all use the same app ID, `com.xychr.ghostdownloader`.
Previously the desktop app used `io.github.xiaoyouchr.GhostDownloader`, the macOS LaunchAgent used `com.xiaoyouchr.ghostdownloader`, and Android used `com.xychr.ghostdownloader`:
three spellings, each covering one part. Taskbar progress on Linux needs `setDesktopFileName` to tie the window to its `.desktop` file, so we took that opportunity to unify them, with the already-published Android package name as the reference.

## Consequences

- On macOS the bundle ID changed, so the system treats it as a new app: users must grant notification permission again, and a stale notification entry may remain in System Settings.
- At startup, the Linux `.desktop` file, D-Bus `.service` file, autostart file and macOS LaunchAgent left by the old IDs are removed and rewritten with the new ID according to the current settings. Delete this migration code once most users have upgraded.
- With `setDesktopFileName`, the window's app_id under Wayland and `_GTK_APPLICATION_ID` under X11 are this ID. The `.desktop` files in the deb and the AppImage are named after it too, which is what lets the taskbar tie the window and the LauncherEntry to the same icon.

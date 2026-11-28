# A Task Popup owns its own taskbar button

Users want to see download progress on the taskbar and to be able to minimize the progress card (#960, #1089). The main window is hidden while the app runs in the background, so there is no taskbar button to draw progress on. A Task Popup therefore does not use the `Qt.Tool` flag that Notice cards use; on Windows it explicitly adds `WS_EX_APPWINDOW` and `WS_MINIMIZEBOX` and uses `ITaskbarList3` to draw this task's progress on its own button. Notices and Requests remain `Tool` windows and take no taskbar space.

Measured (Windows 11 26200, taskbar buttons not combined): removing `Tool` alone does not produce a button, because `WS_EX_NOACTIVATE`, which `WindowDoesNotAcceptFocus` maps to, hides the button. With `WS_EX_APPWINDOW` added the button appears, progress works, and showing it does not take focus. With `WS_MINIMIZEBOX`, clicking the button minimizes and restores.

## Considered Options

- **A separate progress window** (IDM style): it would be a second look alongside Popup, and an ordinary window popping up takes focus away from the browser.
- **Minimize the main window instead of hiding it during downloads**: changes the existing "close means disappear" behaviour and can only show aggregate progress.
- **Draw a progress ring on the tray icon**: Windows 11 puts tray icons in the overflow area by default, where most users do not see them.

## Consequences

- A Task Popup appears in Alt+Tab.
- Closing from the taskbar (context menu, the × on the thumbnail) is the same as clicking close on the card.
- A minimized Task Popup leaves the bottom-right stack and is inserted again when restored.
- When the task ends, the Task Popup is replaced by a result prompt in the form of an ordinary Popup and the taskbar button goes with it. When a minimized task completes, the result prompt appears directly at the bottom right and the taskbar button does not flash.
- Linux has only app-level LauncherEntry progress, so a Task Popup has a button but no per-task progress; macOS and Wayland do not show Popups.
- Each Task Popup uses its own `AppUserModelID` (`com.xychr.ghostdownloader.` plus the task id) and may not be pinned to the taskbar. The taskbar groups by this ID, so with combining turned on the progress button does not merge into one with the main window or other Task Popups. The property is cleared before the window closes so the system does not keep that store.

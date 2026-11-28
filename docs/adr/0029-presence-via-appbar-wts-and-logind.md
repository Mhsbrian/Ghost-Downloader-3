# Deciding whether the user can be disturbed: appbar, WTS and logind

Popups are shown on top of other windows, so they must stay out of the way of full-screen apps, presentations and the lock screen. Otherwise they interrupt full-screen games (a topmost window appearing over exclusive full screen can minimize the game), or they time out and close while the screen is locked and nobody sees them. At those times a Popup is held back and shown once the user can be disturbed. `DoNotDisturb` makes the decision: `isOn` is queried once, synchronously, at `send`, and after that it is queried again only when a system event wakes it; there is no polling. The system's own do-not-disturb switch is not read.

- **Windows**: the lock screen is decided by the `SessionFlags` from `WTSQuerySessionInformation`; full screen and presentation by `SHQueryUserNotificationState` (`BUSY`, `RUNNING_D3D_FULL_SCREEN` and `PRESENTATION_MODE` mean do not disturb). There are three wake events:
  - `ABN_FULLSCREENAPP`: a hidden window registers an appbar with `ABM_NEW` and does not call `ABM_SETPOS`, so it takes no screen space; `ABM_REMOVE` before exit.
  - `WM_WTSSESSION_CHANGE`: registered with `WTSRegisterSessionNotification`, delivered on lock and unlock; unregistered before exit.
  - `TaskbarCreated`: Explorer broadcasts it after restarting; on receiving it the appbar is registered again.

  The system sends no notification of any kind when a full-screen app is entered or left; only an appbar receives one, which is the reason for registering an appbar.
- **X11**: read `LockedHint` of the logind session and subscribe to its `PropertiesChanged`. Full screen is left to the window manager: in EWMH stacking order a focused full-screen window sits above the ABOVE layer, so a Popup cannot cover it.

## Considered Options

- **Poll the state**: burns CPU for nothing.
- **Use `SHQueryUserNotificationState` (`NOT_PRESENT`) for the lock screen as well**: measured, it lags the session event by half a beat to one second and still reports `NOT_PRESENT` when the unlock event arrives, so held Popups are only released when the next Notice comes. WTS already has the new state when the event arrives.
- **`WM_SETTINGCHANGE`**: measured, it is not sent on lock or unlock.
- **`org.freedesktop.ScreenSaver.ActiveChanged`**: not in the freedesktop specification (which defines only `Inhibit` and `UnInhibit`); GNOME puts it on `org.gnome.ScreenSaver`.
- **Switch to system notifications when the user is busy**: the user does not see the Popup on returning to the computer, the two Adapters depend on each other, and when the user has system notifications turned off the Notice is lost entirely.

## Consequences

- Any query that fails is treated as "can be disturbed".
- The decision is made only before a Popup appears. A Popup already on screen is not withdrawn when full screen or lock follows; it stays until its timer ends. Those few seconds of disturbance buy a simple implementation.
- `QUNS_QUIET_TIME` means the hour after a new account's first sign-in, not do-not-disturb mode, and is treated as "can be disturbed"; do-not-disturb mode does not affect Popups.
- A screen saver that does not lock (`NOT_PRESENT`) does not block Popups.
- There is no wake event when presentation mode ends. Every `send` also retries the held queue, so a missed wake is made up by the next Notice.
- `WTSRegisterSessionNotification` fails if called before Remote Desktop Services is ready. The app autostarts only after sign-in, when the service is long since ready, so it registers once, logs on failure, and does not wait for `Global\TermSrvReadyEvent`.
- The appbar callback and the session event are each delivered twice in succession and the two queries may return different results, so re-querying must be idempotent.
- Whether `ABN_FULLSCREENAPP` covers secondary screens has not been verified.
- On X11 a Popup may time out and close behind a full-screen window without the user seeing it.
- Linux without logind is always treated as "can be disturbed".

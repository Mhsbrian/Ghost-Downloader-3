# Notice uses desktop-notifier's types directly

A Notice has two delivery channels: Popup and system notification. Both share one interface, `send(notification: Notification)`, whose parameter uses desktop-notifier's `Notification`, `Button`, `Icon` and `Sound` directly; no separate Notice type is defined. The system notification channel can then pass it through unchanged with no conversion code, and Popup follows desktop-notifier's field semantics just as system notifications do (for example `timeout`: `-1` follows the system, `0` never closes, a positive number is seconds, consistent with the freedesktop specification).

## Considered Options

- **A custom Notice dataclass converted by each of the two Adapters**: its fields map almost one-to-one onto `Notification`, adding a layer of pure forwarding.

## Consequences

- The View layer (Popup) depends on a third-party type. Imports go only through `desktop_notifier.common`, which does not load a backend.
- Popup ignores `reply_field`, `attachment` and `thread`.
- The callbacks of one `Notification` may run on the asyncio thread (system notification) or the Qt main thread (Popup), so callbacks may only do thread-independent things.

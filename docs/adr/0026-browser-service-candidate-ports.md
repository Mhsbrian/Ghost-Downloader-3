# Browser Service uses a candidate port pool spread across ranges and upgrades the default port in two steps

On Windows, Hyper-V and WSL (WinNAT) often reserve ports in blocks of 100 consecutive ports within `1024-15000` and `49152-65535`, so Browser Service's default port `14370` frequently fails to bind with `WSAEACCES` (#1028). Browser Service and the browser extension agree on a candidate port pool, `[14370, 24370, 34370, 44370, 38370]` (spread within the safe `20000-45000` zone, with gaps far larger than 100). Both the desktop app and the extension offer an explicit "choose port automatically" switch, on by default.

- **Switch on:** the manual port / service address field is disabled and shows the value in effect read-only. When the preferred port conflicts, the Port Listener moves on to bind the next free port in the pool and shows it. The extension, if it has not connected to the preferred address within 150 ms or the attempt fails, races the whole pool concurrently (Happy Eyeballs) and remembers the winning address.
- **Switch off:** manual input is unlocked and the app listens on, and connects to, exactly the port or address the user gave. A conflict is reported as an error with no implicit fallback.

The transition release keeps `14370` first in the pool. Existing users who have no conflict still listen on `14370` after upgrading, so older self-managed extensions that only connect to `14370` can connect and be upgraded automatically through `_onHello` to a new extension that supports racing the pool, and older store extensions do not lose their connection during the store review window. Once existing extensions have upgraded, a later release will promote `24370` to the preferred default.

## Considered Options

- **Change the default port to `24370` in one step**: rejected. Older extensions are hard-coded to `14370`. If the desktop app moved away immediately, existing self-managed extensions could not complete the `hello` handshake that triggers the `reload` self-update, and store extensions would all lose contact until the new version passed review.
- **Try consecutive ports (`14370, 14371, ...`)**: rejected. WinNAT reserves 100 consecutive ports at a time, so small increments all fall inside the same reserved block and fail.
- **The extension polls candidate ports one after another**: rejected. On Windows, connecting to a local port nobody listens on can take `500ms-2000ms` to time out, so serial polling would make pairing and reconnecting visibly sluggish.
- **Decide implicitly whether to fall back based on "is the port in the candidate pool"**: rejected. It violates "Explicit is better than implicit": a user who sees a fixed port number in the field while the app silently rewrites it in the background would be confused.

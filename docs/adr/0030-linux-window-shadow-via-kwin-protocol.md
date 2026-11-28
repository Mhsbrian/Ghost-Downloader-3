# Linux window shadows use only KWin's shadow protocol

All windows on Linux are frameless (qframelesswindow sets `FramelessWindowHint`), so the compositor draws no decoration for them and therefore no shadow. We use KWin's proprietary shadow protocol instead: `org_kde_kwin_shadow` on Wayland, and the window property `_KDE_NET_WM_SHADOW` on X11 (including XWayland). Both hand eight shadow textures to KWin, which draws them outside the window. Window geometry is unchanged, and snapping, tiling and maximizing are handled by the compositor as usual. This is what KDE's own `KWindowShadow` does on both platforms (Breeze's menu shadows are implemented this way). The appearance is a fixed copy of Breeze's default Large setting; `breezerc` is not read.

It takes effect only if, on Wayland, `org_kde_kwin_shadow_manager` exists in the registry, or on X11, `_KDE_NET_WM_SHADOW` is in the root window's `_NET_SUPPORTED`. GNOME, the wlroots family and other X11 window managers continue to have no shadow. At present only KWin supports these two mechanisms; if another compositor adds support later, it will work automatically.

PySide6 offers no way to get a window's `wl_surface`, and the system's KF6 `KWindowShadow` links against the system Qt, which conflicts with the Qt bundled in PySide6. So the only option is to call private Qt symbols through ctypes (the same reasoning as ADR 0019): first get the private interface with `QWindow::resolveInterface("QWaylandWindow", 1)`; it is the first base class of `QtWaylandClient::QWaylandWindow`, so the pointer can be used directly as `this` to call `QWaylandWindow::wlSurface()`. If a symbol is missing, one warning is logged and no shadow is drawn. X11 needs no private symbols: the xcb connection comes from the public `QX11Application`, and the window id is `winId()`.

## Considered Options

- **Draw the shadow ourselves**: enable a translucent background and leave a transparent margin around the window in which to draw the shadow. On X11 this is what GTK does, with `_GTK_FRAME_EXTENTS` telling the window manager how wide the margin is; it works across window managers but breaks without a compositor. On Wayland it requires calling `xdg_surface.set_window_geometry` to tell the compositor where the window really is, and Qt only calls that from the private `setCustomMargins`. Without it, snapping and tiling count the transparent margin as part of the window and leave a gap all round. On GNOME this is the only route.
- **Switch to the system title bar**: KDE would draw a native frame and shadow, but the Fluent title bar and the search box attached to it would have to go, and the look would no longer match Windows and macOS.
- **Plasma 6.8's "Window manager draws titlebar, frame, and shadows" window rule**: it does not apply automatically on Wayland, the user has to configure it by hand, and there is no protocol for a client to request it.
- **Draw rounded corners ourselves as well**: Linux has no protocol for asking the compositor to clip rounded corners, so they would have to be self-drawn, which is rejected for the same reason as the self-drawn shadow above. Windows keep square corners.

## Consequences

- If shadows disappear on Linux after a PySide6 upgrade, first check the log for a symbol-loading warning.
- On Wayland, Qt reclaims the `wl_surface` when a window is hidden, so the shadow is destroyed on `Hide` and rebuilt on the next `Expose`. An X11 window id does not change between hide and show, so setting the property once is enough; if the platform window is ever recreated (by changing window flags, for example), it must be set again.
- Verification is manual on KDE, once on Wayland and once on X11 (start with `QT_QPA_PLATFORM=xcb` for X11): the main window and dialogs both have shadows; the shadow is still there after hiding and showing again; no gap is left when maximized, snapped or tiled; and starting under GNOME raises no error.

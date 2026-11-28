# Popup uses accent acrylic, not the DWM system backdrop

On Windows 11 the Popup's acrylic uses the undocumented `SetWindowCompositionAttribute(ACCENT_ENABLE_ACRYLICBLURBEHIND)` (qframelesswindow's `WindowEffect.setAcrylicEffect`), together with `WA_TranslucentBackground` and `DWMWCP_ROUND` rounded corners. The documented `DWMWA_SYSTEMBACKDROP_TYPE` (`DWMSBT_TRANSIENTWINDOW`) was tested and does not show on a Popup: DWM draws the system backdrop only for the active window, and a Popup is never activated.

## Considered Options

- **`DWMSBT_TRANSIENTWINDOW` + `ExtendFrame(-1)`**: when the window is not layered the client area can be handed to DWM, but no backdrop is drawn for an inactive window; and `WA_TranslucentBackground` turns a frameless window into `WS_EX_LAYERED`, for which DWM does not draw it either.
- **Additionally send `WM_NCACTIVATE(TRUE)` to fake activation**: tested, no effect.

## Consequences

- The window is layered, so the client area must be filled with a colour of alpha=1; otherwise mouse clicks pass through the transparent parts.
- The acrylic blend colour is taken from the app theme. When the system has "Transparency effects" turned off, accent acrylic paints the blend colour as an opaque background, so the theme is still correct and that setting does not need to be read.
- On Windows 10 accent acrylic stutters while a window moves, and a Popup's enter, exit and reorder are all move animations, so Windows 10 uses a solid colour with square corners.
- The shadow comes from the accent shadow flags, not from `QGraphicsDropShadowEffect`.

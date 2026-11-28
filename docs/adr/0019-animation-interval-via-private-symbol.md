# The animation interval on high-refresh displays is changed through a private Qt symbol, on Windows only

Qt's property animations (smooth scrolling, page switching, dialogs opening and closing) are all driven by `QUnifiedTimer`, whose interval is hard-coded to 16 ms, so every animation is locked to 60 FPS on a high-refresh display. Qt has no public interface to change it and PySide6 does not bind it, so the only way is to call `QUnifiedTimer::setTimingInterval` through ctypes using the MSVC-mangled name exported by `Qt6Core.dll`.

The interval is set once at startup from the primary screen's refresh rate (6 ms for 160 Hz) and does not follow the window to another screen. If the symbol is not found (renamed in a Qt upgrade, or a different DLL), a warning is logged and the default 16 ms stays; nothing else is affected.

This is Windows only. The mangled name differs per compiler, and the accompanying optimizations for scrolling and dialogs (opaque scroll content, whole-pixel scrolling) rely on Windows' raster backing store; neither macOS nor Linux has been verified.

We considered pushing the interval down to 1 ms while an animation runs and repainting immediately on every tick. That gains about 10 more FPS, but it means tracking the start and stop of every animation, and forced repaints draw nested layouts that are only half laid out (the title jumps when a settings group expands). We dropped it. The cost of the chosen approach is that indeterminate progress bars also repaint at the refresh rate and use somewhat more CPU than at 60 FPS.

If animations return to 60 FPS after a PySide6 upgrade, first check the log for this warning.

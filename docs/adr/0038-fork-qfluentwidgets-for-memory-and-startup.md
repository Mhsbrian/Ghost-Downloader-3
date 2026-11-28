---
status: accepted
---

# Use a separate fork of PySide6-Fluent-Widgets to manage lifecycle explicitly and improve performance

The desktop app does not migrate to QML (see the research note `qml-vs-qwidgets-memory.md`, which is not included in this repository). Instead we maintain a soft fork with a narrow change surface, `XiaoYouChR/PyQt-Fluent-Widgets`, pulled in through `[tool.uv.sources]` in `pyproject.toml` and pinned to a Git tag or commit SHA. This refactor keeps pure-data singletons such as `qconfig` and every widget constructor signature (so that independently Published FeaturePacks run with zero changes), and uses four unified implementation principles to tighten responsibility boundaries and lifecycle.

## Unified implementation principles

1. **Ownership is lifecycle**:
   - Process-level UI resources (the `.rcc`, the application-level QSS block, and the built-in SVG tinting/renderer cache in `common/icon.py`) belong to `QApplication`. They are loaded and unloaded explicitly by the only two new top-level functions, `qfluentwidgets.load(app)` / `unload()`, hooked to `app.aboutToQuit`.
   - Widget-level child objects, animations, timers, style bindings (`StyleSheetBinding`) and overlay animation groups all hang on the parent `QObject` tree and are reclaimed along with it by Qt's destruction.
   - For `QListWidget`, Python always creates the `QListWidgetItem` and hands ownership to the widget, which avoids stale wrappers left in Shiboken's `BindingManager` after items created on the C++ side are destroyed under PySide6 6.10.
   - Short-lived floating windows (`ToolTip`) are destroyed through a `destroyed -> deleteLater` link.
   - The cross-tree global index (`qrouter`) stores only weak references and removes entries automatically on `destroyed`.
2. **Work follows visibility**: infinite animations and periodic timers (`IndeterminateProgressBar`, `IndeterminateProgressRing`, `StateToolTip`, background transition animations) are gated by `showEvent` / `hideEvent` and stop while hidden, so nothing spins when not visible. Background transition animations are allocated on demand, the hover tooltip delay uses `QObject.startTimer` with no heap allocation, and one-shot transition animations always use `DeleteWhenStopped`.
3. **Prefer Qt's native mechanisms; do not build parallel ones**:
   - The 16 `FluentStyleSheet` files that have no bare selectors and no generic ID conflicts are merged into a single managed block (`/* qfw:begin */ ... /* qfw:end */`) written to `QApplication.setStyleSheet()`. The remaining 18 non-promoted and custom styles attach a `StyleSheetBinding(parent=widget)` owned by the widget, updated by `(theme, color, fonts)` on Qt's native `StyleChange` / `Show`. This replaces the global stylesheet registry and `DirtyStyleSheetWatcher`.
   - `BackgroundAnimationWidget` uses `changeEvent(EnabledChange | StyleChange | ThemeChange)` plus `showEvent` / `hideEvent`, with `self._backgroundColor is None` as the single unresolved state, and drops its self-installed `eventFilter` and its subscription to the global `qconfig.themeChanged`.
   - `updateDynamicStyle(widget)` is changed in place to `style.unpolish` -> `style.polish` -> `update`, replacing every `setStyle(QApplication.style())` call in the library.
   - The system colour scheme prefers Qt 6's `QGuiApplication.styleHints().colorScheme()` and `colorSchemeChanged` (falling back lazily to `darkdetect` when there is no `QGuiApplication`).
   - `common/icon.py` keeps upstream's `QDomDocument` but imports it lazily inside functions (deferred together with `QSvgRenderer` to keep them out of startup). SVGs are read through `QResource` / `Path`, which have no `QObject` overhead, and for `:/` resources a single-level LRU cache of `QSvgRenderer` keyed by `(iconPath, indexes, attrs)` (cleared in `unload()`) removes the per-frame construction of `QFile` and `QSvgRenderer` on the `paintEvent` hot path.
   - One-shot asynchronous callbacks all use the three-argument `QTimer.singleShot(ms, receiver, slot)`.
   - Cross-hierarchy event filters are installed and removed in pairs in `showEvent` / `hideEvent`.
4. **Clear boundaries; validation stops at the entry point**:
   - The QFW fork is responsible only for lazy export of generic widgets, the `.rcc` and style engine, object lifecycle, and generic defects (it absorbs `unregisterRouter` and `patchStackedWidgetAnimation`). The Ghost Downloader host is responsible for startup order (`qconfig.load` -> `Application` -> `qfluentwidgets.load(app)`), destroying and rebuilding the window when it is closed to the tray, Win32 DWM / macOS Cocoa materials, `patchMaskDialogAnimation`, and the discipline of exact container selectors (`.MainWindow` / `.QWidget`).
   - Parameter and resource validation stops at the `load(app)` entry point, and the internals trust the startup invariants. No shallow wrapper classes for a single caller, no compatibility aliases, and no redundant state variables that can be derived.

## Lazy imports and smaller resources

- **Single-level flat lazy import (`qfluentwidgets._symbols`)**: the build script statically generates, purely from the AST, a single-hop `{symbol -> leafModule}` map for the 12 `__init__.py` files, and the import-time Pro banner in `common/config.py` is removed. Reading only `qconfig` does not pull in widgets, `QtSvg`, `QtXml`, `QtSvgWidgets`, the `.rcc` or `darkdetect`.
- **Binary `.rcc` resources**: `_rc/resource.rcc`, compiled with `pyside6-rcc --binary`, replaces the 98,899-line `_rc/resource.py`. It is registered explicitly by `qfluentwidgets.load(app)` and unregistered by `unload()`. The unused `PySide6.QtSvgWidgets` import is removed.

## Considered Options

- **Migrate everything to QML (`FluentWinUI3`)**: the rewrite cost is high, and the D3D11 RHI brings about 51 MB of driver-private commit and 22–37 MB of video memory while doing nothing for non-UI memory (see the same research note).
- **A full hard fork, or changing the Button family to Python `paintEvent` self-drawing**: raises the cost of syncing with upstream, and high-frequency `paintEvent` / `QProxyStyle` in PySide6 adds cross-language call overhead. Keeping the QSS assets and holding to exact container selectors gives both pure C++ rendering and a small maintenance surface.
- **Replace `QDomDocument` with `xml.etree.ElementTree` in `icon.py`**: measured, the first import of `ElementTree` is 20 times slower (30.23 ms vs 1.47 ms), and upstream `qframelesswindow` already requires `Qt6Xml.dll` (360 KB together with `QtXml.pyd`), so changing the parser saves no DLL while enlarging the diff and the risk of serialization differences.
- **Scattered on-demand `resources.load()`, or `requireLoaded()` checks throughout the internals**: the first spreads a dozen or more pieces of boilerplate over 6 upstream files, and the second violates "trust internals, validate at boundaries". Validating once in `load(app)` at the startup entry point is the simplest.
- **Public handle or wrapper classes such as `FluentRuntime` / `AppScope` / `WindowScope` / `ResourceBundle`**: with a single caller none of them passed the Deletion Test, so they were collapsed into the two flat functions `load(app)` / `unload()`.

## Consequences

- The Ghost Downloader host calls `qfluentwidgets.load(application)` explicitly in `loadResources(application)` in `app/startup.py`, and `unload()` runs automatically from `aboutToQuit` on exit. `unregisterRouter` and `patchStackedWidgetAnimation` are deleted from `app/view/qfw_patch.py`.
- The main repository and every `FeaturePack` must follow the application-level QSS discipline: transparent container styles may only use exact class selectors (`.QWidget` / `.MainWindow`), object ID selectors, or `setAutoFillBackground(False)`. An unqualified `setStyleSheet("background: transparent")` is forbidden.
- When `scripts/deploy.py` takes in the fork, three Nuitka settings must change together: `"qfluentwidgets"` is added to `EXTRA_INCLUDE_PACKAGES` (so that independently Published FeaturePacks can import any widget on demand), along with `--nofollow-import-to=qfluentwidgets.multimedia` (to honour [ADR 0028](./0028-notice-sound-without-qtmultimedia.md) and keep `QtMultimedia` and FFmpeg out), and `dataArgs` carries `qfluentwidgets/_rc/resource.rcc`.
- On an upstream upgrade, rerun the fork's build script to regenerate `_symbols.py` and `resource.rcc`, and accept with `pytest`: the exported symbol set of the 12 packages matches upstream (with only `load` / `unload` added), the 16 promoted `.qss` files have no bare selectors, transparent containers do not punch through Button backgrounds, and explicit `load` / `unload` and closing and rebuilding `MainWindow` leak nothing.
- The app's own deferred creation of the main window under `--silence` and reuse of a viewport object pool for TaskCards are left as separate work and are not mixed into this fork.

## Version numbers and tagging rules

- **Version and tag format**: a four-part version `<upstream>.<N>` with a `v` prefix (such as `1.11.3.1` / `v1.11.3.1`), written to both `setup.py` and `qfluentwidgets/__init__.py`, keeping the distribution name `PySide6-Fluent-Widgets` unchanged. After an upstream upgrade the last number resets (for example `1.11.4.1`). Four purely numeric parts were chosen over `.postN` (which PEP 440 restricts to packaging fixes that do not change code) and `+local` (PEP 440 forbids `>=` range constraints on it, and `+` has a `%2B` escaping problem in GitHub archive URLs). This satisfies PEP 440, increases monotonically under MacPorts `vercmp`, and is recognized automatically by `livecheck` (it is higher than the historical upstream tag `v1.7.0` inherited by the repository).
- **Release and branch discipline**: an immutable annotated tag is created by hand only on `main` after the checks (`pytest`) pass, and a pushed tag is never moved or re-created. Later syncs of `upstream/PySide6` are always merged into `main` with `git merge`, so that a rebase does not break the ancestry of historical tags. Because `_symbols.py` and `_rc/resource.rcc` are committed to git, MacPorts builds from source directly with `github.setup XiaoYouChR PyQt-Fluent-Widgets <version> v` and `github.tarball_from archive`; uploading a release sdist from CI is not introduced for now.

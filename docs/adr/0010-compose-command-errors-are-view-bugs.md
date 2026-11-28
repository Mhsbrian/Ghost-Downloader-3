# A failed Compose command is a View bug, not a user condition

The Engine projects capability fields (`canEdit`, `canRename`, `canProbeMedia`) and the View
disables actions based on them. By the time a command reaches engine.py it is already valid;
if it is not, the View missed a check. We do not build error-reporting infrastructure for
View bugs.

Error display reuses the existing i18n chain: `Throwable.toTaskError()` strips the
PyException prefix, `engineText(TaskError)` looks up the translation template in
`engineStrings`, and a miss falls back to `发生了意外错误：{detail}` ("An unexpected error
occurred: {detail}"). The ViewModel stores a `TaskError?` (a machine-readable key) and the
View translates it at render time. A failed `query` raises and the View shows the translated
message; the race guards in `invoke` return silently (the same shape as `pause`/`remove`/
`stopTask` returning when the id is not found).

## Consequences

- `raise ValueError` in engine.py drops to zero: the View is the validation boundary and the
  Engine does not validate again.
- The only guard kept is "return when the id is not found", which is the consistent way to
  handle a failed lookup.

## Considered Options

- **Build a separate i18n chain on the Android side**: that treats a bug as a requirement.
  These errors should never occur.
- **Add a catch-all in EngineRepository and re-throw a typed exception**: catching and
  re-throwing does not fix the crash, and once the template has crossed the bridge
  `format_map` has already filled it in, so it is no longer a template.
- **Have `invoke` swallow exceptions and push a Notice**: that takes capabilities away from
  the call sites that already wrap it (TaskViewModel failure counting, the snackbar).

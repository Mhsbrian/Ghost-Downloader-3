# Name Conflict is decided by the disk; the Placeholder is claimed at add time

`TaskService.add` has the Task create a Placeholder with `O_EXCL` for every final path it will produce (the output and its Side Files); a failure is a Name Conflict.
Whether a path is taken is decided by the disk alone. Task Records are used only to tell whether the occupant is an unfinished Task. A Task holds its Placeholders from the moment it is added until it is removed, and a Task Run never changes the Name.
This gives "is the path taken" a single source of truth. #781 (a `(1)` suffix still added after the file was deleted) and #658 (tasks in the same batch overwriting each other) are fixed by the same rule, and case-insensitive file systems on Windows/macOS and concurrent instances are covered by the file system's atomicity.

## Considered Options

- **Check the `outputPath` of other Tasks in the store, plus the disk** (the approach from `2652bb6` until this ADR): records and disk are two sources of truth. After a file is deleted the record still holds the path, which is #781; and string comparison fails on case-insensitive file systems.
- **Each pack claims its path during the Task Run** (`e64c411`, later removed in `d65b373`): packs create files at different moments, and there is a window while a task is WAITING or before chained tasks are merged in which a task with the same name cannot see the claim.
- **A Task declares `claimedPaths()` and TaskService checks each one**: yt-dlp does not know the format before extraction, so the interface is almost the same as the implementation. A shallow module.

## Consequences

- A queued Task appears in the Output Folder as a 0-byte file or an empty folder.
- When a new Task takes a path, the old Task Record holding that path is Replaced (only the record is removed).
- Overwrite moves the old file to the trash through the injected `deleteRecoverably` (`QFile.moveToTrash` on desktop); if that fails it falls back to keep-both and never deletes permanently in silence.
- goed2kd lets a 0-byte file at the target path through so that it can take over the Placeholder. The protocol version is unchanged, to stay compatible with older GD versions that install the latest goed2kd.

# Installing a Binary Runtime is not a Task; it only overwrites and deletes its own files

Installing a Binary Runtime is a straight-line piece of code in `BinaryRuntime.install(version, onProgress)`: `fetchFile` downloads, `matchSha256` verifies, `installArchive` extracts over the existing files.
It is not wrapped in a Task and does not reuse http_pack's `HttpTaskStep`. An install never enters TaskService, is not persisted, cannot be paused and is not visible to the user as a task, so it does not meet the definition of a Task.
Everything that wrapping it in a Task costs (required fields, a hand-written `stepIndex`, a manual `setStatus(RUNNING)`, maintaining speed and fileSize) buys no capability.
The Install Folder is chosen by the user and may be a shared directory, so install only overwrites, and uninstall only deletes, the paths declared by `installedPaths()`; the folder is never emptied.

## Considered Options

- **InstallTask + Step** (from 37b3b75 until this ADR): 37b3b75 removed the parse routing but left the Task shell. The generic `InstallStep` emptied the folder, stripped an outer directory, and used rglob to find executables; none of the four Runtimes needs any of that.
- **Reuse `HttpTaskStep` for the install download**: multiple connections and resume would speed up direct connections from China, but it depends on the Task shell (`outputPath`, `.ghd`, Placeholder) and makes the engine layer depend on http_pack. The packages are only 4–13 MB, and `fetchFile` handles timeouts itself.
- **Move files to the trash when emptying the Install Folder**: this saves user files left there by mistake, but the trash ends up with N scattered items and the state is hard to explain when the move fails. Every Runtime package is a flat set of fixed files, so extracting over them is a complete replacement and nothing needs emptying.

## Consequences

- Installs are not subject to the Download Speed Limit and do not enter the Speed Meter.
- `RuntimeStatus.progress` is only the download percentage of the main package: 0 is preparing, 1–99 is downloading, 100 is installing.
- Install and uninstall always rename first and then replace or delete, so a running program can be updated. Overwriting in place gets the overwritten program killed on macOS and fails to write on Linux, and Windows cannot overwrite or delete it, but all three platforms allow a rename.
  The new file is first written to a temporary file in the same directory, the old file is renamed to `<name>.<random>.old`, and the new one is swapped in. Any `.old` that cannot be deleted is cleaned up at the next install or uninstall.
- If a third-party package changes layout (an extra outer directory, for example), `isAppManaged()` is false after install, the install fails with "not found after install", and `root` has to be changed in the pack.

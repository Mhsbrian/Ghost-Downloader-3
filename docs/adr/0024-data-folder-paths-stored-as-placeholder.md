# Paths inside the Data Folder are stored with a `{data}` placeholder

Path-type config items such as the Install Folder default to a location inside the Data Folder, but they used to be stored as absolute paths including the drive letter. When a portable install changed drive letter, parent directory or mount point, or after "switch mode" copied the data, all of these paths became invalid and the Binary Runtimes had to be reinstalled (#1016). Now `PathSerializer` stores a path inside the Data Folder as `{data}/...` when writing to disk and expands it back to an absolute path when reading, in both Portable mode and user mode. The value in memory is always an absolute path, so callers need no changes.

## Considered Options

- **An empty value means the default location**: rejected. A path the user chose themselves inside the Data Folder would still break, and the "switch mode" problem would not be fixed.
- **Remember the previous Data Folder and bulk-replace the prefix at startup**: rejected. It persists one more piece of state and has to run before Packs load their config. It also does nothing for configs that are already broken, because they have no "previous Data Folder" to compare against.
- **Store same-drive paths outside the Data Folder relative to the App Dir**: rejected. Moving the App Dir within the same drive would give the wrong result. Paths outside the Data Folder belong to the user, and the app does not guess.

## Consequences

- On reading an old absolute path that does not exist but contains a `GhostDownloader/` segment: if appending the part after that segment to the current Data Folder gives a path that exists, the new path is used instead. This repairs configs that were already broken before the upgrade.
- Custom category directories and paths in Task records are out of scope.

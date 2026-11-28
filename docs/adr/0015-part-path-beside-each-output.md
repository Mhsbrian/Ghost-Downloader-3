# Unfinished data lives in `{p}.ghd` beside the final path

A Step writes in place to its final path `p` (the Placeholder itself), and the unfinished data for `p` goes in a sibling `{p}.ghd`:
a file when only a progress record is needed (HTTP, FTP), a folder when there are intermediate files too (audio and video before merging, m3u8 segments). The two never occur together in one Task.
The base class knows only this rule: when creating a Placeholder, delete any leftover `{p}.ghd` beside it; when the Task completes, delete the output's `{p}.ghd` (a progress record is deleted by the pack that wrote it); when the Task is removed, delete every `{p}.ghd` and every empty Placeholder. Content already downloaded, complete or not, is governed only by "delete files".
The record format remains pack knowledge.

## Considered Options

- **Put all unfinished data in `outputFolder/.ghd/{taskId}/`**: this needs three pieces of code: a "final path → Part Folder path" mapping, replacing the Placeholder on completion, and migrating files from older versions. Paths of intermediate Steps are already inside the Part Folder, so the mapping takes on two meanings, and resume after pause failed because of it. On Windows `.ghd` is not hidden and the user sees only a taskId. BitTorrent and eD2k would still be exceptions.
- **One location for single-file tasks and another for multi-step tasks, each with its own delete logic**: `{p}.ghd` is the same path either way and `deletePath` handles both files and folders, so two sets of logic are unnecessary.

## Consequences

- The layout for single-file HTTP and FTP is the same as in 4.3, so Tasks paused in older versions need no migration.
- BitTorrent and eD2k writing in place are no longer exceptions.
- After an interrupted download, `p` may be a file of the right size with incomplete content; the `{p}.ghd` beside it marks it as unfinished.
- A Step that may produce no file (no subtitles, for example) releases its own Placeholder. The base class does not guess from file size; a 0-byte output is legitimate.

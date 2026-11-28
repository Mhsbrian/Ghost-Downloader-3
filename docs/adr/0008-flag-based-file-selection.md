# File selection filters by flag; it never adds or removes Steps

Multi-file tasks (HuggingFace repositories, FTP directories, torrents, YouTube playlists,
Bilibili multi-part videos) used to have five separate selection implementations. The base
class one worked by "delete the Step when a file is unchecked, rebuild it when the file is
checked again". We now have a single rule: **every Step is created at parse/discovery time
and is never deleted because of selection; the `selected` flag decides whether status
aggregation, the progress snapshot and `pendingSteps()` skip it** (`Task._isStepSelected`).

Why flags instead of adding and removing Steps:

1. **Progress is not lost.** Deleting a Step and rebuilding it through `fromFile` resets its
   `downloadedBytes` resume point to zero; flipping a flag keeps the partial download.
2. **Changing the selection while running becomes safe.** Adding to or removing from the
   `steps` list while the run loop iterates over it is a lifecycle hazard; flipping a flag is
   not. This is the foundation of "the selection can change in any state"
   (`taskService.applySelection`).
3. **One file can map to several Steps.** A YouTube video is a group of four steps
   (extract/video/audio/merge) and a Bilibili part is three or four; a protocol where
   `fromFile` returns one Step cannot express that. Flag filtering links Steps by
   `step.fileIndex`, so group size does not matter.

Costs and consequences:

- Steps for unselected files stay in the `steps` list and are serialized (the size is
  negligible).
- All four entry points of status aggregation (`updateStatus`/`setStatus`/`pendingSteps`/
  `currentSnapshot`) must filter out unselected Steps. Missing `updateStatus` would mean the
  task can never complete.
- Building Steps is the pack's private job (in the parser, or in `__post_init__` to fill in
  old saved records); the base class no longer has a `stepType`/`fromFile` protocol.
- BitTorrent is the exception: selection maps to libtorrent file priorities (one Step, no
  `fileIndex`), so it overrides `setSelection` and handles it itself.
- Output file names for multi-part videos and playlists follow "total count > 1", not the
  selected count, so changing the selection never triggers a rename.

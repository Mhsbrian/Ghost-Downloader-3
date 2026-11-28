# A failed Task add is handled by the caller of `add` and returns to the Task Draft

When the Output Folder cannot be created, `TaskService.add` converts the `OSError` into a `TaskError` and raises it, without emitting a signal. The in-app module that called `add` decides how to recover: the Task Draft keeps the failed Draft Item; Browser Service, aria2 RPC and the update-package download send the Task, together with the reason, into the Task Draft; the CLI reports the error in the terminal.
What users expect is to learn the reason and retry with another folder without redoing what they have already done. Only the caller knows where to return to after a failure, so the caller handles it (#152).

## Considered Options

- **TaskService broadcasts a signal and the View shows an InfoBar**: subscribers cannot tell which caller it was, so all they can do is drop the Task and show a message, and the links pasted and parsed in the draft are lost with it.
- **The browser extension lets the download through on failure so the browser downloads it itself**: not feasible. The extension has already cancelled the browser download before handing it to the desktop app, so a failed handover cannot be reverted.

## Consequences

- Any new entry point that adds a Task must handle `TaskError`.
- An operation that completes synchronously raises `TaskError` on failure for the caller to handle. For operations like `edit` that run only once the Task has stopped, the caller is gone by then, so an `editFailed` signal is emitted instead. This matches what parse does.
- The config layer no longer creates directories; the Default Folder and Recent Folders are not altered because a folder is temporarily missing.

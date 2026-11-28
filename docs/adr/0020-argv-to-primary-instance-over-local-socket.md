# A later process hands its argv to the Primary Instance over a local socket

On desktop, every later process (a `ghd` subcommand, a launch through an association, a repeated open) hands its argv and working directory unchanged to the Primary Instance,
which parses and executes it and replies with the output and exit code. The argv syntax is defined in one place only, the Primary Instance. The channel is a `QLocalServer`, one question and one answer per connection.
A later process hands over its argv as soon as it connects; if it cannot connect it tries to take the lock, and if it cannot take the lock it waits for the winner to open the door. When there is no Primary Instance, `ghd` silently launches one and likewise waits for it to open the door.
This is GApplication's command-line forwarding model.

## Considered Options

- **Reuse each platform's native channel** (WM_COPYDATA, D-Bus, QFileOpenEvent): only D-Bus can carry a result back; Windows would need a second window for the return trip; on macOS a second instance does not forward at all and it would have to be built from scratch. Three transports, each missing exactly the part an Agent needs when it wants a reply.
- **The client parses the command itself and sends a structured request**: the command structure is written twice, and the client and the Primary Instance must be upgraded in step.
- **The launched instance writes the reply to stdout**: a process that fails to take the lock has to wait for the winner to open the door anyway; maintaining a stdout protocol just for cold start would be a second mechanism.

## Consequences

- Replaces WM_COPYDATA and `_sendToRunningLinux`. The D-Bus receiver (`DBusActivatable`) and QFileOpenEvent are called by the operating system and are kept;
  the URIs they receive are passed to the Primary Instance's argv entry point in the same way.
- Receiving starts as soon as the lock is taken, and execution starts only when ready: requests that arrive before the services are ready are queued in arrival order, so files and links opened during startup are not lost.
- The QSharedMemory single-instance lock is kept: on Windows `listen` is not exclusive, so it cannot double as the lock. Segments left by a crash are cleaned up by Qt: when the same object calls `create` again,
  it first deletes the segment for the previous key if no process is attached, so the election loop takes the lock on its second round. There is no extra attach/detach cleanup:
  under concurrent startup that would delete the segment the winner has just created and not yet attached to, producing two Primary Instances.
- The lock is released only after the Engine has finished writing its data, so a new Primary Instance never writes tasks at the same time as a process that is exiting.
- The lock and the socket are per user (by uid on Unix) and are no longer mutually exclusive with older versions whose lock key was `DESKTOP_ID`.
- An argv invoked as `ghd` is always a subcommand: a mistyped subcommand reports a usage error and does not fall back to opening a link.
  Otherwise, with no Primary Instance, a process with a mistyped command would start as a GUI inside the Agent's shell.
- In packaged builds Nuitka replaces `sys.argv[0]` with the real path, so the entry point uses `__compiled__.original_argv0` to decide whether it was invoked as `ghd`.
  `EXECUTABLE_PATH` wants the real path and still uses `sys.argv[0]`.
- When stdout is a terminal the JSON is only indented, not turned into a table as gh does: some Agents run commands in a pseudo-terminal, and switching output format by TTY would stop them getting JSON.

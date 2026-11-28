# Seeding is not a Task Run

For BitTorrent and eD2k, the Task Run ends as soon as the download completes and the Task
becomes COMPLETED. The Seeding that follows is separate work whose lifecycle the app manages:
it takes no task slot and does not block the Plan, the completion notice, or sleep
inhibition. A Task has at most one piece of active work at a time: a Task Run or Seeding.
The app only knows that "a completed Task can keep serving others, and the user can switch
that on and off". Protocol knowledge such as share ratio, time limits, peers and upload rate
stays in the pack and plugs in through one seam, `Task.runSeeding(isManual)`: a normal return
means it ended on its own, cancellation means it was stopped.

## Considered Options

- **Stay RUNNING while seeding and exempt it from the slot with `usesSlot`** (the approach
  before `d65b373e`): the Step is RUNNING while the Task should count as complete, so status
  derivation, the task list, the Plan and the completion notice all need exceptions, and it
  breaks "zero or one Task Run".
- **Keep seeding entirely inside the pack and have the app expose lifecycle hooks**: the pack
  cannot see startup, removal, Revive, exit, or files going missing, so it would need a set
  of `onCompleted`/`onRemoved`/… hooks, and each pack would rebuild the same state machine.
  That is a shallow module with two implementations.

## Consequences

- A normal exit does not change `shouldSeed`, so seeding resumes on the next launch; it is
  set to False only when a limit is reached or the user stops it.
- When the user starts seeding manually (`isManual=True`), the pack ignores the limits.
- `shouldSeed` defaults to False and `TaskService.add` sets it to True. Task Records from
  before the upgrade lack the field, so they do not all start seeding after the upgrade.
- On desktop, seeding does not prevent sleep; on Android, seeding counts toward keeping the
  foreground service alive. The first is "prevent sleep", the second is "prevent the process
  being killed".

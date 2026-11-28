# Thread ownership: D owns service state, L owns sockets, J enters only through request

The dispatcher thread D (the Qt main thread on desktop; the loop thread itself on Android)
owns all service state, and `cfg.set` is only called on D. The loop thread L owns sockets,
connections and coroutines. Android's JVM thread J owns no state; every engine call switches
to D through a single entry point, `request`.
After the de-Qt work, bind happened on D and close on L, and JVM threads modified
`_sessions`, `_pendingPair` and TaskService directly; stability dropped sharply as a result.

## Considered Options

- **Each engine method switches threads itself** (a decorator, or
  `run_coroutine_threadsafe().result()`): every one that is missed is a race, and the draft
  methods each doing it their own way is exactly this problem.
- **Add locks to the services**: that locks the symptom. Signals emit synchronously, which
  would carry the lock into Views and other services.

## Consequences

- J blocks until L has executed the call, which is equivalent to the `.result()` the draft
  methods used. An engine method must not block on L while waiting for L; anything that needs
  to wait is written as `async`.
- Starting and stopping the Loopback Server needs no state machine: all socket operations
  happen on L in submission order, so `stop(); start()` is correct even within one tick.

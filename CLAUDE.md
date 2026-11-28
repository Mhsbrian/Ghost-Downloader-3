# CLAUDE.md

## Principles

This is the constitution: where the rules below do not cover a case, decide by these.

- **Simple is better than complex.** (Zen)
- **Flat is better than nested.** (Zen): functions over classes, inline over jumps, three repeated lines over a premature abstraction
- **Explicit is better than implicit.** (Zen): pass dependencies in explicitly, inject config explicitly, and do not couple implicitly through module-level global state
- **Readability counts.** (Zen): code is read more often than it is written. Name things from the business point of view and avoid obscure words; "comments only say Why" assumes the code itself says What
- **Signal-driven actors.** A Service owns private state and communicates outward only through signals; a Service holds no reference to a View (a View may hold a reference to a Service in order to connect its signals)
- **General-purpose modules are deeper.** (Ousterhout): build only the functionality needed now, but design the interface to be general; special-purpose logic stays in the caller, and general mechanisms carry no special cases
- **YAGNI: trust internals, validate at boundaries.** No hypothetical defences, delete rather than comment out, and leave no backward-compatibility aliases
- **If the implementation is hard to explain, it's a bad idea.** (Zen)

## Naming

- Class names are PascalCase; functions and variables are camelCase
- Function names start with a verb (PowerShell style): `taskService.add()`, `featureService.parse()`
- Choose short, common words that someone reading the code for the first time can understand
- When the class name already gives the context, drop the redundant noun: `taskService.add()`, not `addTask()`
- Nouns are locked to GLOSSARY.md; do not use synonyms: `task`, not `download`; `name`, not `title`
- Do not mark module-internal functions with a `_` prefix; the module boundary is the encapsulation
- Name an actor after the business concept it owns. Banned: manager, controller, coordinator, provider, repository, facade, pipeline, context
- Booleans use an `is*` / `has*` / `can*` / `should*` prefix
- Signals are `{noun}{PastParticiple}` (`taskAdded`, `speedChanged`); when the class name already gives the context, `{PastParticiple}` alone is fine. Slots are `_on{Noun}{PastParticiple}`
- Lookups by noun use the noun form: `taskById(id)`, `categoryById(id)`. `find*` is reserved for searching the disk or PATH
- File system words: `folder` (definitely a directory), `file` (definitely a file), `path` (may be either)

## Verb table

The verb table exists to reduce cognitive load (Ousterhout): the same meaning uses the same verb everywhere, so a reader who sees the verb knows the side effects (will it touch the network, will it delete from disk) without reading the implementation. To express a meaning in the table, use the table's verb; if you use a verb from the table, it can only have the table's meaning. When a word outside the table is more accurate or more concise, use it directly, for example `register` for registering an association, or `submit` for handing a coroutine to an executor.

A name that is hard to choose is a design signal: when a function name needs two verbs (`saveAndNotify`), or can only use a verb that hides its side effects such as `handle`, `process` or `resolve`, the responsibility is unclear or the seam is in the wrong place.

| Verb | Meaning |
|---|---|
| `load` | Read locally persisted data or resources. Not fetch |
| `save` | Persist application state |
| `fetch` | Get data with one network request. Not load |
| `probe` | Query capabilities or metadata without creating a task |
| `parse` | Turn text or protocol output into application objects |
| `match` | Decide whether a candidate satisfies a rule |
| `find` | Search the local disk or PATH |
| `build` | Construct purely from known data, with no side effects. Not create |
| `create` | Create a real resource (spawn, allocate, connect). Not build |
| `to*` | Convert representation: `toSafeFilename`, `toPosixPath` |
| `set` | Assign local state; the caller supplies the final value. Not update |
| `update` | Recompute state from the caller's input. Not refresh |
| `refresh` | Re-query on its own initiative, with no caller input. Not update |
| `add` | Add a business object |
| `start` / `pause` / `stop` | Begin execution / user-visible pause / stop the current execution |
| `resume` | Resume at startup |
| `remove` | Detach from memory, the model or the UI without deleting from disk. Not delete |
| `delete` | Destructively delete from disk or from persisted records. Not remove |
| `clear` | Empty a collection, input, selection or cache |
| `mount` / `unmount` | Create / reclaim lazily managed widgets as they enter and leave the viewport |
| `flush` | Write buffered state to disk |
| `cancel` | Abandon asynchronous work without deleting records |
| `open` / `close` | Open / close a file, URL, socket or dialog |
| `reveal` | Show in the file manager |
| `run` | Execute a workflow step owned by the current actor |
| `supervise` | A worker's internal supervisor: samples progress, saves resume data |
| `patch` | Make a targeted modification to an existing binary structure. Not update |
| `install` | Put a runtime or binary on disk |
| `send` | Push data to another system, one way, with no response |
| `request` | Ask another actor to perform an action |
| `on*` | Qt slot, reaction to a signal, reaction to an event |

## Four-stage `__init__`

Every QWidget / QDialog subclass uses the same four-stage initialization:

```python
def __init__(self, parent=None):
    super().__init__(parent)
    self._initWidget()   # create and configure child widgets; connect no signals
    self._initLayout()   # assemble the layout: margins, spacing, addWidget
    self._bind()         # connect signals to slots; every widget already exists
```

## Anti-patterns (fix on sight)

**Violates Flat is better than nested:**
- A wrapper function that only dispatches with if/elif -> have the caller call the right function directly
- A class nested in a method that does not use the closure -> promote it to module level
- A function name that repeats a noun the class name already provides -> drop the noun

**Violates Explicit is better than implicit:**
- Module-level `global` mutable state posing as a singleton -> promote it to a class, or inject a frozen dataclass explicitly
- Passing structured data as a dict -> use a dataclass
- Passing a whole object but using only one of its methods -> pass a callable and keep the dependency as narrow as possible

**Violates YAGNI:**
- Several documents describing the same fact -> one fact, one place; link from the rest

**Violates Simple is better than complex:**
- Logic that is not this module's responsibility written in along the way -> keep a single responsibility

**Violates Readability counts:**
- A comment or document restating what the code already says -> delete it and let the code say What

## Writing

Documentation, comments and commit messages in this fork are written in English: plain and idiomatic, with no filler. Use straight quotes "" and `->` for arrows; do not use 「」, em dashes or middle dots.

User-interface source strings are the exception: they stay in Chinese, because the Chinese text is the translation key (see [ADR 0035](docs/adr/0035-crowdin-is-the-only-translation-writer.md)).

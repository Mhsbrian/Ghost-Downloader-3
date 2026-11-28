# Ghost Downloader

A multi-protocol downloader built on PySide6. The desktop app (Windows, macOS, Linux) and Android share the same business engine, and a browser extension captures resources and sends them to the app.

## Language

### Tasks

**Task**:
A download item the user can see. It has a Name (the base name of the output) and an Output Folder (the directory it downloads into).
Five states: WAITING, RUNNING, PAUSED, COMPLETED, FAILED. Persisted as a Task Record.
The state looks only at Task Steps that have not finished: a Task with some Steps completed that is then paused is still PAUSED.
_Avoid_: download, job; do not call the Name a title or filename; do not call the Output Folder a directory

**Saved Tasks**:
The Task Records loaded from the previous run when the app starts.

**Task Files**:
The downloaded files and temporary segment files that one Task produces.
_Avoid_: confusing them with Selectable File

**Name Conflict**:
The Name of a new Task is already taken in the Output Folder. The disk decides: a path is taken if a file or folder exists at it.
There are three ways to handle it (the Choice): keep both (the new Task uses a numbered Name), overwrite (the old file is moved to the trash; if it cannot be moved, fall back to keep both), and ask (a dialog lets the user choose).
When the occupant is an unfinished Task the Choice does not apply and it is always keep both.
The Name is fixed when the Task is added; a Task Run does not change the Name.
_Avoid_: same name, duplicate (reserved for duplicate links)

**Placeholder**:
The empty file or empty folder created when a Task is added, one for each final path it will produce (the output and its Side Files), to hold the Name.
If any of those paths is taken, that is a Name Conflict. Placeholders are held for as long as the Task exists and released when the Task is removed.
_Avoid_: placeholder file, lock file

**Default Folder**:
The base download directory the user sets in Settings. It is used for the `{default}` template in a Category, and as the initial Output Folder of a new Task when "use the last used folder" is off or nothing has been recorded yet. With that setting on, the Output Folder most recently confirmed or changed successfully through the UI takes priority; after the Default Folder is changed, new Tasks go back to the new Default Folder.
If the folder does not exist (for example an external drive is not connected) it is left as it is; the app does not change it on the user's behalf.
_Avoid_: download path, default directory

**Recent Folders**:
The list of folders the user has recently actually used as an Output Folder, for quick selection. Entries are removed only by the user, one at a time; a folder being temporarily missing does not affect the list.
A folder is recorded when a Task is added and when the Default Folder is changed to it.
_Avoid_: history paths, memory folders

**Side File**:
A companion file produced along with the output and prefixed with the output's Name: subtitles, danmaku, cover, torrent file.
_Avoid_: side product, sidecar; confusing it with Selectable File

**Part Path**:
`{final path}.ghd`, placed beside a final path to hold its unfinished data. It is a file when there is only a progress record and a folder when there are intermediate files too.
The output is written in place into the Placeholder. The Part Path is deleted when the Task completes. When a Task is removed the Part Path is always deleted, and "delete files" decides the fate of all outputs, including unfinished ones.
_Avoid_: Part Folder, work folder, temp, cache, Staging (Staging means where update downloads land)

**Replace**:
When a new Task takes the path of an old Task Record, the old Task Record is removed and the new Task takes its place. Only the record is removed; nothing is deleted from disk.
_Avoid_: merge, overwrite (overwrite refers to files on disk)

**Relink**:
Giving the same file a new address, usually because the original link has expired. The existing progress is kept and the download continues; a new link that maps to a different kind of Task or to different file content is rejected. Only Tasks whose addresses can expire offer Relink.
_Avoid_: edit link, replace task (confused with Replace)

**Missing**:
The output of a completed Task is not on disk. The cause may be deletion, moving or renaming; the app does not distinguish.
A Missing Task is still COMPLETED. The user can remove it, or turn on automatic removal.
_Avoid_: deleted, file does not exist

**Pausable**:
Whether a Task can be paused; a derived property. It depends on whether the currently running Step supports resuming from a checkpoint.
When a non-pausable Task Run is interrupted (exit, crash, network loss) the Task is FAILED and does not restart automatically; a retry starts from the beginning. Live M3U8 is the exception: an interruption ends the recording and the Task is COMPLETED.

**Finish**:
The user ends a Task Run that is not pausable and has no File Size; what has been written is the output, and the Task becomes COMPLETED. The UI label is "Stop & Finalize".
_Avoid_: stop (which means stopping execution and does not include turning into completed)

**Checksum**:
A check value the user computes for a completed output with a chosen algorithm. One value is stored per algorithm, persisted with the Task Record, and cleared on redownload.
Computing a Checksum is not a Task Run and does not change the Task's state.
_Avoid_: hash, digest, hash value

**Task Error**:
A known failure during task execution: a server error, not enough disk space, a runtime that is not installed, and so on. A Task has a single error boundary.

**File Size**:
The number of bytes of the output on disk, that is, its length without transfer compression. A size reported by the browser may be the compressed length and is only an initial value; the server's answer at the start of the Task Run is authoritative. If the server's Range slices compressed bytes, the total length it reports is just as untrustworthy.
_Avoid_: totalBytes, content-length

### File selection

**Selectable File**:
One checkable download unit inside a multi-file Task: a repository file, a playlist video, a page of a multi-part video, or a file in a torrent.
The selection may be changed in any Task state; a deselected file keeps its partial progress.
When a Task has more than one Selectable File, the output is a folder named after the Name; with only one, the output is that file itself.
Archives are the exception: with everything selected, the output is the archive itself; with a partial selection, the output is a folder named after the Name without its extension.
_Avoid_: confusing it with Task Files

**Revive**:
A completed Task returns to the downloading state because newly selected files or newly enabled Side Files leave work to download. It applies only to a Task in the COMPLETED state.

**Trim**:
Downloading only the part of the audio or video between given start and end times. When enabled on a single-file Task, the start and end times are appended to the Name; on a multi-file Task, they are appended to the file name of the corresponding Selectable File.
_Avoid_: clip, cut, slice, edit

### Task creation

**Task Options**:
The application-level options used to parse, create or edit a Task.
_Avoid_: payload (used only at the raw transport seam)

**Task Parser**:
A capability provided by a FeaturePack that turns Task Options into a Task. It declares a priority and matching rules.

**Task Draft**:
The unconfirmed state of tasks before the user confirms them. It contains one or more Draft Items, each tracking one URL
and in one of three states: Parsing, Resolved (holding a Task), Failed. Failed is not a terminal state.
On confirmation, Resolved items are added; Failed items stay in the Task Draft and count as abandoned only when the user closes it; Parsing items continue in the background and return to the Task Draft if they fail.
When adding a Task fails (for example the Output Folder cannot be created), it returns to the Task Draft for the user to change and confirm again.
_Avoid_: pending task, unconfirmed task

**Wrapped Link**:
A link that encodes and wraps another downloadable link: Thunder (thunder), QQ Xuanfeng (qqdl), FlashGet (flashget). The link that comes out is called the Inner Link.
At every entry point a Wrapped Link behaves exactly as if its Inner Link had been given directly; the Task records only the Inner Link. Only one layer is unwrapped.
_Avoid_: encrypted link (Base64 is not encryption), proprietary link, conversion

**Info Hash**:
The identifier of a torrent's content, written as 40 hexadecimal digits or 32 Base32 characters. When added actively, an Info Hash given on its own behaves the same as a magnet link containing only it; the Task records the magnet link. Passive Capture does not recognize it.
_Avoid_: signature code, hash link

**Resource**:
A downloadable item captured by the browser extension. Browser Service converts it into Task Options, and it then enters the task creation flow.
_Avoid_: confusing it with "resource" in the general sense

**Scheme Association**:
Having the system hand a link protocol (magnet, ed2k, ftp and so on) to Ghost Downloader to open. The protocols are declared by FeaturePacks.
On Windows and Linux it is registered at run time and the user can switch it on and off; on macOS and Android it is declared at install time and permanent, and only enters the "Open with" candidates without taking over as the default app.
_Avoid_: URL registration, protocol registration

**File Association**:
Having the system hand a kind of local file (.torrent, .m3u8 and so on) to Ghost Downloader to open, which enters the task creation flow. The file types are declared by FeaturePacks; platform differences are the same as for Scheme Association.
_Avoid_: file registration

**Passive Capture**:
Recognizing a link with a protocol prefix as a downloadable link when the user has not actively added a task (currently only from the clipboard); local paths do not count. The FeaturePack that would ultimately parse the link makes the judgement, and the user can turn it off per FeaturePack.
_Avoid_: automatic recognition, protocol filtering

**Wake Link**:
The `ghostdownloader://` link with which the browser extension brings up Ghost Downloader. launch opens the UI; wake only gets Browser Service, the Aria2 RPC Service and tasks running, without interrupting the user.
_Avoid_: URL Scheme (it would be confused with Scheme Association)

### Task execution

**Task Run**:
The current execution of a Task in the download loop. A Task has zero or one active Task Run at a time.
_Avoid_: execution, session

**Seeding**:
A completed Task continuing to provide its output to others. It is not a Task Run and takes no task slot, and the Task stays COMPLETED.
The user can switch it on and off at any time. After a limit is reached or the user turns it off it does not resume automatically; otherwise it resumes when the app starts.
_Avoid_: confusing it with Seed (Pack synchronization); sharing; a sixth Task state

**Bootstrap List**:
A list a Pack fetches from subscription URLs and uses to discover peers: the tracker list for BitTorrent, and the server list and KAD node list for eD2k.
The app fetches and caches it, and the Pack ships a built-in snapshot, so a usable copy exists at all times. Refreshing happens only in the background, and a Task never waits for it.
_Avoid_: Source (which refers to update distribution), node source, mirror

**Task Step**:
An executable step within a Task. A Task may have one or more Steps.
_Avoid_: stage, phase, action

**Overall Progress**:
The byte-weighted progress of all Tasks that are RUNNING and have a known size. When Tasks are running but none has a known size, the progress is indeterminate; when no Task is running, no progress is shown.
It is shown on the Dock icon and the taskbar button.
_Avoid_: taskbar progress, total download progress

**Subworker**:
One segment transfer unit within an HTTP or FTP Step, responsible for one byte range.
_Avoid_: worker, thread, chunk

### Informing the user

**Notice**:
A one-off event the user needs to be told about. It is complete once sent; it cannot be withdrawn and needs no resolution. It is delivered by Popup or by system notification; the user picks one of the two in Settings, or turns it off. A Notice that needs the user to act, or that could not be found again if missed, does not disappear automatically; the others disappear after a time.
_Avoid_: message, alert, event

**Popup**:
A card stacked at the bottom right of the screen, shown on top without taking focus. It carries a Notice, a Request or a Task Popup; one thing has only one card on screen.
_Avoid_: dialog, toast, alert

**Request**:
A question waiting for the user's decision, resolved once the user decides. There is zero or one Request of a given kind at a time.
_Avoid_: confusing it with Notice (a Notice is complete once sent; a Request gets resolved)

**Pair Request**:
A pending browser pairing request, resolved when the user approves or rejects it.
_Avoid_: pairing popup

**Clipboard Request**:
The Request that asks whether to take over a link, raised by the clipboard listener when the main window is not on screen and the user has asking turned on. With asking turned off, this Request is not raised. A newly recognized link replaces an old request that is still pending.
_Avoid_: clipboard popup

**Task Popup**:
The Popup that shows a new task's progress the first time it starts downloading. It has its own taskbar button, which shows the task's file icon, and it can be minimized. The user can have it shown as a popup or only on the taskbar. When the task completes or fails, a result prompt takes its place on the spot. From the moment it pops up until the Task Popup or the result prompt is closed, the task is a tracked task, and no separate Notice is sent when it completes.
_Avoid_: progress window, progress dialog, download popup

**Pair Token**:
The connection credential shared by Browser Service and the browser extension; the product of Pairing.
_Avoid_: key, password, token

### Application roles

**Primary Instance**:
The one Ghost Downloader process on the desktop that holds the tasks and services. A process started later hands its command line (argv and working directory) to it to execute, relays its reply and exits. When there is no Primary Instance, the process being started, or a process it launches, becomes the Primary Instance.
_Avoid_: main process, running instance, server

**Command Line Tool**:
The `ghd` command placed on PATH, for controlling Ghost Downloader from a terminal or an AI agent. The user installs and uninstalls it in Settings.
_Avoid_: CLI plugin, shell command

**Engine**:
All the platform-independent services together with their start and stop order. Desktop and Android share the same Engine, and platform differences are injected at construction.
_Avoid_: core, backend; it does not mean Android's Bridge

**Bridge**:
The adapter layer between Kotlin and the Engine on Android: it sends JVM calls into the Engine and pushes state to the UI.
_Avoid_: Engine (the Bridge owns no services)

**Task Service**:
The single public entry point that owns the user-visible task workflows.
_Avoid_: operating on a Task's state transitions directly

**Feature Service**:
Owns pack discovery, parser dispatch by priority, and the pack lifecycle. It dispatches Task Options to the matching Parser.

**FeaturePack**:
A full-stack vertical slice, self-contained from parser to card. It may provide a task parser, card, file type, binary runtime, page or setting group.
_Avoid_: module, extension

**Binary Runtime**:
A family of external executables that a FeaturePack can probe, install and uninstall. The install is done by the Binary Runtime itself and is not a Task.
_Avoid_: install task

**Install Folder**:
The folder the user chooses for one Binary Runtime. The app does not own it exclusively: install overwrites only that Runtime's own files, uninstall deletes only those files, and nothing else is touched.
_Avoid_: runtime directory, install path

**Browser Service**:
The protocol adapter for the browser extension: it receives extension messages, translates them into Task Service verbs, and returns the results.

**Aria2 RPC Service**:
A minimal compatible protocol adapter for aria2 JSON-RPC, existing only to receive tasks submitted by web pages and scripts. Its behaviour follows the original aria2 implementation.
_Avoid_: aria2 service (Ghost does not run aria2); what listens on the port is its Port Listener

**Port Listener**:
The application actor that listens on a port of the local loopback address as configured and owns all its connections. Browser Service and the Aria2 RPC Service each have one.
_Avoid_: Loopback Server, socket server

**Listen State**:
The single fact of whether a Port Listener is listening: off, starting, listening, failed (with the reason).
_Avoid_: inferring whether it is listening from a bound port or a task handle

**Clipboard Listener**:
The clipboard listener. It watches for clipboard changes and announces the links in them that qualify for Passive Capture.

**Category**:
A download category with its target directory rule. It matches file extensions to a category and resolves the download directory.
When a task does not specify a category, one is matched automatically by extension. Uncategorized means that the user explicitly chose no category, or that automatic matching found none.
_Avoid_: group, tag, type

**Coroutine Runner**:
The application actor that runs asynchronous work and bridges back to the UI thread.

**Download Speed Limit**:
The global cap on download rate, made up of whether it is enabled and the remembered rate. The rate is kept when the limit is turned off.
_Avoid_: upload limit, a protocol's own maximum speed

**Speed Meter**:
The global download speed monitor. It decides from the Download Speed Limit whether tasks wait.

**Signal Bus**:
The process-level event bus. It carries only application-level events that cross modules, not task or business signals.

**Client**:
An HTTP client with optional TLS fingerprint emulation.

**Plan**:
The intent "do X after all tasks complete": shut down, restart, sleep, quit the app, or open a file.

**Settings**:
Application-level user configuration.
_Avoid_: options (options are the input of each Task, not application configuration)

### App updates

**App Dir**:
The install directory currently in use.
_Avoid_: install dir, program folder

**Portable Folder**:
The directory named `GhostDownloader` inside the App Dir. In Portable mode the data lives here.
_Avoid_: saying "the GhostDownloader folder" on its own

**Data Folder**:
The folder that holds the application data. In Portable mode it is the Portable Folder; otherwise it is `GhostDownloader` under the system's user data directory. Paths inside the Data Folder move with it.
_Avoid_: APP_DATA_DIR, data directory, AppData

**Seed Features**:
The `features/` directory inside the App Dir. The read-only factory set of Packs, never modified at run time.
_Avoid_: factory packs, bundled packs

**Features Dir**:
The `features/` directory inside the Data Folder. The mutable run-time directory of Packs.
_Avoid_: confusing it with Seed Features

**Seed**:
Synchronizing Seed Features into the Features Dir by version number at startup. A Pack whose version is lower than the seed's is overwritten; one that is higher or equal is kept.
_Avoid_: copy, sync, migrate

**Uninstaller**:
The uninstall program and log that Inno Setup writes into the App Dir.
_Avoid_: setup, installer

**Patch**:
One incremental file for the app: generated per directory on desktop and per install package on Android.
_Avoid_: delta, diff

**Staging**:
The directory where update downloads land.
_Avoid_: cache, temp

**New Dir**:
The new tree, already built, beside the App Dir.
_Avoid_: dest, out

**Backup Dir**:
The old tree after the App Dir has been renamed out of the way.
_Avoid_: old, prev

**Updater**:
The out-of-process update program: it waits for the app to exit and then does Patch and Install.
_Avoid_: helper, installer

**Apply**:
Handing over an update that is ready: on desktop, stage the Packs at exit and start the Updater; on Android, invoke the system installer.
_Avoid_: install, commit

**Install**:
The Updater swapping the New Dir in as the App Dir.
_Avoid_: swap, rename, deploy

**Restructure**:
On macOS after Install, the Updater creates a symlink in `Contents/MacOS/` for every entry in `Contents/Resources/`.
_Avoid_: relocate, move

### Update distribution

**Origin**:
The authoritative host of app updates and companion binaries. Currently GitHub.
_Avoid_: "source of truth" as a term on its own; do not call it primary or the main mirror

**Source**:
One hosting endpoint from which the client races to fetch update metadata and assets. The current set is github and gitcode.
_Avoid_: Mirror, CDN, channel

**Publish**:
Putting a new version of a Pack on the Origin, from which point clients can receive it. It happens only when the Pack's version number changes and is unrelated to app releases.
_Avoid_: ship, package, release (which refers to the app)

### Network

**Proxy**:
The proxy server that download connections go through. Three modes: off, detect the system proxy automatically, custom.
The custom address the user last entered is saved separately and is still there after switching to another mode and back.
_Avoid_: confusing it with Proxy Site

**Tunnel**:
The optional VPN connection that every download connection goes through while it is on. It runs inside the app, as a helper process the app owns, and affects no other program on the machine. While it is on but not running, connections fail; they never go out direct.
With the Tunnel on, the Proxy setting is not used.
_Avoid_: VPN (as a name in code), proxy, system VPN

**Tunnel Profile**:
The one WireGuard (`.conf`) or OpenVPN (`.ovpn`) file the user imported for the Tunnel. The app keeps its own copy in the Data Folder; the file the user picked is not touched again.
_Avoid_: VPN config (as a name in code), tunnel settings

**Headers Preset**:
A reusable set of default HTTP request headers. The one currently selected is copied into a Task as its initial request headers when the Task is created; changing or deleting a preset does not affect existing Tasks.
_Avoid_: default request headers, header template

**Identity Preset**:
A preset that matches a client fingerprint and User-Agent to requests by domain wildcard rules. When enabled it takes effect automatically by host name, and it can also be specified explicitly in the Task options.
_Avoid_: Identity Rule, client preset, UA rule

### GitHub acceleration

**Proxy Site**:
A third-party reverse proxy that forwards a download with the GitHub file URL as a path prefix.
_Avoid_: Mirror, Source, CDN; do not shorten it to "proxy" (reserved for Proxy)

**Auto Site**:
One of the ways to choose a site: at parse time each task races the direct connection against every Proxy Site and takes the first acceptable response. The winner is not remembered across tasks.
_Avoid_: speed test, fastest site (it does not compare all the results)

### HuggingFace acceleration

**Mirror Site**:
A third-party site that fully replicates the HuggingFace API and is reached by substituting the domain, such as hf-mirror.com.
_Avoid_: Proxy Site (that is path-prefix forwarding), mirror source

**Gated Repo**:
A repository whose files can be downloaded only after the user accepts its terms on the HuggingFace website and is approved.
_Avoid_: private repository (a different kind of permission), protected repository

**Access Token**:
A credential the user generates on HuggingFace that represents their identity for accessing Gated Repos and private repositories.
_Avoid_: confusing it with Pair Token; key, API Key

## Example dialogue

> **Dev:** "When the user presses pause, do we delete the Task?"
> **Domain expert:** "No. Pause stops the Task Run. The Task Record and the Task Files are kept."

> **Dev:** "When the user presses redownload, do we create a new Task?"
> **Domain expert:** "No. Redownload stops the Task Run, deletes the Task Files, resets the same Task, and starts a new Task Run."

# Ghost Downloader Browser Extension

A browser extension for Chromium / Firefox. It captures downloadable resources on a page and sends them to the desktop app over a persistent connection.

It shares the definitions of **Resource** and **Task Options** with the desktop app (see the root GLOSSARY.md).

## Language

### Upstream dependency

**cat-catch**:
An embedded third-party open-source extension that provides two capability surfaces: media playback control, and page tools switched on manually per tab (recording, cache capture, Deep Search and so on).
It takes no part in the Media Button's default path; MSE Probe was rewritten as an independent implementation modelled on cat-catch, and it only emits signals and caches no data.
_Avoid_: conflating cat-catch features with the in-house Page Media system

**Deep Search**:
A cat-catch page tool: it inspects the data handled by page scripts to find media URLs and HLS keys that do not appear as media requests.
Media it discovers enters the Resource Cache as a Resource.
_Avoid_: deep sniffing

### Desktop connection

**Desktop Bridge**:
The persistent connection to the desktop Browser Service. It supports automatic reconnection and offline queueing.
While offline, download requests are put in the Task Queue and flushed automatically after reconnecting.
_Avoid_: desktop connection, socket

**Pairing**:
The authorization flow before the Desktop Bridge connects. After the user confirms the authorization in the desktop app, the extension receives the connection credential.

**Task Queue**:
The extension-side offline send queue. It holds download requests while the Desktop Bridge is unreachable and sends them one by one after reconnecting.
_Avoid_: confusing it with the desktop app's Task Queue; this one is the extension-side offline buffer

**Connection State**:
The Desktop Bridge's connection state: missing\_token, connecting, authenticating,
connected, unauthorized, disconnected. The Popup UI shows its connection indicator from it.

**Task Summary**:
A summary of a task pushed by the desktop. The extension does not own Tasks; it owns only Task Summaries, as a read-only view of task state.

### Resource capture

**Resource Bridge**:
The resource capturer. It captures downloadable resources from network requests (and, with Deep Search on, also receives resources discovered by page scripts),
stores them in the Resource Cache, and converts them into Task Options the desktop understands.
_Avoid_: resource manager

**Resource Cache**:
The in-memory cache of captured resources. It also keeps the Header Snapshot, a snapshot of the request headers of the network request,
so that the desktop app can reuse the browser's credentials to download resources that require sign-in.
_Avoid_: resource store, resource map

**Resource Kind**:
The category a Resource belongs to: video, audio, PDF, image, archive, document, spreadsheet, other.
The Popup resource panel filters by it. A media file is classed as video or audio by the track it feeds; a Manifest is not a track and is always classed as video.
_Avoid_: category, filter type

**Manifest**:
A streaming manifest (m3u8, mpd) that describes a stream. It can belong to a video, but its bytes never go into a SourceBuffer, so it is never a track.
_Avoid_: playlist, stream URL

### Page media

**Page Media**:
The media detection and attribution system on the content-script side. It detects media playing on the page, attributes network URLs
to specific video elements, and gives the user a download button. It consists of four cooperating layers:
MSE Probe → Attribution Engine → Media Button, with Resolution Strategy supplying the per-site resolution logic.
Page Media and Resource are not two independent paths: the Media Button uses the tab's Resources as fallback candidates
and reuses a Resource's request headers when sending; Page Media also adds duration, dimensions and cover to a Resource.
When the Media Button fails, the Popup resource panel is the fallback where the user picks by hand.

**MSE Probe**:
Observes the internals of the browser's media streaming and reports events to the Attribution Engine through the Attribution Signal.
It intercepts object URL creation, buffer addition, data appends and network requests
in order to establish "which network request fed which player".

**Attribution Signal**:
The communication channel between MSE Probe and the Attribution Engine across execution environments.
The two run in different script isolation environments, and the Signal is the only bridge between them.

**Attribution Engine**:
Attributes network URLs to the video element that is playing. Its core data model is the Video Session.
It uses the Attribution Tier to judge attribution confidence and the Attribution Ledger to arbitrate disputes over URL ownership.

**Video Session**:
The unit in the Attribution Engine that tracks the lifecycle of one video element.
States: inert → armed → ready → waiting → resolving → dispatched / failed / refused.
It tracks every URL attributed to that video.
_Avoid_: video tracker, media session

**Attribution Tier**:
The grading of attribution confidence. It decides the priority of URL ownership, from the highest confidence (confirmed by a buffer append)
to the lowest (fallback to the only session). A higher tier can take URL ownership from a lower tier.

**MSE Lock**:
The ownership of a URL has been confirmed by MSE evidence (typical evidence: the bytes entered that video's SourceBuffer).
Once locked, ownership no longer transfers.
_Avoid_: confirmed, bound

**Clicked Video Match**:
Decides whether a URL carries the video the user clicked: same / other / unknown.
The evidence is exact: the video id on the page equals the video id in the URL, or the file's duration differs from that video element's duration by no more than one frame. A file is judged other only when it is more than one second longer than the video element.
During resolution, Clicked Video Match takes precedence over MSE Lock, and MSE Lock takes precedence over capture time.
_Avoid_: page video

**Source File**:
The file that contains the samples currently playing in a SourceBuffer: the sample bytes the player appended appear unchanged in that file.
For videos that share the same piece of music, the audio may have several Source Files.
When the Source File is known it decides directly what is downloaded, ahead of Clicked Video Match and MSE Lock.
_Avoid_: content lock, origin file

**Attribution Ledger**:
The ledger of URL ownership across sessions. It arbitrates when several Video Sessions compete for the same URL
(for example in preload scenarios where several videos share the same CDN URL).

**Media Button**:
The download button that floats over active media. When clicked it asks the Attribution Engine to resolve,
and once it has a Resolution it sends it to the Resource Bridge to forward to the desktop. The user can switch it on or off globally in the Popup.
_Avoid_: Download Button

**Media Button Style**:
The global appearance preference for the Media Button: standard (icon plus text) or compact (icon only). It applies to all websites.
_Avoid_: compact mode

**Resolution Strategy**:
Download resolution logic dispatched per site (YouTube, Instagram/Facebook, generic).
A pure function that cannot call back into the Attribution Engine. It outputs a Resolution.

**Resolution**:
The output of a Resolution Strategy. Three outcomes:
selection (a download decision), pending (waiting for more information), refused (declines to handle it).

**Selection**:
The download decision within a Resolution. Four forms:
single (one file), stream (streaming segments), merge (video + audio merged), external (handed to an external tool on the desktop side).

### Media control

**Media Bridge**:
Media playback control. It gets the video playback state and sends control commands through the cat-catch content script.
The Media Snapshot is the single source of truth.

**Media Snapshot**:
A snapshot of the current tab's media playback state. It contains the playlist, the current index and the play/pause state.
It removes the split state that comes from having several data sources.

### Feature switches

**Feature Bridge**:
Management of per-tab feature switches. There are two kinds of switch: dynamically injected (takes effect immediately when toggled)
and reload-required (the page must be reloaded after toggling). They are persisted to local storage and reconciled with the list of active tabs on load.

### Popup communication

**Popup Protocol**:
The typed communication protocol between the Popup and the background.
Commands come in two kinds: StateCommand (query state) and ActionCommand (perform an action).
_Avoid_: popup API, popup bridge

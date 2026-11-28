# The app fetches Bootstrap Lists; each Pack ships a snapshot

BitTorrent's tracker list and eD2k's `server.met` and `nodes.dat` are all fetched by the app through the global proxy and cached as files on disk, keyed by subscription URL.
The engines only load local files. Each Pack ships a built-in snapshot that is used when there is no cache. Refreshing happens in the background after the Pack is activated, with a one-day expiry.
Creating a Task and starting an engine both use whatever list exists at that moment and never wait for a fetch.

## Considered Options

- **Let goed2kd download them itself at startup** (what eD2k did before this ADR): it bypasses the proxy and has no cache. If the download fails, or not a single server can be reached, goed2kd fails to start and every eD2k Task errors out with it; the UI gets no status either.
- **Wait for the first fetch to finish on first use**: there is still no list when offline, on first launch, or when every subscription fails, and creating a Task is slowed down by the network.
- **Store the cache in the config file** (what BitTorrent did before this ADR): the config file becomes a data store, binary files need base64, and the update time and entry count have to be stored separately, where they easily drift out of sync with the content.

## Consequences

- The update time is the cache file's modification time and the entry count is computed at load. The failure reason is kept only for the current run and no Notice is shown.
- The built-in snapshots must be updated by script before a release.
- DHT bootstrap nodes are not a Bootstrap List; they stay as constants in code.
- The app hands the eD2k engine several local list files, which needs goed2kd 0.2.4 or later. After the switch to Kelpie, its Python package checks the version at handshake.

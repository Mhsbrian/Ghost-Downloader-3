# Dispatch again by content after probe; Relink only swaps the address of the same file

Archives, torrents and streaming manifests must be claimed by the content of the file behind the link, and what the file is only becomes known after probe (for example a zip returned by `download.aspx?file=x`).
The source parsers (HttpParser, GitHubParser) probe, put `file` into the Task Options, and dispatch once more through `parser.delegate`. Format parsers claim by the name and type of `file`. If nobody claims it, or the claimer fails to parse it, Feature Service keeps dispatching down the list and falls back to an ordinary file.
Relink means "the same file at a new address": the Task that `parse` produces for the new link is handed to the original Task's `relink`, which validates it and replaces the underlying download step. A different kind of Task or different content is always rejected (#1015).

## Considered Options

- **Route: push Proxy Site down to the request layer and let format parsers claim first by URL suffix**: links without a suffix are not recognized, and it would mean changing the `run` signature in 10 packs and migrating old GitHub records.
- **FileParser: source parsers probe and hand the file to the format pack**: every source parser has to remember to hand over, m3u8 needs the original link, and passive capture would have to fake a file object. The seam is in the wrong place. Dispatching again through `parser.delegate` needs no new interface.
- **Separate `probe` and `probeRelink` interfaces on Feature Service, with a pre-built `HttpTaskStep` stuffed into `TaskOptions.template`**: this leaks the transport implementation into the model layer, and every parser that rewrites or accelerates links has to implement its own `probe`. Once everything is reduced to a single `parse` + `delegate`, Relink simply reuses `parse`.

## Consequences

- GitHubParser comes before the format parsers (priority 75): zips, torrents and m3u8 files on GitHub have a site chosen first and are then claimed by content. It only chooses a site for links that have not been probed.
- Resources for which the browser extension supplies a name and size do not trigger an extra `probe`. Those marked as supporting Range (not one-time links) get a `RemoteFile` built directly and are dispatched by content through `delegate`; those without Range support are treated as ordinary files directly, so a one-time link is not used up by an extra request.
- `Task.relink` receives the newly parsed Task. Only Tasks that support changing the link (`HttpTask`, `ZipTask`, `FFmpegTask`) implement `relink`, and they accept only a new address for the same file.

# The gitcode source serves raw files from CNB, not jsDelivr

`SOURCES["gitcode"].raw` used to be `cdn.jsdelivr.net/gh`. jsDelivr's `/gh/` path reads from GitHub and is unreliable in mainland China because of DNS poisoning; that CDN layer was only there because GitCode itself blocks raw binary downloads for anonymous visitors.

CNB (`cnb.cool/{repo}/-/git/raw/{ref}/{path}`) allows anonymous reads of public repositories and does not block binaries. App updates move only the raw files (`versions.json`, `dist/packs/*.zip`) to CNB. The `gitcode` API and release downloads, the four companion repositories, and other people's jsDelivr URLs in the BitTorrent tracker lists are unchanged.

The key is still called `gitcode`: the China Source has not changed, only the host of its raw files. The race is still won by the first 200 response. A stale-but-200 CNB can beat GitHub in mainland China; `sha256` checks, plus pushing to CNB with `git push` in the same CI job, keep that window short.

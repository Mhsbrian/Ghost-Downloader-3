# Kelpie replaces goed2kd and lives in a new repository

The eD2k engine, the engine process and the Python package are all renamed Kelpie and live in a new repository, `XiaoYouChR/Kelpie`.
`Python-eD2k` stops at v0.2.4 and is archived; new GD versions install only Kelpie.

## Considered Options

- **Rename `Python-eD2k` in place**: older GD versions would follow the redirect to Kelpie's latest release, find no `goed2kd-*` assets, and fail to install, unless every release carried alias assets forever.
- **Name only the new engine and keep the other names**: users would see two sets of names in the settings page, in code imports and in release assets.

## Consequences

- Older GD versions keep installing Python-eD2k v0.2.4 (which includes the disk-write fix) and never meet Kelpie, so Kelpie's protocol starts from a clean v1.
- Kelpie's first release ships with the in-house engine; GD migrates the interface only once.
- Kelpie reads the `state.json` written by goed2kd and the data directory `ed2k_data` is unchanged. Old goed2kd binaries are not cleaned up automatically.
- The version check is done by Kelpie's Python package at handshake; GD no longer compares versions itself.

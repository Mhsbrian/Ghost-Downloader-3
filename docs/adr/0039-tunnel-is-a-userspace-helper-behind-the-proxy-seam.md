# The Tunnel is a userspace helper behind the proxy seam, and it fails closed

The Tunnel sends every download connection through a WireGuard or OpenVPN connection without root, without a system network interface and without touching other programs. It does so by running sing-box as a helper process that keeps the VPN connection on its own userspace network stack and exposes it as a SOCKS5 port on loopback. `proxy()` in `app/config/cfg.py` returns that port whenever the Tunnel is on, so every consumer that already asks `proxy()` for its route (the Client, BitTorrent, eD2k, FTP, m3u8, yt-dlp) is covered by one branch in one function.

The Tunnel is a core service (`app/services/tunnel.py`), not a FeaturePack: it has to be in place before any pack opens a connection, and `app/` may not name a pack.

## Decisions

- **Fail closed.** `proxy()` returns the Tunnel address while the Tunnel is on, whether or not the helper is running. A missing helper, a missing Tunnel Profile or a crashed helper leaves a port nobody listens on, so connections fail instead of going out direct. Every pack's scheme list accepts `socks5h`, so no pack falls back to a direct connection either.
- **Names are resolved inside the Tunnel.** The address is `socks5h`, and the helper's config sends DNS to the resolver named in the Tunnel Profile (or, for OpenVPN, pushed by the server) through the Tunnel. The one lookup made outside is the VPN server's own name.
- **A new port and password on every start.** The Tunnel picks a free loopback port and a random password each time and stores both in config, the way Port Listener stores an auto-selected port. A helper left over from a crashed run cannot be mistaken for the current one, and no other local program can use the user's VPN.
- **The helper's config goes over stdin.** It contains the private key, so it is never written to disk. The Tunnel Profile itself is stored with owner-only permissions.
- **The helper is pinned.** sing-box is installed as a Binary Runtime on first use (about 31 MB, not bundled), at one fixed version with a checksum per platform in `app/tunnel.py`. It handles the user's VPN keys, so it does not follow the latest release; moving the pin is a code change.
- **BitTorrent and eD2k stop announcing the machine.** With the Tunnel on, libtorrent listens on loopback only (its listen sockets also carry DHT and uTP, so they can reach nothing but the Tunnel), UPnP, NAT-PMP and local peer discovery are off, and Kelpie's UPnP is off.
- **WebTorrent is off while the Tunnel is on.** libtorrent reaches `ws://` and `wss://` trackers and their peers over WebSocket and WebRTC, which ignore the proxy and ask a STUN server for the machine's public address. Those trackers are removed when a torrent is added and from running torrents when the Tunnel is switched on.
- **This machine's own addresses are reached directly.** Loopback addresses and `localhost` cannot be reached through a VPN, and nothing sent to them leaves the machine. LAN addresses still go through the Tunnel.
- **Running means the VPN answered.** WireGuard connects only when traffic arrives, so after the helper is up the Tunnel asks the resolver inside the VPN one question through the helper, and stays in the starting state until it answers. OpenVPN with a server-pushed resolver connects when the helper starts and is not probed.
- **The switch unlocks after the prerequisites.** Once the Tunnel is on, the helper's own download would have to go through it, so Settings only lets the user turn it on when the helper is installed and a Tunnel Profile is imported.
- **A Tunnel Profile is translated, never executed.** `PreUp`, `up`, `down` and similar script lines are ignored. An OpenVPN option outside the supported set is rejected by name rather than silently dropped.

## Considered Options

- **A system VPN interface (TUN)**: covers everything, but needs administrator rights and per-OS drivers, changes routing for the whole machine, and has to be undone after a crash.
- **Binding sockets to a VPN interface**: only libtorrent can do it, and the interface still needs root to create.
- **wireproxy**: smaller, but WireGuard only and with no UDP relay, which DHT and KAD need.
- **A FeaturePack**: reuses the pack's Runtime card plumbing, but activates after Saved Tasks are loaded and cannot be referred to from `proxy()`.

## Consequences

- A connection already open when the Tunnel is switched keeps its route until it ends; the switch applies to connections opened afterwards.
- BitTorrent and eD2k cannot accept incoming connections through the Tunnel, the same as through a Proxy.
- A wrong key or endpoint leaves the Tunnel in the starting state; it does not fail.
- Android is not covered: its packaging lives outside this repository.
- New user-interface strings are translated in `gd3.en_US.ts` in this fork, which departs from [ADR 0035](0035-crowdin-is-the-only-translation-writer.md) for these strings.
- sing-box is GPL-3.0-or-later and is downloaded unmodified from its own releases; its licence asks that derivative works not use its name.

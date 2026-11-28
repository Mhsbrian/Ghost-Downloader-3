from __future__ import annotations

import asyncio
import os
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from ipaddress import ip_address
from pathlib import Path

from app.checksum import toChecksum
from app.config.cfg import TUNNEL_USERNAME
from app.config.paths import APP_DATA_DIR
from app.install import installArchive
from app.models.pack import BinaryRuntime, VersionInfo
from app.models.task import TaskError
from app.platform.android import IS_ANDROID
from app.platform.arch import MACHINE_ARCH
from app.platform.filesystem import deletePath
from app.sources import Repo, fetchReleaseAsset

TUNNEL_FOLDER = APP_DATA_DIR / "Tunnel"
# The resolver used inside the Tunnel when the profile names none
FALLBACK_DNS = "1.1.1.1"

SING_BOX_REPO = Repo("SagerNet/sing-box")
# The helper carries the user's VPN keys, so one audited version is pinned by checksum
# instead of following the latest release
SING_BOX_VERSION = "1.14.4"
SING_BOX_CHECKSUMS = {
    "darwin-amd64.tar.gz": "eae86b9b033bba50b7c44ab719e4bfac0aca05efd28483390ed3aa510f32db25",
    "darwin-arm64.tar.gz": "0d8c7f5ed5d587b0f1a5e9772a708ec3bfa4ac4c9329604b01d8d9c2ba406838",
    "linux-amd64.tar.gz": "699a1b510aa4396b2176d32d1181920399ebf1e267835da6f3b598d0f7c24968",
    "linux-arm64.tar.gz": "436441f76ee2f7fe21b5b2d426d3cb261a480455a704865789ad533e4273ec26",
    "windows-amd64.zip": "99185d75d314a07dbba4a130c8ad986cbeb629a07927975636b341ca61f991df",
    "windows-arm64.zip": "8cd0a4d0cd8cd480be5731ac31f17038969a42d12add9feb6e031fd43d85bbae",
}


@dataclass(frozen=True)
class Profile:
    """What a VPN config file says, as the two sing-box objects it becomes."""

    endpoint: dict
    dnsServer: dict


def toDnsServer(addresses: list[str]) -> dict:
    servers = [address for address in addresses if isIpAddress(address)]
    return {"type": "udp", "server": servers[0] if servers else FALLBACK_DNS, "detour": "tunnel"}


def isIpAddress(text: str) -> bool:
    try:
        ip_address(text)
    except ValueError:
        return False
    return True


def toList(text: str) -> list[str]:
    return [item.strip() for item in text.split(",") if item.strip()]


def parseWireGuard(text: str) -> Profile:
    interface: dict[str, str] = {}
    peers: list[dict[str, str]] = []
    section: dict[str, str] | None = None
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if line.lower() == "[interface]":
            section = interface
        elif line.lower() == "[peer]":
            section = {}
            peers.append(section)
        elif "=" in line and section is not None:
            key, value = line.split("=", 1)
            section[key.strip().lower()] = value.strip()

    if not interface.get("privatekey") or not interface.get("address"):
        raise TaskError("WireGuard 配置缺少 {name}", name="PrivateKey / Address")
    if not peers:
        raise TaskError("WireGuard 配置缺少 {name}", name="[Peer]")

    endpoint: dict = {
        "type": "wireguard",
        "address": toList(interface["address"]),
        "private_key": interface["privatekey"],
        "peers": [],
    }
    if "mtu" in interface:
        endpoint["mtu"] = int(interface["mtu"])
    for peer in peers:
        host, _, port = peer.get("endpoint", "").rpartition(":")
        if not peer.get("publickey") or not host or not port.isdigit():
            raise TaskError("WireGuard 配置缺少 {name}", name="PublicKey / Endpoint")
        item: dict = {
            "address": host.strip("[]"),
            "port": int(port),
            "public_key": peer["publickey"],
            "allowed_ips": toList(peer.get("allowedips", "0.0.0.0/0, ::/0")),
        }
        if "presharedkey" in peer:
            item["pre_shared_key"] = peer["presharedkey"]
        if "persistentkeepalive" in peer:
            item["persistent_keepalive_interval"] = int(peer["persistentkeepalive"])
        endpoint["peers"].append(item)
    return Profile(endpoint, toDnsServer(toList(interface.get("dns", ""))))


# OpenVPN directives that only matter to a client owning a system network interface,
# or that would run a program: a userspace Tunnel ignores them
OPENVPN_IGNORED = frozenset({
    "client", "pull", "tls-client", "dev", "dev-type", "key-direction", "nobind", "persist-key", "persist-tun", "verb", "mute",
    "mute-replay-warnings", "resolv-retry", "auth-nocache", "auth-retry", "script-security", "setenv",
    "setenv-safe", "sndbuf", "rcvbuf", "fast-io", "float", "redirect-gateway", "route", "route-ipv6",
    "route-delay", "route-method", "route-metric", "block-outside-dns", "register-dns", "pull-filter",
    "ignore-unknown-option", "connect-retry", "connect-retry-max", "connect-timeout", "server-poll-timeout",
    "hand-window", "tran-window", "up", "down", "tun-ipv6", "tun-mtu-extra", "ping-timer-rem", "ncp-ciphers",
    "ncp-disable", "single-session", "tls-exit", "user", "group", "daemon", "log", "log-append", "status",
    "management", "management-query-passwords", "push-peer-info", "disable-occ", "allow-pull-fqdn",
})
OPENVPN_TEXT_OPTIONS = {
    # sing-box takes `cipher` only for static keys; OpenVPN itself treats it as the fallback data cipher
    "cipher": "data_ciphers_fallback", "data-ciphers-fallback": "data_ciphers_fallback",
    "auth": "auth", "allow-compression": "allow_compression",
}
OPENVPN_NUMBER_OPTIONS = {"mssfix": "mss_fix", "fragment": "fragment", "tun-mtu": "mtu"}
OPENVPN_SECONDS_OPTIONS = {"ping": "ping_interval", "ping-restart": "ping_restart", "reneg-sec": "renegotiate_interval"}
OPENVPN_TLS_TEXT_OPTIONS = {
    "remote-cert-tls": "remote_certificate_tls", "tls-version-min": "version_min", "tls-cipher": "cipher",
    "tls-groups": "groups",
}
OPENVPN_TLS_BLOCKS = {"ca": "certificate", "cert": "client_certificate", "key": "client_key"}
OPENVPN_WRAP_BLOCKS = {"tls-auth": "tls_auth", "tls-crypt": "tls_crypt", "tls-crypt-v2": "tls_crypt_v2"}
OPENVPN_KEY_DIRECTIONS = {"0": "server", "1": "client"}
OPENVPN_BLOCK_PATTERN = re.compile(r"<([\w-]+)>\s*\n(.*?)\n\s*</\1>", re.DOTALL)


def toNetwork(proto: str) -> str:
    return proto.replace("-client", "")


def parseOpenVpn(text: str) -> Profile:
    blocks = {name: body.strip() for name, body in OPENVPN_BLOCK_PATTERN.findall(text)}
    endpoint: dict = {"type": "openvpn-client", "servers": []}
    tls: dict = {}
    options: dict[str, list[str]] = {}
    remotes: list[list[str]] = []
    dns: list[str] = []
    for line in OPENVPN_BLOCK_PATTERN.sub("", text).splitlines():
        line = line.strip()
        if not line or line[0] in "#;":
            continue
        name, *args = line.split()
        if name == "remote":
            remotes.append(args)
        elif name == "dhcp-option":
            if len(args) == 2 and args[0].upper() == "DNS":
                dns.append(args[1])
        else:
            options[name] = args

    external = sorted(options.keys() & (OPENVPN_TLS_BLOCKS.keys() | OPENVPN_WRAP_BLOCKS.keys()))
    if external:
        raise TaskError("OpenVPN 配置引用了外部文件 {name}，请把内容内嵌到配置文件中", name=external[0])
    if options.get("dev-type") == ["tap"] or options.get("dev", [""])[0].startswith("tap"):
        raise TaskError("不支持 OpenVPN 的 {name} 选项", name="tap")

    network = toNetwork(options.pop("proto", ["udp"])[0])
    defaultPort = options.pop("port", options.pop("rport", ["1194"]))[0]
    for args in remotes:
        if not args:
            continue
        endpoint["servers"].append({
            "server": args[0],
            "server_port": int(args[1] if len(args) > 1 else defaultPort),
            "network": toNetwork(args[2]) if len(args) > 2 else network,
        })
    if not endpoint["servers"]:
        raise TaskError("OpenVPN 配置缺少 {name}", name="remote")

    for name, args in options.items():
        value = args[0] if args else ""
        if name in OPENVPN_IGNORED:
            continue
        if name in OPENVPN_TEXT_OPTIONS:
            endpoint[OPENVPN_TEXT_OPTIONS[name]] = value
        elif name in OPENVPN_NUMBER_OPTIONS:
            endpoint[OPENVPN_NUMBER_OPTIONS[name]] = int(value)
        elif name in OPENVPN_SECONDS_OPTIONS:
            endpoint[OPENVPN_SECONDS_OPTIONS[name]] = f"{int(value)}s"
        elif name in OPENVPN_TLS_TEXT_OPTIONS:
            tls[OPENVPN_TLS_TEXT_OPTIONS[name]] = value
        elif name == "keepalive":
            endpoint["ping_interval"], endpoint["ping_restart"] = f"{int(args[0])}s", f"{int(args[1])}s"
        elif name == "data-ciphers":
            endpoint["data_ciphers"] = value.split(":")
        elif name == "comp-lzo":
            endpoint["compression_lzo"] = value or "adaptive"
        elif name == "compress":
            endpoint["compression"] = value or "stub"
        elif name == "verify-x509-name":
            tls["server_name"] = value
            if len(args) > 1:
                tls["server_name_type"] = args[1]
        elif name == "explicit-exit-notify":
            endpoint["explicit_exit_notify"] = int(value or 1)
        elif name == "remote-random":
            endpoint["remote_random"] = True
        elif name == "route-nopull":
            endpoint["route_no_pull"] = True
        elif name == "auth-user-pass":
            if args:
                raise TaskError("OpenVPN 配置引用了外部文件 {name}，请把内容内嵌到配置文件中", name=name)
        else:
            raise TaskError("不支持 OpenVPN 的 {name} 选项", name=name)

    for name, key in OPENVPN_TLS_BLOCKS.items():
        if name in blocks:
            tls[key] = blocks[name]
    for name, kind in OPENVPN_WRAP_BLOCKS.items():
        if name in blocks:
            tls["control_wrap"] = {"type": kind, "key": blocks[name]}
            direction = OPENVPN_KEY_DIRECTIONS.get(options.get("key-direction", [""])[0])
            if kind == "tls_auth" and direction:
                tls["control_wrap"]["direction"] = direction
    if "certificate" not in tls:
        raise TaskError("OpenVPN 配置缺少 {name}", name="<ca>")
    endpoint["tls"] = tls

    if "auth-user-pass" in options:
        credentials = blocks.get("auth-user-pass", "").splitlines()
        if len(credentials) < 2:
            raise TaskError("OpenVPN 配置需要用户名和密码")
        endpoint["username"], endpoint["password"] = credentials[0].strip(), credentials[1].strip()

    # Without a resolver in the file, the one the server pushes is used
    dnsServer = toDnsServer(dns) if dns else {"type": "openvpn", "endpoint": "tunnel", "accept_default_resolvers": True}
    return Profile(endpoint, dnsServer)


PARSERS: dict[str, Callable[[str], Profile]] = {".conf": parseWireGuard, ".ovpn": parseOpenVpn}


def profileFile() -> Path | None:
    return next((path for suffix in PARSERS if (path := TUNNEL_FOLDER / f"profile{suffix}").is_file()), None)


def loadProfile() -> Profile | None:
    path = profileFile()
    if path is None:
        return None
    return PARSERS[path.suffix](path.read_text(encoding="utf-8", errors="replace"))


def needsCredentials(source: Path) -> bool:
    if source.suffix.lower() != ".ovpn":
        return False
    text = source.read_text(encoding="utf-8", errors="replace")
    return (re.search(r"^\s*auth-user-pass\s*$", text, re.MULTILINE) is not None
            and "<auth-user-pass>" not in text)


def saveProfile(source: Path, username: str = "", password: str = "") -> None:
    suffix = source.suffix.lower()
    if suffix not in PARSERS:
        raise TaskError("不支持的 VPN 配置文件：{name}", name=source.name)
    text = source.read_text(encoding="utf-8", errors="replace")
    if username:
        text += f"\n<auth-user-pass>\n{username}\n{password}\n</auth-user-pass>\n"
    PARSERS[suffix](text)

    deleteProfile()
    TUNNEL_FOLDER.mkdir(parents=True, exist_ok=True)
    # The file holds private keys: readable by the owner only
    with os.fdopen(os.open(TUNNEL_FOLDER / f"profile{suffix}", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600),
                   "w", encoding="utf-8") as file:
        file.write(text)


def deleteProfile() -> None:
    while (path := profileFile()) is not None:
        deletePath(path)


def buildConfig(profile: Profile, port: int, password: str) -> dict:
    return {
        # The helper reports every refused or timed-out connection as an error; only what stops it is kept
        "log": {"level": "fatal", "timestamp": False},
        "dns": {
            "servers": [{**profile.dnsServer, "tag": "tunnel-dns"}, {"type": "local", "tag": "local"}],
            "final": "tunnel-dns",
        },
        "inbounds": [{
            "type": "mixed", "listen": "127.0.0.1", "listen_port": port,
            "users": [{"username": TUNNEL_USERNAME, "password": password}],
        }],
        # The VPN server's own name is the one lookup that has to happen outside the Tunnel
        "endpoints": [{**profile.endpoint, "tag": "tunnel", "domain_resolver": "local"}],
        "outbounds": [{"type": "direct", "tag": "loopback", "domain_resolver": "local"}],
        "route": {
            # This machine's own addresses cannot be reached through a VPN, and nothing sent to them leaves it
            "rules": [
                {"ip_cidr": ["127.0.0.0/8", "::1/128"], "outbound": "loopback"},
                {"domain": ["localhost"], "outbound": "loopback"},
            ],
            "final": "tunnel",
            "default_domain_resolver": "tunnel-dns",
        },
    }


def buildAssetTarget() -> str:
    system = {"win32": "windows", "darwin": "darwin", "linux": "linux"}.get(sys.platform)
    if system is None:
        raise TaskError("当前平台暂不支持一键安装 {name}: {platform}", name="sing-box", platform=sys.platform)
    arch = "arm64" if MACHINE_ARCH == "arm64" else "amd64"
    return f"{system}-{arch}"


class TunnelRuntime(BinaryRuntime):
    name = "sing-box"
    canInstall = not IS_ANDROID

    def installFolder(self) -> Path:
        return TUNNEL_FOLDER

    async def probeVersion(self) -> VersionInfo:
        path = self.path()
        if not path:
            return VersionInfo("")
        process = await asyncio.create_subprocess_exec(
            path, "version",
            stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL,
        )
        stdout, _ = await process.communicate()
        lines = stdout.decode("utf-8", errors="ignore").splitlines()
        return VersionInfo(lines[0].removeprefix("sing-box version ").strip() if lines else "")

    async def fetchLatestVersion(self) -> str:
        return SING_BOX_VERSION

    def installedPaths(self) -> list[Path]:
        return [TUNNEL_FOLDER / ("sing-box.exe" if sys.platform == "win32" else "sing-box")]

    async def install(self, version: str, onProgress: Callable[[float], None]) -> None:
        target = buildAssetTarget()
        extension = "zip" if sys.platform == "win32" else "tar.gz"
        asset = f"sing-box-{SING_BOX_VERSION}-{target}.{extension}"
        archive = TUNNEL_FOLDER / asset
        TUNNEL_FOLDER.mkdir(parents=True, exist_ok=True)
        await fetchReleaseAsset(SING_BOX_REPO, f"v{SING_BOX_VERSION}", asset, archive, onProgress)
        if await toChecksum(archive, "sha256", lambda _: None) != SING_BOX_CHECKSUMS[f"{target}.{extension}"]:
            deletePath(archive)
            raise TaskError("安装包校验失败，可能已损坏，请重试")
        await installArchive(archive, TUNNEL_FOLDER, root=f"sing-box-{SING_BOX_VERSION}-{target}/", subtree="sing-box")


tunnelRuntime = TunnelRuntime()

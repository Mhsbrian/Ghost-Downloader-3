from __future__ import annotations

import asyncio
import os
import signal
import stat
import sys
from pathlib import Path

import pytest
from aiohttp import web

from app.client import buildClient
from app.config.cfg import cfg
from app.models.task import TaskError
from app.services.tunnel import TunnelStatus
from app.tunnel import (
    TUNNEL_FOLDER, buildConfig, deleteProfile, needsCredentials, parseOpenVpn, parseWireGuard, profileFile, saveProfile,
    tunnelRuntime,
)
from tests.helpers import waitUntil

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="Windows 不能把脚本当作可执行文件运行")

WIREGUARD = """
[Interface]
PrivateKey = cHJpdmF0ZS1rZXktcHJpdmF0ZS1rZXktcHJpdmF0ZTA=
Address = 10.2.0.2/32, fd00::2/128
DNS = 10.2.0.1, example.lan
MTU = 1380

[Peer]
PublicKey = cHVibGljLWtleS1wdWJsaWMta2V5LXB1YmxpYy1rZXk=
PresharedKey = c2hhcmVkLWtleS1zaGFyZWQta2V5LXNoYXJlZC1rZXk=
AllowedIPs = 0.0.0.0/0, ::/0
Endpoint = vpn.example.com:51820
PersistentKeepalive = 25
"""

OPENVPN = """
client
dev tun
proto udp
remote vpn.example.com 1194
remote 203.0.113.7 443 tcp
remote-cert-tls server
cipher AES-256-GCM
auth SHA256
data-ciphers AES-256-GCM:CHACHA20-POLY1305
key-direction 1
reneg-sec 0
auth-user-pass
verb 3
<ca>
-----BEGIN CERTIFICATE-----
Y2E=
-----END CERTIFICATE-----
</ca>
<tls-auth>
-----BEGIN OpenVPN Static key V1-----
00
-----END OpenVPN Static key V1-----
</tls-auth>
"""


@pytest.fixture(params=["desktop", "android"])
def engine(request, startEngine):
    return startEngine(request.param)


@pytest.fixture
def tunnel(engine):
    return engine.tunnel


@pytest.fixture
def helperLog(tmp_path, monkeypatch) -> Path:
    path = tmp_path / "helper.log"
    path.touch()
    monkeypatch.setenv("FAKE_SING_BOX_LOG", str(path))
    return path


def installHelper() -> None:
    source = (Path(__file__).parent / "samples" / "fake_sing_box.py").read_text(encoding="utf-8")
    path = tunnelRuntime.installedPaths()[0]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!{sys.executable}\n{source}", encoding="utf-8")
    path.chmod(0o755)


def saveWireGuard(folder: Path) -> None:
    source = folder / "home.conf"
    source.write_text(WIREGUARD, encoding="utf-8")
    saveProfile(source)


def helperPid(helperLog: Path) -> int:
    return int(next(line for line in helperLog.read_text().splitlines() if line.startswith("pid:"))[4:])


def isAlive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


async def fetch(url: str) -> str:
    client = buildClient()
    try:
        return await (await client.get(url)).text()
    finally:
        client.close()


async def targetHandler(request: web.Request) -> web.Response:
    return web.Response(text="content")


async def test_enable_sends_fetch_through_tunnel(tunnel, startServer, helperLog, tmp_path):
    installHelper()
    saveWireGuard(tmp_path)
    url = await startServer(targetHandler)

    cfg.set(cfg.isTunnelEnabled, True)
    await waitUntil(lambda: tunnel.state.status == TunnelStatus.RUNNING)

    assert await fetch(url) == "content"
    assert url.removeprefix("http://").removesuffix("/file") in helperLog.read_text().splitlines()


async def test_enable_stays_starting_until_vpn_server_answers(tunnel, helperLog, tmp_path):
    installHelper()
    saveWireGuard(tmp_path)
    offline = Path(f"{helperLog}.offline")
    offline.touch()

    cfg.set(cfg.isTunnelEnabled, True)
    await waitUntil(lambda: helperLog.read_text().startswith("pid:"))
    await asyncio.sleep(0.5)
    assert tunnel.state.status == TunnelStatus.STARTING

    offline.unlink()
    await waitUntil(lambda: tunnel.state.status == TunnelStatus.RUNNING, timeout=10)


async def test_enable_without_helper_blocks_fetch(tunnel, startServer, tmp_path):
    saveWireGuard(tmp_path)
    url = await startServer(targetHandler)

    cfg.set(cfg.isTunnelEnabled, True)
    await waitUntil(lambda: tunnel.state.status == TunnelStatus.FAILED)

    assert tunnel.state.error.params == {"name": "sing-box"}
    with pytest.raises(Exception):
        await fetch(url)


async def test_enable_without_profile_blocks_fetch(tunnel, startServer, helperLog):
    installHelper()
    url = await startServer(targetHandler)

    cfg.set(cfg.isTunnelEnabled, True)
    await waitUntil(lambda: tunnel.state.status == TunnelStatus.FAILED)

    with pytest.raises(Exception):
        await fetch(url)


async def test_helper_exit_blocks_fetch(tunnel, startServer, helperLog, tmp_path):
    installHelper()
    saveWireGuard(tmp_path)
    url = await startServer(targetHandler)
    cfg.set(cfg.isTunnelEnabled, True)
    await waitUntil(lambda: tunnel.state.status == TunnelStatus.RUNNING)

    os.kill(helperPid(helperLog), signal.SIGKILL)
    await waitUntil(lambda: tunnel.state.status == TunnelStatus.FAILED)

    with pytest.raises(Exception):
        await fetch(url)


async def test_delete_helper_blocks_fetch(engine, tunnel, startServer, helperLog, tmp_path):
    installHelper()
    saveWireGuard(tmp_path)
    url = await startServer(targetHandler)
    cfg.set(cfg.isTunnelEnabled, True)
    await waitUntil(lambda: tunnel.state.status == TunnelStatus.RUNNING)
    pid = helperPid(helperLog)

    tunnelRuntime.delete()
    engine.runtimeStatusService.invalidate(tunnelRuntime)
    await waitUntil(lambda: tunnel.state.status == TunnelStatus.FAILED)

    assert not isAlive(pid)
    with pytest.raises(Exception):
        await fetch(url)


async def test_disable_closes_helper_and_fetches_direct(tunnel, startServer, helperLog, tmp_path):
    installHelper()
    saveWireGuard(tmp_path)
    url = await startServer(targetHandler)
    cfg.set(cfg.isTunnelEnabled, True)
    await waitUntil(lambda: tunnel.state.status == TunnelStatus.RUNNING)
    pid = helperPid(helperLog)

    cfg.set(cfg.isTunnelEnabled, False)
    await waitUntil(lambda: tunnel.state.status == TunnelStatus.OFF)

    assert not isAlive(pid)
    assert await fetch(url) == "content"


async def test_stop_closes_helper(engine, startEngine, helperLog, tmp_path):
    installHelper()
    saveWireGuard(tmp_path)
    cfg.set(cfg.isTunnelEnabled, True)
    await waitUntil(lambda: engine.tunnel.state.status == TunnelStatus.RUNNING)
    pid = helperPid(helperLog)

    startEngine()

    assert not isAlive(pid)


def test_parse_wireguard_keeps_keys_peers_and_resolver():
    profile = parseWireGuard(WIREGUARD)

    assert profile.endpoint == {
        "type": "wireguard",
        "address": ["10.2.0.2/32", "fd00::2/128"],
        "private_key": "cHJpdmF0ZS1rZXktcHJpdmF0ZS1rZXktcHJpdmF0ZTA=",
        "mtu": 1380,
        "peers": [{
            "address": "vpn.example.com",
            "port": 51820,
            "public_key": "cHVibGljLWtleS1wdWJsaWMta2V5LXB1YmxpYy1rZXk=",
            "allowed_ips": ["0.0.0.0/0", "::/0"],
            "pre_shared_key": "c2hhcmVkLWtleS1zaGFyZWQta2V5LXNoYXJlZC1rZXk=",
            "persistent_keepalive_interval": 25,
        }],
    }
    assert profile.dnsServer == {"type": "udp", "server": "10.2.0.1", "detour": "tunnel"}


def test_parse_wireguard_without_peer_fails():
    with pytest.raises(TaskError):
        parseWireGuard("[Interface]\nPrivateKey = a\nAddress = 10.0.0.2/32\n")


def test_parse_openvpn_keeps_servers_keys_and_credentials():
    profile = parseOpenVpn(OPENVPN + "<auth-user-pass>\nalice\nsecret\n</auth-user-pass>\n")

    assert profile.endpoint["servers"] == [
        {"server": "vpn.example.com", "server_port": 1194, "network": "udp"},
        {"server": "203.0.113.7", "server_port": 443, "network": "tcp"},
    ]
    assert (profile.endpoint["username"], profile.endpoint["password"]) == ("alice", "secret")
    assert profile.endpoint["data_ciphers"] == ["AES-256-GCM", "CHACHA20-POLY1305"]
    assert profile.endpoint["renegotiate_interval"] == "0s"
    assert profile.endpoint["tls"]["certificate"].startswith("-----BEGIN CERTIFICATE-----")
    assert profile.endpoint["tls"]["remote_certificate_tls"] == "server"
    assert profile.endpoint["tls"]["control_wrap"]["type"] == "tls_auth"
    assert profile.endpoint["tls"]["control_wrap"]["direction"] == "client"
    assert profile.endpoint["data_ciphers_fallback"] == "AES-256-GCM"
    assert "cipher" not in profile.endpoint
    assert profile.dnsServer == {"type": "openvpn", "endpoint": "tunnel", "accept_default_resolvers": True}


def test_build_config_resolves_names_and_routes_everything_inside_tunnel():
    config = buildConfig(parseWireGuard(WIREGUARD), 14380, "secret")

    assert config["route"]["final"] == "tunnel"
    assert [rule["outbound"] for rule in config["route"]["rules"]] == ["loopback", "loopback"]
    assert config["route"]["rules"][0]["ip_cidr"] == ["127.0.0.0/8", "::1/128"]
    assert config["dns"]["final"] == "tunnel-dns"
    assert config["dns"]["servers"][0] == {"type": "udp", "server": "10.2.0.1", "detour": "tunnel", "tag": "tunnel-dns"}
    assert config["inbounds"][0]["listen"] == "127.0.0.1"
    assert config["inbounds"][0]["users"] == [{"username": "gd3", "password": "secret"}]


@pytest.mark.parametrize("line", ["ca ca.crt", "dev tap", "plugin /usr/lib/openvpn/auth.so"])
def test_parse_openvpn_with_unsupported_option_fails(line):
    with pytest.raises(TaskError):
        parseOpenVpn(OPENVPN.replace("auth-user-pass\n", "") + line + "\n")


def test_save_openvpn_profile_asks_for_credentials_once(config, tmp_path):
    source = tmp_path / "work.ovpn"
    source.write_text(OPENVPN, encoding="utf-8")
    assert needsCredentials(source)
    with pytest.raises(TaskError):
        saveProfile(source)

    saveProfile(source, "alice", "secret")

    assert needsCredentials(profileFile()) is False


def test_save_profile_replaces_previous_and_hides_it_from_other_users(config, tmp_path):
    source = tmp_path / "work.ovpn"
    source.write_text(OPENVPN.replace("auth-user-pass\n", ""), encoding="utf-8")
    saveProfile(source)

    saveWireGuard(tmp_path)

    assert [path.name for path in TUNNEL_FOLDER.iterdir()] == ["profile.conf"]
    assert stat.S_IMODE(profileFile().stat().st_mode) == 0o600


def test_delete_profile_removes_file(config, tmp_path):
    saveWireGuard(tmp_path)

    deleteProfile()

    assert profileFile() is None

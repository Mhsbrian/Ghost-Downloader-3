"""Stands in for the sing-box helper: a SOCKS5 server on the port and password the config names.

It connects straight to the target, and appends every target to the file given as FAKE_SING_BOX_LOG,
so a test can tell that a connection went through it. While a file named like that log plus ".offline"
exists, its resolver stays silent, the way a VPN server that cannot be reached would.
"""
import asyncio
import json
import os
import socket
import struct
import sys


async def serve(reader: asyncio.StreamReader, writer: asyncio.StreamWriter, user: dict) -> None:
    try:
        _, count = await reader.readexactly(2)
        if 2 not in await reader.readexactly(count):
            writer.write(b"\x05\xff")
            return
        writer.write(b"\x05\x02")
        _, size = await reader.readexactly(2)
        username = await reader.readexactly(size)
        password = await reader.readexactly((await reader.readexactly(1))[0])
        if (username.decode(), password.decode()) != (user["username"], user["password"]):
            writer.write(b"\x01\x01")
            return
        writer.write(b"\x01\x00")
        _, command, _, kind = await reader.readexactly(4)
        if command == 3:
            await reader.readexactly(6)
            transport, _ = await asyncio.get_running_loop().create_datagram_endpoint(
                Resolver, local_addr=("127.0.0.1", 0))
            writer.write(b"\x05\x00\x00\x01" + bytes(4) + struct.pack(">H", transport.get_extra_info("sockname")[1]))
            await reader.read()
            transport.close()
            return
        if kind == 1:
            host = socket.inet_ntoa(await reader.readexactly(4))
        else:
            host = (await reader.readexactly((await reader.readexactly(1))[0])).decode()
        port = struct.unpack(">H", await reader.readexactly(2))[0]
        with open(os.environ["FAKE_SING_BOX_LOG"], "a") as log:
            log.write(f"{host}:{port}\n")
        targetReader, targetWriter = await asyncio.open_connection(host, port)
        writer.write(b"\x05\x00\x00\x01" + bytes(6))

        async def pump(source: asyncio.StreamReader, sink: asyncio.StreamWriter) -> None:
            while data := await source.read(65536):
                sink.write(data)
                await sink.drain()
            sink.close()

        await asyncio.gather(pump(reader, targetWriter), pump(targetReader, writer))
    except (asyncio.IncompleteReadError, OSError):
        pass
    finally:
        writer.close()


class Resolver(asyncio.DatagramProtocol):
    """Answers every datagram, as the resolver inside a VPN that is up would."""

    def connection_made(self, transport: asyncio.DatagramTransport) -> None:
        self.transport = transport

    def datagram_received(self, data: bytes, addr: tuple) -> None:
        if not os.path.exists(os.environ["FAKE_SING_BOX_LOG"] + ".offline"):
            self.transport.sendto(data, addr)


async def run() -> None:
    inbound = json.loads(sys.stdin.read())["inbounds"][0]
    with open(os.environ["FAKE_SING_BOX_LOG"], "a") as log:
        log.write(f"pid:{os.getpid()}\n")
    server = await asyncio.start_server(lambda r, w: serve(r, w, inbound["users"][0]),
                                        inbound["listen"], inbound["listen_port"])
    await server.serve_forever()


if sys.argv[1] == "version":
    print("sing-box version 0.0.0")
else:
    asyncio.run(run())

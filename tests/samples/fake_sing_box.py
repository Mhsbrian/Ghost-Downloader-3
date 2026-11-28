"""Stands in for the sing-box helper: a SOCKS5 server on the port and password the config names.

It connects straight to the target, and appends every target to the file given as FAKE_SING_BOX_LOG,
so a test can tell that a connection went through it.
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
        _, _, _, kind = await reader.readexactly(4)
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

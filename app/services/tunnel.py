from __future__ import annotations

import asyncio
import json
import socket
from dataclasses import dataclass
from enum import StrEnum
from secrets import token_hex
from threading import Event
from typing import TYPE_CHECKING

from loguru import logger

from app.config.cfg import cfg
from app.models.task import TaskError, toTaskError
from app.signal import BoundSignal, Signal
from app.tunnel import buildConfig, loadProfile

if TYPE_CHECKING:
    from app.models.pack import BinaryRuntime
    from app.services.coroutine_runner import CoroutineRunner
    from app.services.runtime_status import RuntimeStatus

OPEN_TIMEOUT = 15.0
CLOSE_TIMEOUT = 5.0


class TunnelStatus(StrEnum):
    OFF = "off"
    STARTING = "starting"
    RUNNING = "running"
    FAILED = "failed"


@dataclass(frozen=True)
class TunnelState:
    status: TunnelStatus = TunnelStatus.OFF
    error: TaskError | None = None


def probeFreePort() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


async def isListening(port: int) -> bool:
    try:
        _, writer = await asyncio.open_connection("127.0.0.1", port)
    except OSError:
        return False
    writer.close()
    return True


class Tunnel:
    stateChanged = Signal(object)

    def __init__(self, coroutineRunner: CoroutineRunner, runtime: BinaryRuntime,
                 runtimeStatusChanged: BoundSignal) -> None:
        self._coroutineRunner = coroutineRunner
        self._runtime = runtime
        self._runtimeStatusChanged = runtimeStatusChanged
        self._state = TunnelState()
        self._helperPath = ""
        self._process: asyncio.subprocess.Process | None = None
        self._supervising: asyncio.Task | None = None
        self._lock: asyncio.Lock | None = None

    @property
    def state(self) -> TunnelState:
        return self._state

    def start(self) -> None:
        cfg.isTunnelEnabled.valueChanged.connect(self.refresh)
        self._runtimeStatusChanged.connect(self._onRuntimeStatusChanged)
        self.refresh()

    def stop(self) -> None:
        cfg.isTunnelEnabled.valueChanged.disconnect(self.refresh)
        self._runtimeStatusChanged.disconnect(self._onRuntimeStatusChanged)
        # The app is quitting: wait here, or the loop stops first and the helper outlives the app
        hasClosed = Event()

        async def close() -> None:
            try:
                await self._run()
            finally:
                hasClosed.set()

        self._coroutineRunner.submit(close())
        hasClosed.wait()

    def refresh(self, *_) -> None:
        if not cfg.isTunnelEnabled.value:
            self._helperPath = ""
            self._coroutineRunner.submit(self._run(), done=self._setState)
            return
        self._helperPath = self._runtime.path()
        try:
            if not self._helperPath:
                raise TaskError("{name} 未安装，请在设置中安装", name=self._runtime.name)
            profile = loadProfile()
            if profile is None:
                raise TaskError("未导入 VPN 配置文件")
        except Exception as e:
            failed = TunnelState(TunnelStatus.FAILED, toTaskError(e))
            self._coroutineRunner.submit(self._run(closed=failed), done=self._setState)
            return
        # A fresh port and password on every start: a helper left over from a crashed run cannot be mistaken
        # for this one, and no other local program can use the user's VPN
        port, password = probeFreePort(), token_hex(16)
        cfg.set(cfg.tunnelPassword, password)
        cfg.set(cfg.tunnelPort, port)
        self._setState(TunnelState(TunnelStatus.STARTING))
        config = json.dumps(buildConfig(profile, port, password))
        self._coroutineRunner.submit(self._run(config, self._helperPath, port), done=self._setState)

    def _onRuntimeStatusChanged(self, status: RuntimeStatus) -> None:
        if status.runtimeId != self._runtime.runtimeId or status.isBusy or status.isInstalling:
            return
        if cfg.isTunnelEnabled.value and status.path != self._helperPath:
            self.refresh()

    def _setState(self, state: TunnelState) -> None:
        if state == self._state:
            return
        self._state = state
        self.stateChanged.emit(state)

    async def _run(self, config: str = "", helperPath: str = "", port: int = 0,
                   closed: TunnelState = TunnelState()) -> TunnelState:
        if self._lock is None:
            self._lock = asyncio.Lock()
        async with self._lock:
            await self._close()
            if not config:
                return closed
            return await self._open(config, helperPath, port)

    async def _open(self, config: str, helperPath: str, port: int) -> TunnelState:
        name = self._runtime.name
        try:
            process = await asyncio.create_subprocess_exec(
                helperPath, "run", "-c", "stdin", "--disable-color",
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.PIPE,
            )
        except OSError as e:
            logger.error("Tunnel cannot start {}: {}", helperPath, e)
            return TunnelState(TunnelStatus.FAILED, TaskError("无法启动 {name}：{detail}", name=name, detail=str(e)))
        # The config holds the private key, so it goes over stdin and never touches the disk
        process.stdin.write(config.encode())
        process.stdin.close()
        self._process = process
        self._supervising = supervising = asyncio.create_task(self._supervise(process))
        try:
            async with asyncio.timeout(OPEN_TIMEOUT):
                while not await isListening(port):
                    if supervising.done():
                        self._process = None
                        return supervising.result()
                    await asyncio.sleep(0.05)
        except TimeoutError:
            await self._close()
            return TunnelState(TunnelStatus.FAILED, TaskError("{name} 启动超时，详情见日志", name=name))
        supervising.add_done_callback(lambda _: self._onExited(process, supervising))
        return TunnelState(TunnelStatus.RUNNING)

    async def _supervise(self, process: asyncio.subprocess.Process) -> TunnelState:
        detail = ""
        async for line in process.stderr:
            detail = line.decode("utf-8", errors="replace").strip()
            logger.info("{}: {}", self._runtime.name, detail)
        code = await process.wait()
        return TunnelState(TunnelStatus.FAILED, TaskError("进程异常退出（{code}）：{detail}", code=code, detail=detail))

    def _onExited(self, process: asyncio.subprocess.Process, supervising: asyncio.Task) -> None:
        if self._process is not process:
            return
        self._process = None
        logger.error("{} exited while the Tunnel was running", self._runtime.name)
        self._coroutineRunner.post(self._setState, supervising.result())

    async def _close(self) -> None:
        process, self._process = self._process, None
        supervising, self._supervising = self._supervising, None
        if process is None:
            return
        if process.returncode is None:
            process.terminate()
            try:
                async with asyncio.timeout(CLOSE_TIMEOUT):
                    await process.wait()
            except TimeoutError:
                process.kill()
                await process.wait()
        if supervising is not None:
            await supervising

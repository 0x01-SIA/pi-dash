import asyncio
import threading
from pathlib import Path

import asyncssh
from PySide6.QtCore import QObject, Signal, Slot, Qt

from .config import vault

KNOWN = Path.home() / ".ssh/known_hosts"


class Worker(QObject):
    finished = Signal(object, object)

    def __init__(self):
        super().__init__()
        self.loop = asyncio.new_event_loop()
        self.finished.connect(self.dispatch, Qt.QueuedConnection)
        self.thread = threading.Thread(target=self.loop.run_forever, daemon=True)
        self.thread.start()

    @Slot(object, object)
    def dispatch(self, callback, result):
        if not self.loop.is_closed():
            callback(result)

    def submit(self, coro, callback):
        future = asyncio.run_coroutine_threadsafe(coro, self.loop)

        def done(f):
            if not f.cancelled():
                self.finished.emit(callback, f.exception() or f.result())

        future.add_done_callback(done)
        return future

    def close(self):
        if self.loop.is_closed():
            return

        async def shutdown():
            tasks = asyncio.all_tasks() - {asyncio.current_task()}
            for t in tasks:
                # A second cancellation can interrupt AsyncSSH's wait_closed().
                if not t.cancelling():
                    t.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            await self.loop.shutdown_asyncgens()
            await self.loop.shutdown_default_executor()

        asyncio.run_coroutine_threadsafe(shutdown(), self.loop).result()
        self.loop.call_soon_threadsafe(self.loop.stop)
        self.thread.join()
        self.loop.close()


class CredentialError(Exception):
    pass


class UnknownHost(Exception):
    def __init__(self, host, port, key):
        self.target = host if port == 22 else f"[{host}]:{port}"
        self.key = key
        super().__init__(
            "Unverified host. Use Edit → Test connection to verify " + self.target
        )

    def trust(self):
        KNOWN.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with KNOWN.open("ab") as f:
            f.write(b"\n" + self.target.encode() + b" " + self.key.export_public_key())


class Verifier(asyncssh.SSHClient):
    def validate_host_public_key(self, host, addr, port, key):
        if KNOWN.exists():
            matches = asyncssh.match_known_hosts(
                str(KNOWN), host, addr, None if port == 22 else port
            )
            if any(matches):
                return False
        raise UnknownHost(host, port, key)


async def connect(d, password=""):
    if d.credential and not password:
        try:
            password = await asyncio.to_thread(
                lambda: vault().get_password(*d.account())
            )
            if not password:
                raise ValueError("Password missing")
        except Exception as e:
            raise CredentialError("Credential store: " + str(e)) from e
    opts = dict(
        username=d.user,
        connect_timeout=7,
        known_hosts=str(KNOWN) if KNOWN.exists() else b"",
        client_factory=Verifier,
        errors="replace",
    )
    if password:
        opts.update(
            config=None,
            password=password,
            client_keys=None,
            agent_path=None,
            preferred_auth="password",
            kbdint_auth=False,
        )
    elif d.key:
        opts.update(client_keys=[d.key])
    return await asyncssh.connect(d.host, d.port, **opts)


async def run(d, command, password=""):
    conn = await connect(d, password)
    async with conn:
        result = await conn.run(command, timeout=18)
        if result.exit_status != 0:
            raise RuntimeError(result.stderr.strip() or "Remote command failed")
        return result.stdout


def error(e):
    if isinstance(e, asyncssh.HostKeyNotVerifiable):
        return "Host key changed or untrusted. Check known_hosts before reconnecting."
    if isinstance(e, TimeoutError):
        return "SSH operation timed out"
    return str(e) or type(e).__name__

import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import asyncssh

from pimanager import transport as ssh
from pimanager.config import Device, uid


class Server(asyncssh.SSHServer):
    def password_auth_supported(self):
        return True

    def validate_password(self, user, password):
        return password == "test"


def handle(p):
    p.stdout.write("ok")
    p.exit(0)


class Trust(unittest.IsolatedAsyncioTestCase):
    async def test_password_and_trust(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(ssh, "KNOWN", Path(tmp) / "known_hosts"),
        ):
            async with await asyncssh.listen(
                "127.0.0.1",
                0,
                server_factory=Server,
                server_host_keys=[asyncssh.generate_private_key("ssh-ed25519")],
                process_factory=handle,
            ) as listener:
                d = Device(uid(), "test", "127.0.0.1", "pi", listener.get_port())
                with self.assertRaises(ssh.UnknownHost) as cm:
                    await ssh.run(d, "true", "test")
                cm.exception.trust()
                self.assertEqual(await ssh.run(d, "true", "test"), "ok")
                with self.assertRaises(asyncssh.PermissionDenied):
                    await ssh.run(d, "true", "wrong")
                ssh.KNOWN.write_bytes(
                    f"[127.0.0.1]:{d.port} ".encode()
                    + asyncssh.generate_private_key("ssh-ed25519").export_public_key()
                )
                with self.assertRaises(asyncssh.HostKeyNotVerifiable):
                    await ssh.run(d, "true", "test")

    async def test_worker_closes_active_connection(self):
        host = asyncssh.generate_private_key("ssh-ed25519")
        started = asyncio.Event()
        disconnected = asyncio.Event()

        class TrackingServer(Server):
            def connection_lost(self, exc):
                disconnected.set()

        async def hold(process):
            started.set()
            await process.wait_closed()

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(ssh, "KNOWN", Path(tmp) / "known_hosts"),
        ):
            async with await asyncssh.listen(
                "127.0.0.1",
                0,
                server_factory=TrackingServer,
                server_host_keys=[host],
                process_factory=hold,
            ) as listener:
                d = Device(uid(), "test", "127.0.0.1", "pi", listener.get_port())
                ssh.KNOWN.write_bytes(
                    f"[127.0.0.1]:{d.port} ".encode() + host.export_public_key()
                )
                worker = ssh.Worker()
                try:
                    task = worker.submit(ssh.run(d, "hold", "test"), self.fail)
                    await asyncio.wait_for(started.wait(), 5)
                    task.cancel()
                finally:
                    await asyncio.to_thread(worker.close)
                await asyncio.wait_for(disconnected.wait(), 5)
                self.assertTrue(task.cancelled())
                self.assertFalse(worker.thread.is_alive())
                self.assertTrue(worker.loop.is_closed())
                self.assertFalse(asyncio.all_tasks(worker.loop))

    async def test_private_key_terminal(self):
        client = asyncssh.generate_private_key("ssh-ed25519")
        host = asyncssh.generate_private_key("ssh-ed25519")

        class KeyServer(asyncssh.SSHServer):
            def public_key_auth_supported(self):
                return True

            def validate_public_key(self, user, key):
                return user == "pi" and key == client.convert_to_public()

        async def shell(process):
            line = await process.stdin.readline()
            process.stdout.write("received " + line.strip() + "\n")
            process.exit(0)

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(ssh, "KNOWN", Path(tmp) / "known_hosts"),
            patch.object(Path, "home", return_value=Path(tmp)),
        ):
            identity = Path(tmp) / "identity"
            identity.write_bytes(client.export_private_key())
            async with await asyncssh.listen(
                "127.0.0.1",
                0,
                server_factory=KeyServer,
                server_host_keys=[host],
                process_factory=shell,
            ) as listener:
                d = Device(
                    uid(),
                    "test",
                    "127.0.0.1",
                    "pi",
                    listener.get_port(),
                    key=str(identity),
                )
                ssh.KNOWN.write_bytes(
                    f"[127.0.0.1]:{d.port} ".encode() + host.export_public_key()
                )
                async with await ssh.connect(d) as conn:
                    process = await conn.create_process(
                        term_type="vt100", term_size=(80, 24)
                    )
                    process.stdin.write("hello\n")
                    result = await process.wait(timeout=3)
                    self.assertIn("received hello", result.stdout)

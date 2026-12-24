import json, tempfile, unittest, sys
from pathlib import Path
from unittest.mock import patch
from fixtures import FIRST, NEXT, UNITS, PROC
from pimanager import metrics as m, config as c, commands


class Metrics(unittest.TestCase):
    def test_sample(self):
        a = m.sample(FIRST)
        self.assertEqual(
            [
                a.values[k]
                for k in ("ram", "swap", "disk", "temperature", "frequency", "throttle")
            ],
            [75, 10, 33, 48.25, "1500 MHz", "Earlier this boot"],
        )
        self.assertEqual(a.links["eth0"][1], ["192.168.1.4/24"])
        self.assertEqual(a.links["wlan0"][-1], "-52 dBm")
        self.assertNotIn("cpu", a.values)
        b = m.sample(NEXT, a)
        self.assertEqual(
            [b.values[k] for k in ("cpu", "download", "upload")], [25, 1000, 200]
        )
        self.assertNotIn("cpu", m.sample(FIRST, b).values)
        self.assertNotIn("download", m.sample(NEXT.replace("6000", "0"), a).values)

    def test_services(self):
        rows, base = m.services(UNITS, {})
        self.assertEqual(rows[0][3:6], (23, None, 32))
        self.assertEqual(rows[1][3:6], (None, None, None))
        later = UNITS.replace("100.00", "105.00").replace("1000000000", "6000000000")
        self.assertEqual(m.services(later, base)[0][0][4], 25)
        self.assertIsNone(m.services(later.replace("abc", "xyz"), base)[0][0][4])
        self.assertEqual(
            m.services(
                "a.service enabled -\n@units\na.service loaded active running A", {}
            )[0][0][2],
            "enabled",
        )

    def test_processes(self):
        rows, base = m.processes(PROC.format(total=1000, ticks=100, start=50), {})
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0][3])
        for ticks, start, expected in [(600, 50, 25), (600, 51, None), (50, 50, None)]:
            row = m.processes(PROC.format(total=3000, ticks=ticks, start=start), base)[
                0
            ][0]
            self.assertEqual(
                row,
                (
                    42,
                    "pi",
                    "test ) task",
                    expected,
                    1.024,
                    25,
                    "/bin/test --arg two  spaces",
                ),
            )

    def test_commands(self):
        for key in commands.SETTINGS:
            with self.assertRaises(ValueError):
                commands.setting(key, "bad;id")
        with self.assertRaises(ValueError):
            commands.service("start", "a;id.service")
        self.assertIn(
            "getty@tty1.service", commands.service("restart", "getty@tty1.service")
        )


class Migration(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.legacy = Path(tmp.name) / "old.json"
        self.path = Path(tmp.name) / "new.json"
        self.profile = dict(
            id=c.uid(),
            host="pi.local",
            name="Lab",
            user="pi",
            key="",
            port=22,
            interval=5,
            credential=c.uid(),
        )

    def test_import_once(self):
        data = json.dumps(
            [
                self.profile,
                dict(
                    self.profile,
                    id=c.uid(),
                    host="::1",
                    credential=None,
                    key="/tmp/known_hosts",
                ),
            ]
        )
        self.legacy.write_text(data)
        with patch.object(sys, "platform", "darwin"):
            a, b = c.load(self.path, self.legacy)
            self.assertEqual(
                a.account(),
                ("lv.0x01.pimanager.ssh", f"pi@pi.local:22/{a.id}/{a.credential}"),
            )
        self.assertEqual(b.key, "")
        self.assertEqual(self.legacy.read_text(), data)
        self.legacy.write_text("[]")
        self.assertEqual(c.load(self.path, self.legacy), [a, b])

    def test_reject_duplicates(self):
        self.legacy.write_text(json.dumps([self.profile] * 2))
        with self.assertRaises(ValueError):
            c.load(self.path, self.legacy)
        self.assertFalse(self.path.exists())

    @patch("pimanager.config.vault")
    def test_password_rotation(self, vault):
        d = c.Device(**self.profile)
        devices, _ = c.save([d], d, "my-secret", path=self.path)
        self.assertNotIn("my-secret", self.path.read_text())
        self.assertNotEqual(devices[0].credential, d.credential)
        vault().delete_password.assert_called_once_with(*d.account())
        with patch("pimanager.config.write", side_effect=OSError):
            with self.assertRaises(OSError):
                c.save(devices, devices[0], "new", path=self.path)
        self.assertEqual(c.load(self.path, None), devices)


class RemoteReadings(unittest.TestCase):
    def test_group_counters(self):
        def batch(seconds, usec):
            return f"""@uptime
{seconds} 1
@cores
4
@services
Id=test.service
MainPID=1
ActiveState=active
ControlGroup=/system.slice/test.service
CPUUsageNSec=[not set]
MemoryCurrent=18446744073709551615
@cgroups
/system.slice/test.service {usec} 25000000"""

        rows, base = m.services(batch(10, 1000000), {})
        self.assertEqual(rows[0][4:6], (None, 25))
        rows, base = m.services(batch(15, 6000000), base)
        self.assertEqual(rows[0][4:6], (25, 25))
        self.assertEqual(m.services(batch(20, 6000000), base)[0][0][4], 0)

    @unittest.skipIf(sys.platform == "win32", "Requires POSIX sh")
    def test_linux_setting_sources(self):
        import subprocess

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "timezone").write_text("Europe/Riga\n")
            (root / "default").mkdir()
            (root / "default/locale").write_text('LANG="lv_LV.UTF-8"\n')
            script = commands.SYSTEM.replace("/etc/", tmp + "/")

            def run(stubs):
                return subprocess.check_output(
                    ["sh", "-c", stubs + "\n" + script], text=True
                ).splitlines()

            fallback = "timedatectl() { return 1; }; localectl() { return 1; }"
            self.assertEqual(run(fallback), ["Europe/Riga", '"lv_LV.UTF-8"'])
            self.assertEqual(
                run(
                    'timedatectl() { echo UTC; }; localectl() { echo "System Locale: LANG=en_US.UTF-8"; }'
                ),
                ["UTC", "en_US.UTF-8"],
            )
            (root / "timezone").unlink()
            self.assertEqual(run(fallback), ["", '"lv_LV.UTF-8"'])


class Accounting(unittest.TestCase):
    def test_estimate_and_precedence(self):
        raw = UNITS + "\n@rss\n1000 worker.service\n2000 worker.service\n"
        self.assertEqual(m.services(raw, {})[0][0][5], 32)
        raw = raw.replace("MemoryCurrent=32000000", "ControlGroup=/worker.service")
        estimate = m.services(raw, {})[0][0][5]
        self.assertIsInstance(estimate, m.EstimatedMB)
        self.assertEqual(estimate, 3.072)
        raw += "@cgroups\n/worker.service - 0"
        self.assertEqual(m.services(raw, {})[0][0][5], 0)

    def test_kernel_flag(self):
        raw = PROC.format(total=100, ticks=1, start=50)
        kernel = set()
        m.processes(raw.replace("5 6 7", "5 2097152 7"), {}, kernel)
        self.assertEqual(kernel, {42})

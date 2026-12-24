import os, unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QIcon
from PySide6.QtTest import QTest
from pimanager.dashboard import Window
from pimanager.widgets import Editor, Terminal
from pimanager import commands, config
from fixtures import FIRST, PROC, UNITS


async def fake(d, command):
    return {
        commands.SAMPLE: FIRST,
        commands.PROCESSES: PROC.format(total=100, ticks=1, start=50),
        commands.SERVICES: UNITS,
    }.get(
        command,
        "pi\nEurope/Riga\nen_US.UTF-8\n@Timezone\nEurope/Riga\nUTC\n@Locale\nen_US.UTF-8",
    )


class Dashboard(unittest.TestCase):
    @patch("pimanager.transport.run", fake)
    def test_tabs(self):
        app = QApplication.instance() or QApplication([])
        d = config.Device(config.uid(), "Test", "localhost", "pi")
        w = Window([d], QIcon())
        self.addCleanup(w.shutdown)
        self.addCleanup(w.close)
        w.show()
        for i in range(5):
            w.tabs.setCurrentIndex(i)
            for _ in range(30):
                QTest.qWait(15)
                if not w.busy and w.history[d]:
                    break
            self.assertEqual(w.status[d], "Connected")
            if i == 1:
                self.assertEqual(w.settings["Timezone"].text(), "Europe/Riga")
                self.assertEqual(w.choices["Timezone"].count(), 2)
                self.assertEqual(w.choices["Locale"].count(), 1)
            if i == 4:
                page = w.records[i]
                with patch.object(w, "inspect") as inspect:
                    page.table.cellDoubleClicked.emit(0, 0)
                    self.assertIn("--arg two  spaces", inspect.call_args.args[1])
                page.kernel_pids = {42}
                page.hide_kernel.setChecked(True)
                self.assertEqual(page.table.rowCount(), 0)
                page.hide_kernel.setChecked(False)
            if i >= 3:
                self.assertTrue(w.records[i].table.rowCount())
        editor = Editor(w, d)
        editor.auth.setCurrentIndex(1)
        self.assertFalse(editor.password.isHidden())
        with patch("pimanager.transport.connect", side_effect=OSError("offline")):
            term = Terminal(w, d)
            term.render("hello")
            self.assertIn("hello", term.toPlainText())
            term.close()
        app.processEvents()

    @patch("pimanager.transport.run", fake)
    def test_shutdown_stops_pending_refreshes(self):
        app = QApplication.instance() or QApplication([])
        d = config.Device(config.uid(), "Test", "localhost", "pi", interval=1)
        w = Window([d], QIcon())
        self.addCleanup(w.shutdown)
        self.addCleanup(w.close)
        for _ in range(100):
            QTest.qWait(10)
            if w.history[d]:
                break
        self.assertTrue(w.history[d])
        timer = w.poll_timers[d]
        self.assertTrue(timer.isActive())
        w.timer.start()
        w.close()
        w.shutdown()
        self.assertFalse(timer.isActive())
        self.assertFalse(w.timer.isActive())
        self.assertFalse(w.tasks)
        self.assertTrue(w.worker.loop.is_closed())
        with patch.object(w, "poll") as poll:
            QTest.qWait(1200)
            poll.assert_not_called()

    def test_repeated_samples_and_layout(self):
        import time
        from fixtures import NEXT
        from pimanager import theme
        from PySide6.QtCore import Qt

        app = QApplication.instance() or QApplication([])
        theme.install(app)
        units = iter(
            [
                UNITS,
                UNITS.replace("100.00", "105.00").replace("1000000000", "6000000000"),
            ]
        )
        samples = iter([FIRST, NEXT])

        async def batch(d, cmd):
            if cmd == commands.SAMPLE:
                return next(samples, NEXT)
            if cmd == commands.SERVICES:
                return next(units)
            return 'pi\nEurope/Riga\n"lv_LV.UTF-8"\n'

        def wait(predicate):
            for _ in range(180):
                app.processEvents()
                if predicate():
                    return
                time.sleep(0.01)
            self.fail("UI did not update")

        with patch("pimanager.transport.run", batch):
            d = config.Device(config.uid(), "pi", "pi", "pi", interval=1)
            w = Window([d], QIcon())
            self.addCleanup(w.shutdown)
            self.addCleanup(w.close)
            w.resize(850, 610)
            w.show()
            wait(lambda: len(w.history[d]) == 1)
            wait(lambda: len(w.history[d]) == 2)
            self.assertEqual(w.charts[0].caption.text(), "25.0%")
            self.assertEqual(w.list.item(0).text(), "pi")
            for chart in w.charts[:3]:
                self.assertEqual(chart.plot.viewRange()[1], [0, 100])
            self.assertEqual(w.charts[3].plot.viewRange()[1][0], 0)
            for i in [3, 1, 3]:
                w.tabs.setCurrentIndex(i)
                wait(lambda: not w.busy)
                if i == 1:
                    self.assertEqual(w.settings["Locale"].text(), "lv_LV.UTF-8")
            table = w.records[3].table
            self.assertEqual(table.item(1, 4).text(), "25.00")
            self.assertTrue(table.item(1, 4).textAlignment() & Qt.AlignRight)
            rows = [
                ("unit-" + str(i) + "x" * 150, "running", "enabled", i, 0.0, 0.0)
                for i in range(100)
            ]
            for dark in (True, False):
                app.setStyleSheet(theme.stylesheet(dark))
                table.fill(rows)
                app.processEvents()
                self.assertEqual(table.horizontalScrollBar().maximum(), 0)
                table.verticalScrollBar().setValue(120)
                table.fill(rows)
                self.assertEqual(table.verticalScrollBar().value(), 120)
                self.assertIn("x" * 150, table.item(0, 0).toolTip())

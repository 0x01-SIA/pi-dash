import asyncio
import datetime
import time

import asyncssh
import pyqtgraph as pg
from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from . import commands as cmd
from . import config, metrics
from . import transport as ssh
from .theme import BLUE, fixed
from .widgets import Editor, Properties, Table, Terminal, button, confirm, label

TABS = ["Overview", "System", "Network", "Services", "Processes"]


def reading(v, unit="%"):
    if v is None:
        return "N/A"
    if unit == "B/s":
        scale, suffix = (
            (1e6, "MB/s") if v >= 1e6 else (1000, "KB/s") if v >= 1000 else (1, "B/s")
        )
        return f"{v / scale:.1f} {suffix}"
    return f"{v:.1f}{unit}"


class Chart(QWidget):
    def __init__(self, key, title, unit="%"):
        super().__init__()
        self.key, self.title, self.unit = key, title, unit
        layout = QVBoxLayout(self)
        self.setObjectName("card")
        self.setAttribute(Qt.WA_StyledBackground)
        layout.setContentsMargins(12, 10, 12, 6)
        layout.setSpacing(5)
        row = QHBoxLayout()
        row.addWidget(label(title, "metric"), 1)
        self.caption = fixed(label())
        if key == "download":
            self.caption.setTextFormat(Qt.RichText)
        self.caption.setWordWrap(False)
        row.addWidget(self.caption)
        layout.addLayout(row)
        self.plot = pg.PlotWidget(background=None)
        self.plot.setMenuEnabled(False)
        self.plot.hideButtons()
        self.plot.setMouseEnabled(x=False, y=False)
        self.plot.setMinimumSize(120, 90)
        self.plot.setBackground(None)
        self.plot.setObjectName("chart")
        self.plot.showGrid(y=True, alpha=0.07)
        for side in ("left", "bottom"):
            axis = self.plot.getAxis(side)
            axis.setStyle(tickLength=0, tickTextOffset=5)
            font = self.font()
            font.setPixelSize(11)
            axis.setTickFont(font)
        if key == "download":
            self.plot.getAxis("left").tickStrings = lambda values, scale, spacing: [
                reading(x, "B/s").replace(".0 ", " ") for x in values
            ]
        else:
            self.plot.setYRange(0, 100, padding=0)
        self.series = {key: self.plot.plot(pen=pg.mkPen(BLUE, width=3), antialias=True)}
        if key == "download":
            self.series["upload"] = self.plot.plot(
                pen=pg.mkPen("#299E92", width=3), antialias=True
            )
        layout.addWidget(self.plot)

    def draw(self, hist, seconds):
        end = hist[-1].when if hist else time.time()
        self.plot.setXRange(end - seconds, end, padding=0)
        # Three inset labels fit even the narrowest overview plot.
        fmt = "%H:%M:%S" if seconds == 60 else "%H:%M"
        ticks = [end - seconds * f for f in (0.85, 0.50, 0.15)]
        self.plot.getAxis("bottom").setTicks(
            [[(t, time.strftime(fmt, time.localtime(t))) for t in ticks]]
        )
        self.plot.setBackground(self.plot.palette().base().color())
        for side in ("left", "bottom"):
            axis = self.plot.getAxis(side)
            axis.setTextPen(self.caption.palette().text().color())
            axis.setPen(pg.mkPen("#8794A355"))
        if self.key == "download":
            peak = max(
                (sample.values.get(k, 0) for sample in hist for k in self.series),
                default=0,
            )
            self.plot.setYRange(0, max(1, peak * 1.12), padding=0)
        elif self.key == "temperature":
            peak = max(
                (sample.values.get("temperature", 0) for sample in hist), default=0
            )
            self.plot.setYRange(0, max(100, 10 * (int(peak // 10) + 1)), padding=0)
        text = ""
        for key, line in self.series.items():
            val = hist[-1].values.get(key) if hist else None
            prefix = ""
            if key in ("download", "upload"):
                direction = "RX" if key == "download" else "TX"
                prefix = f'<b style="color:{line.opts["pen"].color().name()}">{direction}</b> '
            text += (
                ("&nbsp;&nbsp;" if key == "upload" else "")
                + prefix
                + (
                    "…"
                    if val is None
                    and len(hist) == 1
                    and key in ("cpu", "download", "upload")
                    else reading(val, self.unit)
                )
            )
            line.setData(
                symbol="o" if len(hist) <= 2 and val is not None else None,
                symbolSize=4,
                symbolBrush=line.opts["pen"].color(),
                symbolPen=None,
                x=[s.when for s in hist],
                y=[s.values.get(key, float("nan")) for s in hist],
                connect="finite",
            )
        self.caption.setText(text)


def page_layout(widget):
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(0, 16, 0, 0)
    layout.setSpacing(12)
    return layout


class Records(QWidget):
    def __init__(self, window, services):
        super().__init__()
        self.rows = []
        self.pending = set()
        self.services = services
        box = page_layout(self)
        controls = QHBoxLayout()
        box.addLayout(controls)
        self.search = QLineEdit()
        self.search.setPlaceholderText(
            "Search services" if services else "Search PID, user, name or command"
        )
        controls.addWidget(self.search)
        if services:
            self.filter = QComboBox()
            self.filter.addItems(["All", "Running", "Stopped", "Failed"])
            controls.addWidget(self.filter)
            self.filter.currentIndexChanged.connect(self.render)
            manage = button("Manage", lambda: None)
            menu = QMenu(manage)
            for action in ("status", "logs", *cmd.ACTIONS):
                menu.addAction(
                    "Recent logs" if action == "logs" else action.title(),
                    lambda checked=False, a=action: window.service(a),
                )
            manage.setMenu(menu)
            controls.addWidget(manage)
        else:
            self.kernel_pids = set()
            self.hide_kernel = QCheckBox("Hide kernel threads")
            self.hide_kernel.toggled.connect(self.render)
            controls.addWidget(self.hide_kernel)
        controls.addWidget(button("Refresh", window.refresh))
        self.search.textChanged.connect(self.render)
        self.problem = label()
        self.problem.hide()
        box.addWidget(self.problem)
        self.table = Table(
            ["Service", "Status", "Startup", "PID", "CPU %", "RAM MB"]
            if services
            else ["PID", "User", "Name", "CPU %", "RAM MB", "RAM %", "Command"],
            0 if services else 3,
        )
        if not services:

            def details(row, column):
                lines = [
                    f"{self.table.horizontalHeaderItem(i).text()}: {self.table.item(row, i).text()}"
                    for i in range(self.table.columnCount())
                ]
                window.inspect("Process details", "\n".join(lines))

            self.table.cellDoubleClicked.connect(details)
        box.addWidget(self.table)

    def render(self):
        query = self.search.text().casefold()
        state = (
            [None, "active", "inactive", "failed"][self.filter.currentIndex()]
            if self.services
            else None
        )
        self.table.fill(
            [
                r[:-1] if self.services else r
                for r in self.rows
                if (
                    self.services
                    or not self.hide_kernel.isChecked()
                    or r[0] not in self.kernel_pids
                )
                and (not state or r[-1] == state)
                and any(
                    query in str(r[i]).casefold()
                    for i in ((0, 1, 2) if self.services else (0, 1, 2, 6))
                )
            ],
            self.pending,
        )


class Window(QWidget):
    def __init__(self, devices, logo):
        super().__init__()
        self.worker = ssh.Worker()
        self.devices = devices
        self.history = {}
        self.status = {}
        self.tasks = {}
        self.poll_timers = {}
        self.baselines = {}
        self.generation = 0
        self.device = None
        self.resize(1020, 700)
        self.setMinimumSize(850, 610)
        self.setWindowTitle("Pi Manager")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        rail = QWidget()
        rail.setObjectName("sidebar")
        rail.setFixedWidth(174)
        sidebar = QVBoxLayout(rail)
        sidebar.setContentsMargins(10, 18, 10, 14)
        sidebar.setSpacing(16)
        layout.addWidget(rail)
        brand = QHBoxLayout()
        brand.setContentsMargins(6, 0, 0, 0)
        icon = label()
        icon.setPixmap(logo.pixmap(26, 26))
        brand.addWidget(icon)
        brand.addWidget(label("Pi Manager", "brand"), 1)
        sidebar.addLayout(brand)
        self.list = QListWidget()
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.ElideRight)
        sidebar.addWidget(self.list)
        sidebar.addWidget(button("+  Add device", lambda: Editor(self, None).exec()))
        self.body = QWidget()
        layout.addWidget(self.body, 1)
        main = QVBoxLayout(self.body)
        main.setContentsMargins(22, 16, 22, 18)
        main.setSpacing(12)
        row = QHBoxLayout()
        self.heading = label("Overview", "heading")
        row.addWidget(self.heading)
        self.message = label("", "status")
        row.addSpacing(8)
        row.addWidget(self.message, 1)
        row.addWidget(button("Terminal", lambda: Terminal(self, self.device)))
        device = button("Device", lambda: None)
        menu = QMenu(device)
        menu.addAction("Reconnect", lambda: self.start(self.device))
        menu.addAction("Edit…", lambda: Editor(self, self.device).exec())
        for title, act in [
            ("Reboot…", "reboot"),
            ("Shut down…", "poweroff"),
            ("Remove…", "remove"),
        ]:
            menu.addAction(title, lambda checked=False, a=act: self.power(a))
        device.setMenu(menu)
        row.addWidget(device)
        main.addLayout(row)
        self.tabs = QTabWidget()
        main.addWidget(self.tabs)
        self.span = QComboBox()
        self.span.addItems(["1 min", "5 min", "15 min", "60 min"])
        self.span.setCurrentIndex(1)
        self.tabs.setCornerWidget(self.span)
        self.charts = []
        self.settings = {}
        self.choices = {}
        self.records = {}
        for i, name in enumerate(TABS):
            if i >= 3:
                page = Records(self, i == 3)
                self.records[i] = page
            else:
                page = QWidget()
                box = page_layout(page)
                if i == 0:
                    grid = QGridLayout()
                    grid.setSpacing(12)
                    grid.setColumnStretch(0, 1)
                    grid.setColumnStretch(1, 1)
                    for r in range(2):
                        grid.setRowStretch(r, 1)
                    box.addLayout(grid, 1)
                    for n, args in enumerate(
                        [
                            ("cpu", "CPU"),
                            ("ram", "RAM"),
                            ("temperature", "Temperature", " °C"),
                            ("download", "Network", "B/s"),
                        ]
                    ):
                        chart = Chart(*args)
                        self.charts.append(chart)
                        grid.addWidget(chart, n // 2, n % 2)
                    self.detail = Properties(
                        [
                            "CPU frequency",
                            "Throttling",
                            "Root disk",
                            "Swap",
                            "Load (1/5/15 min)",
                            "Uptime",
                        ],
                        2,
                    )
                    box.addSpacing(2)
                    box.addWidget(self.detail)
                elif i == 1:
                    self.system = Properties(
                        ["Model", "Architecture", "Operating system", "Kernel"]
                    )
                    box.addWidget(self.system)
                    box.addSpacing(12)
                    for key in cmd.SETTINGS:
                        line = QHBoxLayout()
                        title = label(key, "muted")
                        title.setFixedWidth(134)
                        line.setSpacing(12)
                        line.addWidget(title)
                        if key == "Hostname":
                            field = QLineEdit()
                            self.settings[key] = field
                        else:
                            field = QComboBox()
                            field.setEditable(True)
                            field.setInsertPolicy(QComboBox.NoInsert)
                            field.completer().setFilterMode(Qt.MatchContains)
                            field.completer().setCaseSensitivity(Qt.CaseInsensitive)
                            self.choices[key] = field
                            self.settings[key] = field.lineEdit()
                        line.addWidget(field)
                        line.addWidget(button("Apply…", lambda k=key: self.apply(k)))
                        box.addLayout(line)
                    box.addStretch()
                else:
                    chart = Chart("download", "Physical traffic", "B/s")
                    self.charts.append(chart)
                    chart.setFixedHeight(176)
                    box.addWidget(chart)
                    self.links = Table(
                        [
                            "Interface",
                            "Status",
                            "IP addresses",
                            "MAC address",
                            "Speed",
                            "Wi-Fi",
                        ]
                    )
                    box.addWidget(self.links, 1)
            self.tabs.addTab(page, name)
        self.timer = QTimer(self, singleShot=True, interval=5000)
        self.timer.timeout.connect(self.refresh)
        self.list.currentRowChanged.connect(self.select)
        self.tabs.currentChanged.connect(self.reset_page)
        self.span.currentIndexChanged.connect(self.draw)
        self.populate(None)
        for d in devices:
            self.start(d)

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() in (QEvent.PaletteChange, QEvent.StyleChange) and hasattr(
            self, "span"
        ):
            QTimer.singleShot(0, self.draw)

    def populate(self, chosen):
        self.list.blockSignals(True)
        self.list.clear()
        index = 0
        for i, d in enumerate(self.devices):
            item = QListWidgetItem(
                d.name
                if d.name.casefold() == d.host.casefold()
                else d.name + "\n" + d.host
            )
            item.setToolTip(d.endpoint)
            self.list.addItem(item)
            if d.id == chosen:
                index = i
        self.list.blockSignals(False)
        self.body.setEnabled(bool(self.devices))
        self.list.setCurrentRow(index)
        if not self.devices:
            self.select(-1)
        self.indicators()

    def indicators(self):
        for i, d in enumerate(self.devices):
            state = self.status.get(d, "Idle")
            pix = QPixmap(16, 16)
            pix.fill(Qt.transparent)
            p = QPainter(pix)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(self.palette().base().color())
            p.setBrush(
                QColor(
                    "#30A46C"
                    if state == "Connected"
                    else "#999999"
                    if state == "Idle"
                    else "#E89534"
                    if state == "Connecting…"
                    else "#E04444"
                )
            )
            p.drawEllipse(1, 1, 14, 14)
            self.list.item(i).setToolTip(state)
            p.end()
            self.list.item(i).setIcon(QIcon(pix))

    def select(self, index):
        self.device = self.devices[index] if index >= 0 else None
        self.heading.setToolTip(self.device.endpoint if self.device else "")
        self.reset_page()
        self.draw()

    def stop_polling(self, d):
        timer = self.poll_timers.pop(d)
        timer.stop()
        timer.deleteLater()
        self.tasks.pop(d).cancel()

    def shutdown(self):
        self.timer.stop()
        for d in list(self.tasks):
            self.stop_polling(d)
        self.worker.close()

    def start(self, d):
        if d in self.tasks:
            self.stop_polling(d)
        timer = QTimer(self, singleShot=True, interval=d.interval * 1000)
        timer.timeout.connect(lambda: self.poll(d))
        self.poll_timers[d] = timer
        self.status[d] = "Connecting…"
        self.history.setdefault(d, [])
        self.poll(d)
        self.indicators()
        if d == self.device:
            self.draw()

    def poll(self, d):
        def received(res):
            if self.tasks.get(d) is not future:
                return
            if isinstance(res, Exception):
                self.status[d] = ssh.error(res)
            else:
                self.status[d] = "Connected"
                self.history[d].append(res)
            self.history[d] = [
                x for x in self.history[d] if x.when >= time.time() - 3600
            ]
            self.indicators()
            if d == self.device:
                self.draw()
            if not isinstance(
                res,
                (
                    ssh.CredentialError,
                    ssh.UnknownHost,
                    asyncssh.PermissionDenied,
                    asyncssh.HostKeyNotVerifiable,
                ),
            ):
                self.poll_timers[d].start()

        future = self.worker.submit(
            self.fetch(d, self.history[d][-1] if self.history[d] else None), received
        )
        self.tasks[d] = future

    async def fetch(self, d, previous):
        return metrics.sample(await ssh.run(d, cmd.SAMPLE), previous)

    def draw(self):
        hist = self.history.get(self.device, [])
        last = hist[-1] if hist else None
        v = last.values if last else {}
        self.message.setText(
            self.status.get(self.device, "")
            + (
                "     Last sample "
                + time.strftime("%H:%M:%S", time.localtime(last.when))
                if last
                else ""
            )
        )
        sec = [60, 300, 900, 3600][self.span.currentIndex()]
        subset = [s for s in hist if s.when >= last.when - sec]
        for chart in self.charts:
            chart.draw(subset, sec)
        uptime = (
            str(datetime.timedelta(seconds=int(v["uptime"])))
            if v.get("uptime") is not None
            else "N/A"
        )
        self.detail.update_values(
            v.get("frequency"),
            v.get("throttle"),
            reading(v.get("disk")),
            reading(v.get("swap")),
            v.get("load"),
            uptime,
        )
        self.system.update_values(
            *(v.get(k) for k in ("model", "arch", "os", "kernel"))
        )
        host = self.settings["Hostname"]
        if not host.text() and not host.isModified() and v.get("host"):
            host.setText(v["host"])
        self.links.fill(
            [
                (k, state, ", ".join(ips), mac, speed, signal)
                for k, (state, ips, mac, speed, signal) in (
                    last.links if last else {}
                ).items()
            ]
        )

    def reset_page(self):
        self.timer.stop()
        self.generation += 1
        self.busy = False
        tab = self.tabs.currentIndex()
        self.heading.setText(
            TABS[tab] if self.device else "Add a device to start monitoring"
        )
        self.base = self.baselines.get((self.device, tab), {})
        for combo in self.choices.values():
            combo.clear()
        for w in self.settings.values():
            w.setText("")
            w.setPlaceholderText("Reading…" if self.device else "")
        for page in self.records.values():
            page.problem.hide()
            page.rows = []
            page.render()
        self.span.setVisible(self.tabs.currentIndex() in (0, 2))
        self.refresh()

    def refresh(self):
        tab = self.tabs.currentIndex()
        gen = self.generation
        if not self.device or self.busy or tab not in (1, 3, 4):
            return
        self.busy = True

        async def query(d, base):
            raw = await ssh.run(
                d,
                {
                    1: "uname -n\n" + cmd.SYSTEM + cmd.CHOICES,
                    3: cmd.SERVICES,
                    4: cmd.PROCESSES,
                }[tab],
            )
            if tab == 1:
                return [
                    line.strip().strip("\"'") for line in raw.splitlines()[:3]
                ], metrics.sections(raw)
            if tab == 3:
                return metrics.services(raw, base)
            kernel = set()
            return (*metrics.processes(raw, base, kernel), kernel)

        def done(res):
            if gen != self.generation:
                return
            self.busy = False
            if isinstance(res, Exception):
                self.message.setText(ssh.error(res))
                if tab == 1:
                    for field in self.settings.values():
                        field.setPlaceholderText("Unavailable")
                    self.alert(ssh.error(res))
                else:
                    self.records[tab].problem.show()
                    self.records[tab].problem.setText(ssh.error(res))
                return
            if tab == 1:
                res, choices = res
                for key, combo in self.choices.items():
                    edit = combo.lineEdit()
                    text, modified = edit.text(), edit.isModified()
                    combo.clear()
                    combo.addItems(choices.get(key, "").splitlines())
                    combo.setCurrentIndex(-1)
                    edit.setText(text)
                    edit.setModified(modified)
                for i, w in enumerate(self.settings.values()):
                    value = res[i].strip() if i < len(res) else ""
                    w.setPlaceholderText("Unavailable")
                    if not w.isModified() and value and value != "-":
                        w.setText(value)
            else:
                page = self.records[tab]
                page.problem.hide()
                page.rows, baseline = res[:2]
                if tab == 4:
                    page.kernel_pids = res[2]
                page.pending = {
                    key
                    for key, entry in baseline.items()
                    if entry[1] is not None
                    and entry[2] is not None
                    and (
                        key not in self.base
                        or self.base[key][0] != entry[0]
                        or self.base[key][1] is None
                    )
                }
                self.base = baseline
                self.baselines[self.device, tab] = self.base
                page.render()
                self.timer.start()

        self.worker.submit(query(self.device, self.base), done)

    def alert(self, text):
        box = QMessageBox(self)
        box.setTextFormat(Qt.PlainText)
        box.setText(text)
        box.exec()

    def inspect(self, title, text):
        dlg = QDialog(self)
        dlg.setWindowTitle(title)
        dlg.resize(780, 450)
        box = QVBoxLayout(dlg)
        area = QPlainTextEdit()
        area.setReadOnly(True)
        area.setPlainText(text)
        box.addWidget(area)
        dlg.exec()

    def execute(self, d, command, title, view=False):
        if not view and not confirm(self, f"{title} on {d.name} ({d.host})?"):
            return

        def done(result):
            if isinstance(result, Exception):
                self.alert(ssh.error(result))
            elif view:
                self.inspect(title, result)
            else:
                if self.device == d:
                    self.refresh()
                self.alert(title + " completed on " + d.name)

        self.worker.submit(ssh.run(d, command), done)

    def apply(self, key):
        value = self.settings[key].text().strip()
        try:
            command = cmd.setting(key, value)
        except ValueError as e:
            self.alert(str(e))
            return
        self.execute(self.device, command, "Set " + key.lower() + " to " + value)

    def service(self, action):
        table = self.records[3].table
        item = table.item(table.currentRow(), 0)
        if not item:
            self.alert("Select a service first.")
            return
        unit = item.text()
        try:
            command = cmd.service(action, unit)
        except ValueError as e:
            self.alert(str(e))
            return
        self.execute(
            self.device,
            command,
            action.title() + " " + unit,
            action in ("status", "logs"),
        )

    def power(self, action):
        d = self.device
        if action == "remove":
            if confirm(self, "Remove " + d.name + " and its stored password?"):
                self.persist(d, "", True, self)
        else:
            self.execute(
                d,
                "sudo -n systemctl " + action,
                "Shut down" if action == "poweroff" else "Reboot",
            )

    def persist(self, d, password, remove, dialog):
        dialog.setEnabled(False)

        def done(res):
            dialog.setEnabled(True)
            if isinstance(res, Exception):
                self.alert(ssh.error(res))
                return
            if dialog != self:
                dialog.accept()
            for old in self.devices:
                if old.id == d.id:
                    self.stop_polling(old)
                    self.status.pop(old, None)
                    self.history.pop(old, None)
                    for tab in (3, 4):
                        self.baselines.pop((old, tab), None)
            self.devices, warning = res
            self.populate(d.id)
            if not remove:
                self.start(self.device)
            if warning:
                self.alert(warning)

        self.worker.submit(
            asyncio.to_thread(config.save, self.devices, d, password, remove), done
        )

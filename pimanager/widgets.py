from dataclasses import replace
from html import escape
from pathlib import Path

import pyte
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFontDatabase, QKeySequence, QTextCursor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from . import config, theme, transport
from .metrics import EstimatedMB


def button(text, fn):
    b = QPushButton(text)
    if text in ("Save", "+  Add device"):
        b.setObjectName("primary")
    b.clicked.connect(lambda: fn())
    b.setAutoDefault(False)
    return b


def label(text="", role=""):

    w = QLabel(text)
    w.setObjectName(role)
    w.setTextFormat(Qt.PlainText)
    w.setTextInteractionFlags(Qt.TextSelectableByMouse)
    w.setWordWrap(True)
    return w


def confirm(parent, text):
    box = QMessageBox(
        QMessageBox.Question, "Pi Manager", "", QMessageBox.Yes | QMessageBox.No, parent
    )
    box.setTextFormat(Qt.PlainText)
    box.setText(text)
    box.setDefaultButton(QMessageBox.No)
    return box.exec() == QMessageBox.Yes


class Editor(QDialog):
    def __init__(self, parent, old):
        super().__init__(parent)
        self.old = old
        self.finished.connect(lambda: self.password.clear())
        self.setWindowTitle("Edit device" if old else "Add device")
        self.setMinimumWidth(440)
        form = QFormLayout(self)
        self.fields = {}
        for name, title in [
            ("name", "Display name"),
            ("host", "Hostname or IP"),
            ("user", "SSH username"),
        ]:
            w = QLineEdit(getattr(old, name, ""))
            form.addRow(title, w)
            self.fields[name] = w
        self.port = QSpinBox()
        self.port.setRange(1, 65535)
        self.port.setValue(getattr(old, "port", 22))
        form.addRow("Port", self.port)
        self.auth = QComboBox()
        self.auth.addItems(["SSH key / agent", "Password"])
        form.addRow("Authentication", self.auth)
        row = QHBoxLayout()
        self.key = QLineEdit(getattr(old, "key", ""))
        self.key.setClearButtonEnabled(True)
        self.key.setPlaceholderText("Default keys / agent")
        row.addWidget(self.key)
        row.addWidget(button("Choose…", self.choose))
        form.addRow("Identity", row)
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.Password)
        if old and old.credential:
            self.password.setPlaceholderText("Leave blank to keep saved password")
        form.addRow("SSH password", self.password)
        self.auth.currentIndexChanged.connect(
            lambda i: (
                form.setRowVisible(row, i == 0),
                form.setRowVisible(self.password, i == 1),
            )
        )
        self.auth.setCurrentIndex(int(bool(old and old.credential)))
        form.setRowVisible(self.password, bool(self.auth.currentIndex()))
        self.interval = QSpinBox()
        self.interval.setRange(1, 3600)
        self.interval.setSuffix(" s")
        self.interval.setValue(getattr(old, "interval", 5))
        form.addRow("Refresh every", self.interval)
        self.result = label()
        form.addRow(self.result)
        actions = QHBoxLayout()
        for title, fn in [
            ("Test connection", lambda: self.submit(True)),
            ("Cancel", self.reject),
            ("Save", lambda: self.submit(False)),
        ]:
            actions.addWidget(button(title, fn))
        form.addRow(actions)

    def choose(self):
        path = QFileDialog.getOpenFileName(
            self, "Private key", str(Path.home() / ".ssh")
        )[0]
        if path:
            self.key.setText(path)

    def submit(self, test):
        old = self.old
        use = self.auth.currentIndex()
        password = self.password.text() if use else ""
        try:
            d = config.Device(
                old.id if old else config.uid(),
                **{k: w.text().strip() for k, w in self.fields.items()},
                port=self.port.value(),
                interval=self.interval.value(),
                key="" if use else self.key.text().strip(),
            )
            if use and not password:
                if not old or not old.credential or old.endpoint != d.endpoint:
                    raise ValueError("Enter the SSH password for this account.")
                d = replace(d, credential=old.credential)
        except ValueError as e:
            self.result.setText(str(e))
            return
        if test:
            self.result.setText("Testing…")
            self.setEnabled(False)
            self.parent().worker.submit(
                transport.run(d, "uname -n", password), self.tested
            )
        else:
            self.parent().persist(d, password, False, self)

    def tested(self, res):
        self.setEnabled(True)
        if not self.isVisible():
            return
        if isinstance(res, transport.UnknownHost):
            if confirm(
                self,
                f"{res.target}\n{res.key.get_fingerprint()}\nVerify this fingerprint independently. Add to known_hosts?",
            ):
                try:
                    res.trust()
                except OSError as e:
                    self.result.setText(str(e))
                    return
                self.submit(True)
                return
        self.result.setText(
            transport.error(res)
            if isinstance(res, Exception)
            else "Connected to " + res.strip()
        )


class Properties(QWidget):
    """Fixed label columns and copyable values aligned across rows."""

    def __init__(self, titles, columns=1):
        super().__init__()
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)
        self.values = []
        for i, title in enumerate(titles):
            row, col = divmod(i, columns)
            key = label(title, "muted")
            key.setFixedWidth(134)
            value = theme.fixed(label("N/A"))
            grid.addWidget(key, row, 2 * col)
            grid.addWidget(value, row, 2 * col + 1)
            grid.setColumnStretch(2 * col + 1, 1)
            self.values.append(value)

    def update_values(self, *values):
        for widget, value in zip(self.values, values):
            widget.setText(str(value or "N/A"))


class Cell(QTableWidgetItem):
    def __lt__(self, other):
        a, b = self.data(Qt.UserRole), other.data(Qt.UserRole)
        return (isinstance(a, str), a) < (isinstance(b, str), b)


class Table(QTableWidget):
    def __init__(self, headers, sort=0):
        super().__init__(0, len(headers))
        self.setHorizontalHeaderLabels(headers)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setSelectionMode(QAbstractItemView.SingleSelection)
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.verticalHeader().hide()
        self.setShowGrid(False)
        self.setAlternatingRowColors(True)
        self.setSortingEnabled(True)
        self.sortItems(sort, Qt.DescendingOrder if sort else Qt.AscendingOrder)
        self.verticalHeader().setMinimumSectionSize(22)
        self.verticalHeader().setDefaultSectionSize(28)
        self.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self.setTextElideMode(Qt.ElideRight)
        header = self.horizontalHeader()
        header.setMinimumSectionSize(36)
        header.setSectionResizeMode(QHeaderView.Fixed)
        self.numeric = {
            i
            for i, h in enumerate(headers)
            if h in {"PID", "CPU %", "RAM MB", "RAM %", "Speed", "Wi-Fi"}
        }
        self.weights = {
            "Interface": [14, 11, 30, 22, 13, 10],
            "Service": [34, 15, 15, 10, 12, 14],
            "PID": [9, 12, 18, 11, 13, 11, 26],
        }[headers[0]]
        for j, h in enumerate(headers):
            self.horizontalHeaderItem(j).setTextAlignment(self.alignment(j))
        self.setWordWrap(False)

    def alignment(self, j):
        return Qt.AlignVCenter | (Qt.AlignRight if j in self.numeric else Qt.AlignLeft)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        width = self.viewport().width()
        sizes = [max(50, width * w // 100) for w in self.weights]
        sizes[self.weights.index(max(self.weights))] += max(0, width - sum(sizes))
        for j, size in enumerate(sizes):
            self.setColumnWidth(j, size)

    def fill(self, rows, pending=()):
        offset = self.verticalScrollBar().value()
        selected = self.item(self.currentRow(), 0)
        name = selected.text() if selected else None
        self.setSortingEnabled(False)
        self.clearContents()
        self.setCurrentCell(-1, -1)
        self.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, value in enumerate(row):
                text = (
                    f"{value:.2f}"
                    if isinstance(value, float)
                    else str(value)
                    if value not in (None, "", "-")
                    else "N/A"
                )
                if isinstance(value, EstimatedMB):
                    text = f"≈{text}"
                waiting = (
                    value is None
                    and row[0] in pending
                    and self.horizontalHeaderItem(j).text() == "CPU %"
                )
                cell = Cell("…" if waiting else text)
                cell.setTextAlignment(self.alignment(j))
                cell.setToolTip(
                    "Waiting for the next sample"
                    if waiting
                    else f"Estimated from summed process RSS: {value:.2f} MB"
                    if isinstance(value, EstimatedMB)
                    else "<qt>" + escape(text) + "</qt>"
                )
                cell.setData(
                    Qt.UserRole,
                    (-1 if value is None else value)
                    if isinstance(value, (int, float)) or value is None
                    else str(value).lower(),
                )
                self.setItem(i, j, cell)
            if self.item(i, 0).text() == name:
                self.selectRow(i)
        self.setSortingEnabled(True)
        self.verticalScrollBar().setValue(offset)


class Terminal(QPlainTextEdit):
    output = Signal(str)

    def __init__(self, parent, d):
        super().__init__(parent)
        self.setWindowFlag(Qt.Window)
        self.setWindowTitle(d.endpoint)
        self.setReadOnly(True)
        self.setTextInteractionFlags(
            Qt.TextSelectableByKeyboard | Qt.TextSelectableByMouse
        )
        self.setCursorWidth(2)
        self.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.setFont(QFontDatabase.systemFont(QFontDatabase.FixedFont))
        self.resize(900, 560)
        self.worker = parent.worker
        self.screen = pyte.Screen(100, 30)
        self.stream = pyte.Stream(self.screen)
        self.output.connect(self.render)
        self.process = None
        self.show()
        self.task = self.worker.submit(self.shell(d), self.ended)

    async def shell(self, d):
        async with await transport.connect(d) as conn:
            self.process = await conn.create_process(
                term_type="vt100", term_size=(self.screen.columns, self.screen.lines)
            )
            while chunk := await self.process.stdout.read(8192):
                self.output.emit(chunk)

    def ended(self, res):
        self.process = None
        self.appendPlainText(
            transport.error(res) if isinstance(res, Exception) else "Disconnected"
        )

    def render(self, data):
        self.stream.feed(data)
        self.setPlainText("\n".join(self.screen.display))
        c = self.textCursor()
        c.setPosition(
            self.document().findBlockByNumber(self.screen.cursor.y).position()
        )
        if self.screen.cursor.x:
            c.movePosition(
                QTextCursor.Right, QTextCursor.MoveAnchor, self.screen.cursor.x
            )
        self.setTextCursor(c)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        fm = self.fontMetrics()
        cols = max(10, (self.viewport().width() - 10) // fm.horizontalAdvance("M"))
        lines = max(3, (self.viewport().height() - 10) // fm.lineSpacing())
        self.screen.resize(lines, cols)
        if self.process:
            self.worker.loop.call_soon_threadsafe(
                self.process.change_terminal_size, cols, lines
            )

    def keyPressEvent(self, event):
        if event.matches(QKeySequence.Copy) and self.textCursor().hasSelection():
            self.copy()
            return
        keys = {
            Qt.Key_Up: "\x1b[A",
            Qt.Key_Down: "\x1b[B",
            Qt.Key_Right: "\x1b[C",
            Qt.Key_Left: "\x1b[D",
            Qt.Key_Backspace: "\x7f",
            Qt.Key_Delete: "\x1b[3~",
            Qt.Key_Home: "\x1b[H",
            Qt.Key_End: "\x1b[F",
        }
        text = (
            QApplication.clipboard().text()
            if event.matches(QKeySequence.Paste)
            else keys.get(event.key(), event.text())
        )
        if self.process and text:
            self.worker.loop.call_soon_threadsafe(self.process.stdin.write, text)

    def closeEvent(self, event):
        self.task.cancel()
        super().closeEvent(event)

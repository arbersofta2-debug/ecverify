"""ecverify Windows desktop. All comparisons stay on the local machine."""

import sys
from decimal import Decimal
from pathlib import Path

from engine import batch, compare, demo_dir, headers
from PySide6.QtCore import QAbstractTableModel, Qt, QThread
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QTableView,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
from report import save_report

from ecverify import __version__

style = """
QWidget {color:#19334a;font: 10pt 'Segoe UI';}
QWidget#window,QStackedWidget {background:#f3f6f9;}
QFrame#nav {background:#102e43;}
#nav QLabel {color:white;}
QLabel#brand {font-size:17pt;font-weight:700;}
QLabel#title {font-size:19pt;font-weight:650;}
QLabel#muted {color:#4c6375;}
QLabel#tag {font-weight:700;color:#00716e;}
QLabel#notice {background:#fff2d6;color:#794906;padding:8px;border-radius:5px;}
QPushButton,QComboBox,QLineEdit {
padding:7px 14px;border-radius:5px;border:1px solid #cbd7df;background:white;}
QPushButton {font-weight:600;}
QPushButton:hover {background:#e2f2f2;border-color:#107c78;}
QPushButton#accent {background:#007873;color:white;padding:10px 22px;border:none;}
QPushButton#accent:hover {background:#00605d;}
QPushButton:disabled,QPushButton#accent:disabled {background:#dce4ea;color:#627588;}
QFrame#drop {background:white;border:1px dashed #89a9b9;border-radius:10px;}
QFrame#drop[hover="true"] {background:#cef3ed;border:2px solid #007873;}
QLabel#zone {font-size:13pt;font-weight:650;}
QTableView {background:white;alternate-background-color:#f7fafc;selection-background-color:#d5eeef;
selection-color:#122f46;border:1px solid #dae3ea;border-radius:6px;}
QTableView QLineEdit {padding:1px;border:1px solid #00847c;}
QHeaderView::section {padding:7px 4px;background:#e3ebf1;border:0px;font-weight:600;}
QCheckBox {spacing:8px;}
QCheckBox::indicator {width:18px;height:18px;}
"""


def label(s, kind=""):
    w = QLabel(s)
    w.setTextFormat(Qt.PlainText)
    w.setObjectName(kind)
    return w


def button(s, func, accent=False):
    w = QPushButton(s)
    if accent:
        w.setObjectName("accent")
    w.clicked.connect(func)
    return w


def row(parent, *widgets):
    line = QHBoxLayout()
    line.setSpacing(10)
    for w in widgets:
        if w is None:
            line.addStretch()
        else:
            line.addWidget(w)
    parent.addLayout(line)
    return line


def setup_table(t):
    t.verticalHeader().hide()
    t.verticalHeader().setDefaultSectionSize(34)
    t.horizontalHeader().setMinimumSectionSize(65)
    t.setAlternatingRowColors(True)
    t.setShowGrid(False)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.ExtendedSelection)
    t.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)


def icon():
    pix = QPixmap(128, 128)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#102e43"))
    p.drawRoundedRect(0, 0, 128, 128, 23, 23)
    p.setPen(QPen(QColor("#48d4be"), 12))
    for y in [29, 98]:
        p.drawLine(26, y, 102, y)
    p.drawLine(64, 29, 64, 98)
    p.setPen(QPen(QColor("#ffffff"), 7))
    p.drawLine(77, 64, 89, 75)
    p.drawLine(89, 75, 114, 45)
    p.end()
    return QIcon(pix)


class Zone(QFrame):
    def __init__(self, side, owner):
        super().__init__()
        self.side = side
        self.owner = owner
        self.setObjectName("drop")
        self.setAcceptDrops(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 13, 18, 13)
        self.total = label("0 tables", "tag")
        row(
            layout,
            label(side + "    /    " + ("Baseline" if side == "A" else "Revision"), "zone"),
            None,
            self.total,
        )
        layout.addWidget(label("Drop RFEM tables or a folder here", "muted"))
        row(layout, button("Add files", self.choose), button("Add folder", self.folder), None)

    def choose(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Add revision " + self.side, "", "RFEM tables (*.tsv *.txt)"
        )
        if files:
            self.owner.load({self.side: list(map(Path, files))})

    def folder(self):
        name = QFileDialog.getExistingDirectory(self, "Select folder for " + self.side)
        if name:
            self.owner.load({self.side: [Path(name)]})

    def highlight(self, state):
        self.setProperty("hover", state)
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and all(u.isLocalFile() for u in e.mimeData().urls()):
            self.highlight(True)
            e.acceptProposedAction()

    def dragLeaveEvent(self, e):
        self.highlight(False)

    def dropEvent(self, e):
        self.highlight(False)
        urls = e.mimeData().urls()
        if urls and all(u.isLocalFile() for u in urls):
            e.setDropAction(Qt.CopyAction)
            e.accept()
            self.owner.load({self.side: [Path(u.toLocalFile()) for u in urls]})


class Loader(QThread):
    def __init__(self, groups, existing):
        super().__init__()
        self.groups = groups
        self.loaded = list(existing)
        self.error = ""

    def run(self):
        try:
            for side, paths in self.groups.items():
                self.loaded.extend(batch(paths, side, self.loaded))
        except Exception as exc:
            self.error = str(exc)


class Model(QAbstractTableModel):
    def __init__(self):
        super().__init__()
        self.rows = []

    def rowCount(self, parent=None):
        return len(self.rows)

    def columnCount(self, parent=None):
        return len(headers)

    def headerData(self, index, orientation, role):
        if role == Qt.DisplayRole and orientation == Qt.Horizontal:
            return headers[index]

    def data(self, index, role):
        if not index.isValid():
            return None
        r = self.rows[index.row()]
        col = index.column()
        if role == Qt.DisplayRole:
            return r.cells()[col]
        if role == Qt.ToolTipRole:
            return r.note
        if role == Qt.TextAlignmentRole and col == 10:
            return Qt.AlignCenter
        if role == Qt.TextAlignmentRole and 3 <= col < 10:
            return Qt.AlignRight | Qt.AlignVCenter
        if role == Qt.ForegroundRole and col in (0, 6, 9):
            return QColor({"Same": "#526575", "Changed": "#00706b"}.get(r.kind, "#a4410d"))


class Window(QWidget):
    def __init__(self):
        super().__init__()
        self.setObjectName("window")
        self.setStyleSheet(style)
        size = QApplication.primaryScreen().availableGeometry()
        self.resize(min(1150, size.width() - 24), min(790, size.height() - 52))
        self.setMinimumSize(870, 610)
        self.setWindowTitle("ecverify   •   RFEM revision comparison")
        self.setWindowIcon(icon())
        self.items = []
        self.results = []
        self.worker = None
        self.demo = False
        main = QVBoxLayout(self)
        main.setContentsMargins(0, 0, 0, 0)
        main.setSpacing(0)
        bar = QFrame()
        bar.setObjectName("nav")
        top = QHBoxLayout(bar)
        top.setContentsMargins(26, 11, 26, 11)
        logo = QLabel()
        logo.setPixmap(self.windowIcon().pixmap(34, 34))
        top.addWidget(logo)
        top.addWidget(label("ecverify", "brand"))
        top.addWidget(label("    /    RFEM 6     •     " + __version__))
        top.addStretch()
        top.addWidget(label("Offline    "))
        top.addWidget(button("Import guide", self.help))
        main.addWidget(bar)
        self.pages = QStackedWidget()
        main.addWidget(self.pages)
        layout = self.page()
        self.demoBtn = button("Try sample project", self.example)
        row(
            layout,
            label("Compare beam revisions", "title"),
            None,
            self.demoBtn,
            button("Reset", self.reset),
        )
        layout.addWidget(
            label(
                "Results by Member  /  Internal Forces     •     English TSV or TXT     •  "
                "   One member and one static case per table",
                "muted",
            )
        )
        self.zones = {side: Zone(side, self) for side in "AB"}
        row(layout, *self.zones.values())
        self.status = label(
            "Use names like B02_LC1.tsv for automatic pairing. Edit member and case below.", "tag"
        )
        self.remove = button("Remove selected", self.remove_selected)
        row(layout, self.status, None, self.remove)
        cols = [
            "Side",
            "Source table",
            "Member  ✎",
            "Case  ✎",
            "Section   ·   length   ·   nodes",
            "Stations",
        ]
        self.grid = QTableWidget(0, len(cols))
        setup_table(self.grid)
        self.grid.setHorizontalHeaderLabels(cols)
        for j, w in enumerate([70, 225, 130, 130, 255, 90]):
            self.grid.setColumnWidth(j, w)
        self.grid.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.grid.setEditTriggers(
            QAbstractItemView.DoubleClicked
            | QAbstractItemView.EditKeyPressed
            | QAbstractItemView.SelectedClicked
        )
        self.grid.itemChanged.connect(self.edited)
        layout.addWidget(self.grid, 1)
        self.verified = QCheckBox(
            "I verified the member and case labels, m / kN / kN·m units, local axes "
            "and signs in both revisions."
        )
        self.run = button("Compare revisions  →", self.start, True)
        self.verified.toggled.connect(self.ready)
        row(layout, self.verified, None, self.run)
        self.ready()
        layout = self.page()
        self.back = button("←  Edit inputs", self.inputs)
        self.pdf = button("Save full PDF", self.export, True)
        self.heading = label("Revision results", "title")
        row(layout, self.heading, None, self.back, self.pdf)
        self.summary = label("", "tag")
        layout.addWidget(self.summary)
        self.warn = label("", "notice")
        self.warn.setWordWrap(True)
        layout.addWidget(self.warn)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter member or case")
        self.search.setClearButtonEnabled(True)
        self.filter = QComboBox()
        self.filter.addItems(["Changes and flags", "All rows", "Flags only", "Changed forces"])
        self.count = label("", "muted")
        self.order = QComboBox()
        self.order.addItems(["Member order", "Largest |Δ My|", "Largest |Δ Vz|"])
        self.order.currentIndexChanged.connect(self.refresh)
        row(layout, self.search, self.filter, self.order, None, self.count)
        self.table = QTableView()
        self.model = Model()
        self.table.setModel(self.model)
        setup_table(self.table)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(10, QHeaderView.ResizeToContents)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        layout.addWidget(self.table, 1)
        self.note = label("", "muted")
        self.note.setWordWrap(True)
        self.note.setMaximumHeight(72)
        layout.addWidget(self.note)
        layout.addWidget(
            label(
                "My in kN·m    /    Vz in kN    /    Δ = B − A    /    Raw RFEM signs    / "
                "   Select a row for source details.",
                "muted",
            )
        )
        self.table.selectionModel().currentRowChanged.connect(self.detail)
        self.search.textChanged.connect(self.refresh)
        self.filter.currentIndexChanged.connect(self.refresh)
        self.redraw()

    def page(self):
        p = QWidget()
        layout = QVBoxLayout(p)
        layout.setContentsMargins(26, 16, 26, 18)
        layout.setSpacing(10)
        self.pages.addWidget(p)
        return layout

    def help(self):
        QMessageBox.information(
            self,
            "RFEM 6.14   /   Import guide",
            "1. In Results by Member → Internal Forces, select one beam and one static "
            "case. Copy the ten data columns without headings, including the "
            "description, both end nodes and all stations. Save as UTF-8 .txt or .tsv. "
            "Use decimal points and m, kN, kN·m.\n\n"
            "2. Put each revision in a separate folder. Use B02_LC1.tsv, A_B02_LC1.txt "
            "or B02_A_LC1.txt. Drop the folders onto A and B. Only top-level TXT and "
            "TSV files are read. For other names, fill in member and case. Labels are "
            "case-sensitive.\n\n"
            "3. Check every pairing against RFEM. Confirm matching local axes, units "
            "and conventions. Values retain their exported signs. Changes use exact "
            "common stations. Different lengths or end nodes block force comparison.\n\n"
            "This compares supplied My and Vz only. Other force components must be "
            "zero. No .rf6, Excel, envelopes, merged tables, design checks or "
            "independent coverage verification. Shared omissions cannot be detected.",
        )

    def alert(self, message):
        box = QMessageBox(self)
        box.setWindowTitle("Check the inputs")
        box.setTextFormat(Qt.PlainText)
        box.setText(str(message)[:700])
        box.exec()

    def example(self):
        if not self.items:
            self.load({s: [demo_dir / s] for s in "AB"}, True)

    def load(self, groups, demo=False):
        if self.worker:
            return
        if self.demo:
            self.alert("Reset the sample project before adding your files.")
            return
        self.verified.setChecked(False)
        self.status.setText("Reading and checking tables…")
        self.pages.setEnabled(False)
        self.worker = Loader(groups, self.items)
        self.worker.demo = demo
        self.worker.finished.connect(self.loaded)
        self.worker.start()

    def wait_for_load(self):
        if self.worker:
            self.worker.wait()
            QApplication.processEvents()

    def loaded(self):
        job = self.worker
        self.worker = None
        self.pages.setEnabled(True)
        if not job.error:
            self.items = job.loaded
            self.demo = job.demo
        self.redraw()
        if job.error:
            self.alert("Batch skipped. " + job.error)

    def closeEvent(self, e):
        if self.worker:
            self.worker.wait()
        e.accept()

    def edited(self, cell):
        i = self.items[cell.row()]
        if cell.column() == 2:
            i.member = cell.text().strip()
        elif cell.column() == 3:
            i.case = cell.text().strip()
        self.grid.blockSignals(True)
        cell.setBackground(QColor("#eaf7f4" if cell.text().strip() else "#ffe0b0"))
        self.grid.blockSignals(False)
        self.verified.setChecked(False)
        self.ready()

    def ready(self):
        valid = all(x.member and x.case for x in self.items)
        sides = {x.side for x in self.items}
        self.run.setEnabled(valid and len(sides) == 2 and self.verified.isChecked())
        self.remove.setEnabled(bool(self.items))
        self.demoBtn.setEnabled(not self.items)
        self.verified.setEnabled(valid and len(sides) == 2)
        for s in "AB":
            self.zones[s].total.setText(f"{sum(x.side == s for x in self.items)} tables")
        if self.items:
            pairs = [{(i.member, i.case) for i in self.items if i.side == s} for s in "AB"]
            msg = f"{len(pairs[0] & pairs[1])} pairs   /   "
            msg += f"{len(pairs[0] ^ pairs[1])} one-sided   ·   Double-click labels to edit"
            if not valid:
                msg = "Enter member and case in the blank cells to enable comparison."
            self.status.setText(("Sample   ·   " if self.demo else "") + msg)
        else:
            self.status.setText(
                "Use B02_LC1.tsv for automatic pairing. Edit member and case below."
            )

    def redraw(self):
        self.grid.blockSignals(True)
        self.grid.setRowCount(0)
        self.items.sort(key=lambda i: (i.member, i.case, i.side))
        self.grid.setRowCount(len(self.items))
        for k, i in enumerate(self.items):
            for j, v in enumerate(
                [i.side, i.path.name, i.member, i.case, i.label, str(len(i.data.detail_rows))]
            ):
                item = QTableWidgetItem(v)
                if j not in (2, 3):
                    item.setFlags(item.flags() & ~Qt.ItemIsEditable)
                else:
                    item.setBackground(QColor("#eaf7f4" if v else "#ffe0b0"))
                item.setToolTip(str(i.path))
                self.grid.setItem(k, j, item)
        self.grid.blockSignals(False)
        self.verified.setChecked(False)
        self.verified.setText(
            "Use the synthetic sample’s matching IDs, m / kN / kN·m units and axes."
            if self.demo
            else "I verified IDs, cases, m / kN / kN·m units, axes and signs for A and B."
        )
        self.ready()

    def remove_selected(self):
        for k in sorted((i.row() for i in self.grid.selectionModel().selectedRows()), reverse=True):
            self.items.pop(k)
        if not self.items:
            self.demo = False
        self.redraw()

    def reset(self):
        self.items = []
        self.demo = False
        self.redraw()

    def start(self):
        if not self.run.isEnabled():
            return
        try:
            self.results = compare(self.items)
        except (OSError, ValueError, ArithmeticError) as e:
            self.alert(e)
            return
        changes = sum(r.kind == "Changed" for r in self.results)
        flags = sum(r.kind not in ("Changed", "Same") for r in self.results)
        pairs = sum(r.kind in ("Changed", "Same") for r in self.results)
        self.heading.setText("Sample results" if self.demo else "Revision results")
        self.summary.setText(
            f"{changes} changed stations    /    {pairs} paired stations    /    "
            f"{flags} flags    /    {len(self.items)} source tables"
        )
        self.warn.setText(
            ("Review unmatched or changed inputs. " if flags else "")
            + "Supplied rows only. Shared omissions are invisible. No design approval."
        )
        self.order.setCurrentIndex(0)
        self.search.clear()
        self.filter.setCurrentIndex(0 if changes or flags else 1)
        self.pages.setCurrentIndex(1)
        self.refresh()

    def inputs(self):
        self.pages.setCurrentIndex(0)
        self.results = []
        self.refresh()

    def refresh(self):
        q = self.search.text().strip().casefold()
        mode = self.filter.currentIndex()
        self.model.beginResetModel()
        self.model.rows = [
            r
            for r in self.results
            if (r.kind != "Same", True, r.kind not in ("Changed", "Same"), r.kind == "Changed")[
                mode
            ]
            and q in (r.member + " " + r.case).casefold()
        ]
        if self.order.currentIndex():
            idx = 2 if self.order.currentIndex() == 1 else 5
            self.model.rows.sort(
                key=lambda r: abs(Decimal(r.values[idx])) if r.values[idx] else -1, reverse=True
            )
        self.model.endResetModel()
        self.count.setText(f"{len(self.model.rows)} rows visible")
        self.note.setText("No rows match this filter.")
        if self.model.rows:
            self.table.setCurrentIndex(self.model.index(0, 0))

    def detail(self, index, previous):
        if index.isValid():
            self.note.setText(self.model.rows[index.row()].note)

    def export(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save all rows and source register", "ecverify-revisions.pdf", "PDF (*.pdf)"
        )
        if path:
            try:
                save_report(Path(path), self.items, self.results)
            except (ValueError, OSError) as e:
                self.alert(e)
            else:
                self.count.setText("Full PDF saved")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    window = Window()
    if sys.argv[1:] == ["--self-test"]:
        from tempfile import TemporaryDirectory

        window.setAttribute(Qt.WA_DontShowOnScreen)
        window.show()
        window.example()
        window.wait_for_load()
        window.verified.setChecked(True)
        window.run.click()
        window.order.setCurrentIndex(1)
        if (
            len(window.results) != 48
            or window.model.rowCount() != 24
            or window.model.rows[0].values[2] != "81"
        ):
            sys.exit(2)
        with TemporaryDirectory() as tmp:
            output = Path(tmp) / "sample.pdf"
            save_report(output, window.items, window.results)
            if not output.read_bytes().startswith(b"%PDF-"):
                sys.exit(3)
        with Path("ecverify-self-test.ok").open("x", encoding="utf8") as marker:
            marker.write(__version__)
        sys.exit(0)
    window.show()
    sys.exit(app.exec())

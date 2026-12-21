"""Paginated PDF output with a separate source register."""

import os
from datetime import datetime
from pathlib import Path
from tempfile import NamedTemporaryFile

from engine import headers
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QFont, QPageLayout, QPageSize, QPainter, QPdfWriter

from ecverify import __version__


def save_report(path, inputs, results):
    path = Path(path)
    if path.suffix.lower() != ".pdf":
        raise ValueError("Select a PDF filename.")
    with NamedTemporaryFile(dir=path.parent, suffix=".pdf", delete=False) as f:
        temp = Path(f.name)
    try:
        render(temp, inputs, results)
        if not temp.stat().st_size:
            raise OSError("No PDF data written.")
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def render(path, inputs, results):
    pdf = QPdfWriter(str(path))
    pdf.setResolution(110)
    pdf.setPageSize(QPageSize(QPageSize.A4))
    pdf.setPageOrientation(QPageLayout.Landscape)
    pdf.setTitle("ecverify • RFEM revision comparison")
    p = QPainter(pdf)
    if not p.isActive():
        raise OSError("Cannot create PDF.")
    p.setWindow(0, 0, 1160, 790)
    page = 0
    now = datetime.now().strftime("%Y-%m-%d %H:%M")

    def text(x, y, w, h, s, size=13, bold=False, color="#183248"):
        font = QFont("Segoe UI")
        font.setPixelSize(size)
        font.setBold(bold)
        p.setFont(font)
        p.setPen(QColor(color))
        p.drawText(QRect(x, y, w, h), Qt.AlignLeft | Qt.AlignVCenter | Qt.TextWrapAnywhere, s)

    def section(title, cols, widths, rows):
        nonlocal page
        y = 800
        for row in rows:
            font = QFont("Segoe UI")
            font.setPixelSize(13)
            p.setFont(font)
            h = max(
                [28]
                + [
                    p.fontMetrics()
                    .boundingRect(QRect(0, 0, w - 12, 500), Qt.TextWrapAnywhere, v)
                    .height()
                    + 10
                    for w, v in zip(widths, row, strict=True)
                ]
            )
            if y + h > 735:
                if page and not pdf.newPage():
                    raise OSError("Unable to add PDF page.")
                page += 1
                text(14, 0, 860, 40, "ecverify   /   " + title, 23, True)
                text(930, 0, 210, 40, now + "    ·    " + str(page), 15)
                text(
                    14,
                    44,
                    1130,
                    24,
                    "My in kN·m   /   Vz in kN   /   Δ = B − A   /   Raw RFEM signs   /   "
                    "Matching stations only   /   No interpolation",
                    14,
                )
                p.fillRect(10, 77, 1140, 30, QColor("#143449"))
                x = 10
                for c, w in zip(cols, widths, strict=True):
                    text(x + 6, 77, w - 12, 30, c, 13, True, "white")
                    x += w
                text(
                    14,
                    742,
                    1130,
                    34,
                    f"ecverify {__version__}    •    File comparison only. Verify member IDs, "
                    "units, cases and axes. Shared omissions are undetectable. No design "
                    "approval.",
                    13,
                )
                y = 107
            x = 10
            if row[0] not in ("Same", "A", "B"):
                p.fillRect(10, y, 1140, h, QColor("#eef6f6" if row[0] == "Changed" else "#fff1de"))
            for j, (v, w) in enumerate(zip(row, widths, strict=True)):
                text(x + 6, y, w - 12, h, v, 13, j == 0)
                x += w
            y += h
            p.setPen(QColor("#d3dee3"))
            p.drawLine(10, y, 1150, y)

    try:
        changed = sum(r.kind == "Changed" for r in results)
        flags = sum(r.kind not in ("Same", "Changed") for r in results)
        section(
            f"RFEM revisions    ·    {changed} changed stations    /    {flags} flags",
            headers,
            [100, 115, 100, 77, 91, 91, 91, 91, 91, 91, 102],
            (r.cells() for r in results),
        )
        section(
            "Source register    /    rows refer to original files",
            ["Side", "Member", "Case", "Table", "Section · length · nodes", "SHA-256"],
            [60, 110, 94, 280, 244, 352],
            ((i.side, i.member, i.case, i.path.name, i.label, i.data.sha256) for i in inputs),
        )
    finally:
        p.end()

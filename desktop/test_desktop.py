import pytest
from engine import batch, compare, demo_dir, suggest


def test_demo():
    inputs = [batch([demo_dir / side], side) for side in "AB"]
    assert list(map(len, inputs)) == [4, 4]
    results = compare(sum(inputs, []))
    assert len(results) == 48
    assert sum(r.kind == "Changed" for r in results) == 24
    mid = next(r for r in results if (r.member, r.case, r.station) == ("B02", "LC2", "3"))
    assert mid.values == ("162", "243", "81", "0", "0", "0")
    assert mid.lines == "7 / 7"


def test_missing_and_mapping(tmp_path):
    assert suggest("A_M12_LC1", "A") == ("M12", "LC1")
    assert suggest("B02_A_LC2", "A") == ("B02", "LC2")
    assert suggest("test", "A") == ("", "")
    with pytest.raises(ValueError):
        suggest("M12_B_LC1", "A")
    a = batch([demo_dir / "A"], "A")
    b = batch([demo_dir / "B"], "B")
    with pytest.raises(ValueError, match="Duplicate"):
        compare(a + b + [a[0]])
    with pytest.raises(ValueError, match="both revisions"):
        batch([a[0].path], "A", a)
    assert any(r.kind == "Only A" for r in compare(a + b[:-1]))
    f = tmp_path / "B02_LC2.txt"
    lines = b[-1].path.read_text().splitlines()
    lines.pop(6)
    f.write_text("\n".join(lines))
    rows = compare(a + b[:-1] + batch([f], "B"))
    assert any(r.kind == "Station A" and r.station == "3" for r in rows)
    f.write_text("unsupported")
    with pytest.raises(ValueError):
        batch([f], "B")


def test_mismatched_nodes(tmp_path):
    a = batch([demo_dir / "A"], "A")
    f = tmp_path / "B02_LC2.txt"
    f.write_text("9" + a[-1].path.read_text()[1:])
    assert compare([a[-1], *batch([f], "B")])[0].kind == "Blocked"


def test_window_drop_and_pdf(tmp_path, monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from app import Window, save_report
    from PySide6.QtCore import QMimeData, QPointF, Qt, QUrl
    from PySide6.QtGui import QDropEvent
    from PySide6.QtWidgets import QApplication

    qt = QApplication.instance() or QApplication([])
    w = Window()
    w.show()
    qt.processEvents()
    for s in "AB":
        data = QMimeData()
        data.setUrls([QUrl.fromLocalFile(str(demo_dir / s))])
        event = QDropEvent(QPointF(40, 50), Qt.CopyAction, data, Qt.LeftButton, Qt.NoModifier)
        w.zones[s].dropEvent(event)
        assert event.isAccepted()
        w.wait_for_load()
    assert len(w.items) == 8
    assert not w.run.isEnabled()
    w.verified.click()
    w.run.click()
    assert len(w.results) == 48 and w.model.rowCount() == 24
    w.search.setText("B02")
    assert w.model.rowCount() == 13
    target = tmp_path / "result.pdf"
    save_report(target, w.items, w.results)
    assert target.read_bytes().startswith(b"%PDF-")
    w.back.click()
    w.grid.item(0, 2).setText("edit")
    assert not w.run.isEnabled()
    w.close()


def test_resize_sign_and_file_integrity(tmp_path):
    a = batch([demo_dir / "A"], "A")[-1]
    b = tmp_path / "B02_LC2.tsv"
    b.write_text(
        a.path.read_text().replace("IPE 300", "IPE 330").replace("162.00000", "-162.00000")
    )
    loaded = batch([b], "B")[0]
    rows = compare([a, loaded])
    assert rows[0].kind == "Section" and "IPE 330" in rows[0].note
    assert any(r.values[:3] == ("162", "-162", "-324") for r in rows)
    b.write_text("changed")
    with pytest.raises(ValueError, match="changed on disk"):
        compare([a, loaded])


def test_batch_is_atomic(tmp_path):
    existing = batch([demo_dir / "A"], "A")
    bad = tmp_path / "custom.txt"
    bad.write_text("bad")
    with pytest.raises(ValueError):
        batch([demo_dir / "B", bad], "B", existing)
    assert len(existing) == 4
    bad.write_text(existing[0].path.read_text())
    with pytest.raises(ValueError, match="needs a member"):
        compare(existing + batch([bad], "B"))


def test_unsupported_component_and_missing_end(tmp_path):
    file = tmp_path / "B02_LC2.tsv"
    rows = (demo_dir / "A" / "B02_A_LC2.txt").read_text().splitlines()
    file.write_text("\n".join(rows[1:]))
    with pytest.raises(ValueError, match="end nodes"):
        batch([file], "A")
    cells = rows[0].split("\t")
    cells[3] = "1"
    rows[0] = "\t".join(cells)
    file.write_text("\n".join(rows))
    with pytest.raises(ValueError, match="unsupported force"):
        batch([file], "A")

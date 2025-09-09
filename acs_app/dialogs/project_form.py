# acs_app/dialogs/project_form.py
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QGroupBox,
    QLineEdit, QComboBox, QPushButton, QMessageBox, QTextEdit
)
from ..utils.paths_db import connect
from ..utils.dates import ddmmyyyy_to_iso, iso_to_ddmmyyyy

class ProjectDialog(QDialog):
    def __init__(self, parent=None, project_id=None):
        super().__init__(parent)
        self.setWindowTitle("Project")
        self.resize(640, 420)
        self.project_id = project_id

        v = QVBoxLayout(self)
        box = QGroupBox("Project Details"); v.addWidget(box)
        f = QFormLayout(box)

        self.name = QLineEdit()
        self.client = QLineEdit()
        self.location = QLineEdit()
        self.start = QLineEdit(); self.start.setPlaceholderText("DD-MM-YYYY")
        self.end   = QLineEdit(); self.end.setPlaceholderText("DD-MM-YYYY")
        self.status = QComboBox(); self.status.addItems(["Active", "On Hold", "Completed", "Cancelled"])
        self.notes = QTextEdit(); self.notes.setPlaceholderText("Notes…")

        f.addRow("Name:", self.name)
        f.addRow("Client:", self.client)
        f.addRow("Location:", self.location)
        f.addRow("Start:", self.start)
        f.addRow("End:", self.end)
        f.addRow("Status:", self.status)
        f.addRow("Notes:", self.notes)

        hb = QHBoxLayout()
        bsave = QPushButton("Save"); bsave.clicked.connect(self.save)
        bclose = QPushButton("Close"); bclose.clicked.connect(self.accept)
        hb.addStretch(1); hb.addWidget(bsave); hb.addWidget(bclose)
        v.addLayout(hb)

        if self.project_id:
            self.load()

    def load(self):
        conn = connect(); cur = conn.cursor()
        cur.execute("""SELECT name, client, location, start_date, end_date, status, notes
                       FROM projects WHERE id=?""", (self.project_id,))
        r = cur.fetchone(); conn.close()
        if not r: return
        self.name.setText(r[0] or "")
        self.client.setText(r[1] or "")
        self.location.setText(r[2] or "")
        self.start.setText(iso_to_ddmmyyyy(r[3]) if r[3] else "")
        self.end.setText(iso_to_ddmmyyyy(r[4]) if r[4] else "")
        self.status.setCurrentText(r[5] or "Active")
        self.notes.setPlainText(r[6] or "")

    def save(self):
        nm = (self.name.text() or "").strip()
        if not nm:
            QMessageBox.information(self, "Project", "Name is required."); return
        def to_iso(txt):
            t = (txt or "").strip()
            return ddmmyyyy_to_iso(t) if t else None
        s_iso = None; e_iso = None
        try:
            s_iso = to_iso(self.start.text())
            e_iso = to_iso(self.end.text())
        except Exception:
            QMessageBox.information(self, "Dates", "Invalid date. Use DD-MM-YYYY."); return

        conn = connect(); cur = conn.cursor()
        if self.project_id:
            cur.execute("""UPDATE projects SET name=?, client=?, location=?, start_date=?, end_date=?, status=?, notes=?
                           WHERE id=?""",
                        (nm, self.client.text(), self.location.text(), s_iso, e_iso,
                         self.status.currentText(), self.notes.toPlainText(), self.project_id))
        else:
            cur.execute("""INSERT INTO projects(name, client, location, start_date, end_date, status, notes)
                           VALUES(?,?,?,?,?,?,?)""",
                        (nm, self.client.text(), self.location.text(), s_iso, e_iso,
                         self.status.currentText(), self.notes.toPlainText()))
            self.project_id = cur.lastrowid
        conn.commit(); conn.close()
        QMessageBox.information(self, "Saved", "Project saved.")
        self.accept()

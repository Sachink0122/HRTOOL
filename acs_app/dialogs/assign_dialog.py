# acs_app/dialogs/assign_dialog.py
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QGroupBox,
    QComboBox, QLineEdit, QSpinBox, QPushButton, QMessageBox, QTextEdit
)
from ..utils.paths_db import connect
from ..utils.dates import ddmmyyyy_to_iso, iso_to_ddmmyyyy

class AssignDialog(QDialog):
    """
    Assign an existing candidate to a project.
    """
    def __init__(self, parent=None, project_id=None, candidate_id=None):
        super().__init__(parent)
        self.setWindowTitle("Assign Candidate")
        self.resize(640, 420)

        v = QVBoxLayout(self)
        box = QGroupBox("Assignment"); v.addWidget(box)
        f = QFormLayout(box)

        # lookups
        conn = connect(); cur = conn.cursor()
        cur.execute("""SELECT id, TRIM(COALESCE(first_name,'')||' '||COALESCE(middle_name,'')||' '||COALESCE(last_name,'')) 
                       FROM candidates ORDER BY 2 COLLATE NOCASE""")
        self.cands = cur.fetchall()
        cur.execute("""SELECT id, name FROM projects ORDER BY name COLLATE NOCASE""")
        self.projs = cur.fetchall()
        conn.close()

        self.cmb_cand = QComboBox(); 
        for cid, nm in self.cands: self.cmb_cand.addItem(nm or f"ID:{cid}", cid)
        self.cmb_proj = QComboBox();
        for pid, nm in self.projs: self.cmb_proj.addItem(nm, pid)

        if candidate_id:
            idx = next((i for i,(cid,_) in enumerate(self.cands) if cid==candidate_id), 0)
            self.cmb_cand.setCurrentIndex(idx)
        if project_id:
            idx = next((i for i,(pid,_) in enumerate(self.projs) if pid==project_id), 0)
            self.cmb_proj.setCurrentIndex(idx)

        self.role = QLineEdit()
        self.start = QLineEdit(); self.start.setPlaceholderText("DD-MM-YYYY")
        self.end   = QLineEdit(); self.end.setPlaceholderText("DD-MM-YYYY (optional)")
        self.alloc = QSpinBox(); self.alloc.setRange(1, 100); self.alloc.setValue(100)
        self.notes = QTextEdit()

        f.addRow("Candidate:", self.cmb_cand)
        f.addRow("Project:", self.cmb_proj)
        f.addRow("Role:", self.role)
        f.addRow("Start:", self.start)
        f.addRow("End:", self.end)
        f.addRow("Allocation %:", self.alloc)
        f.addRow("Notes:", self.notes)

        hb = QHBoxLayout()
        bsave = QPushButton("Assign"); bsave.clicked.connect(self.save)
        bclose = QPushButton("Close"); bclose.clicked.connect(self.accept)
        hb.addStretch(1); hb.addWidget(bsave); hb.addWidget(bclose)
        v.addLayout(hb)

    def save(self):
        cid = self.cmb_cand.currentData()
        pid = self.cmb_proj.currentData()
        if not cid or not pid:
            QMessageBox.information(self, "Assign", "Select candidate and project."); return
        try:
            s_iso = ddmmyyyy_to_iso((self.start.text() or "").strip())
            e_txt = (self.end.text() or "").strip()
            e_iso = ddmmyyyy_to_iso(e_txt) if e_txt else None
        except Exception:
            QMessageBox.information(self, "Dates", "Invalid date. Use DD-MM-YYYY."); return
        conn = connect(); cur = conn.cursor()
        cur.execute("""INSERT INTO assignments(candidate_id, project_id, role, start_date, end_date, allocation_pct, notes)
                       VALUES(?,?,?,?,?,?,?)""",
                    (cid, pid, self.role.text().strip(), s_iso, e_iso, int(self.alloc.value()), self.notes.toPlainText()))
        conn.commit(); conn.close()
        QMessageBox.information(self, "Assigned", "Assignment saved.")
        self.accept()

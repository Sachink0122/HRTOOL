# acs_app/pages/projects_page.py
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QPushButton, QTableWidget,
    QTableWidgetItem, QHeaderView, QMessageBox
)
from ..utils.paths_db import connect
from ..utils.dates import iso_to_ddmmyyyy
from ..utils.style import style_table
from ..dialogs.project_form import ProjectDialog
from ..dialogs.assign_dialog import AssignDialog

class ProjectsPage(QWidget):
    def __init__(self, parent=None, on_changed=None):
        super().__init__(parent)
        self.on_changed = on_changed
        v = QVBoxLayout(self); v.setContentsMargins(14,14,14,14)

        top = QHBoxLayout()
        bnew = QPushButton("New Project"); bnew.clicked.connect(self.new_project)
        bexport = QPushButton("Export"); bexport.clicked.connect(self.export_csv)
        top.addWidget(bnew); top.addStretch(1); top.addWidget(bexport)
        v.addLayout(top)

        box = QGroupBox("Projects")
        vb = QVBoxLayout(box)
        self.tbl = QTableWidget(); vb.addWidget(self.tbl)
        self.tbl.setColumnCount(9)
        self.tbl.setHorizontalHeaderLabels(["Name","Client","Location","Start","End","Status","Team","Edit","Delete"])
        style_table(self.tbl)
        h = self.tbl.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        for c in range(1,6): h.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        for c in (6,7,8): h.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        v.addWidget(box)

        self.reload()

    def reload(self):
        self.tbl.setRowCount(0)
        conn = connect(); cur = conn.cursor()
        cur.execute("""SELECT id, name, client, location, start_date, end_date, status FROM projects ORDER BY name""")
        rows = cur.fetchall(); conn.close()
        for pid, name, client, loc, s, e, st in rows:
            r = self.tbl.rowCount(); self.tbl.insertRow(r)
            vals = [name or "", client or "", loc or "",
                    iso_to_ddmmyyyy(s) if s else "", iso_to_ddmmyyyy(e) if e else "", st or ""]
            for i,val in enumerate(vals):
                it = QTableWidgetItem(val); 
                if i==0: it.setData(32, pid)  # Qt.UserRole
                self.tbl.setItem(r, i, it)
            # actions
            self._put_actions(r, pid)

    def _put_actions(self, row, pid):
        from PyQt5.QtWidgets import QWidget, QHBoxLayout
        # team
        w1 = QWidget(); l1=QHBoxLayout(w1); l1.setContentsMargins(0,0,0,0)
        bteam = QPushButton("Team"); bteam.clicked.connect(lambda _, p=pid: self.view_team(p))
        l1.addWidget(bteam); l1.addStretch(1)
        self.tbl.setCellWidget(row, 6, w1)
        # edit
        w2 = QWidget(); l2=QHBoxLayout(w2); l2.setContentsMargins(0,0,0,0)
        bedit = QPushButton("Edit"); bedit.clicked.connect(lambda _, p=pid: self.edit_project(p))
        l2.addWidget(bedit); l2.addStretch(1)
        self.tbl.setCellWidget(row, 7, w2)
        # delete
        w3 = QWidget(); l3=QHBoxLayout(w3); l3.setContentsMargins(0,0,0,0)
        bdel = QPushButton("Delete"); bdel.clicked.connect(lambda _, p=pid: self.delete_project(p))
        l3.addWidget(bdel); l3.addStretch(1)
        self.tbl.setCellWidget(row, 8, w3)

    def new_project(self):
        if ProjectDialog(self).exec_():
            self.reload(); 
            if self.on_changed: self.on_changed()

    def edit_project(self, pid):
        if ProjectDialog(self, pid).exec_():
            self.reload(); 
            if self.on_changed: self.on_changed()

    def delete_project(self, pid):
        from PyQt5.QtWidgets import QMessageBox
        if QMessageBox.question(self, "Delete Project", "Delete project and all its assignments?",
                                QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        conn = connect(); cur = conn.cursor()
        cur.execute("DELETE FROM assignments WHERE project_id=?", (pid,))
        cur.execute("DELETE FROM projects WHERE id=?", (pid,))
        conn.commit(); conn.close()
        self.reload()
        if self.on_changed: self.on_changed()

    def view_team(self, pid):
        # quick list of assignments for this project
        from PyQt5.QtWidgets import QDialog, QVBoxLayout, QTableWidget, QTableWidgetItem, QHeaderView
        dlg = QDialog(self); dlg.setWindowTitle("Project Team"); dlg.resize(720, 420)
        vv = QVBoxLayout(dlg)
        t = QTableWidget(); vv.addWidget(t)
        t.setColumnCount(6)
        t.setHorizontalHeaderLabels(["Candidate","Role","Start","End","Allocation %","Notes"])
        t.verticalHeader().setVisible(False)
        t.setAlternatingRowColors(True)
        h = t.horizontalHeader(); h.setSectionResizeMode(0, QHeaderView.Stretch)
        for c in (1,2,3,4,5): h.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        conn = connect(); cur = conn.cursor()
        cur.execute("""
            SELECT TRIM(COALESCE(c.first_name,'')||' '||COALESCE(c.middle_name,'')||' '||COALESCE(c.last_name,'')),
                   a.role, a.start_date, a.end_date, a.allocation_pct, a.notes
            FROM assignments a
            JOIN candidates c ON c.id=a.candidate_id
            WHERE a.project_id=? ORDER BY a.start_date
        """, (pid,))
        for nm, role, s, e, pct, notes in cur.fetchall():
            r=t.rowCount(); t.insertRow(r)
            t.setItem(r,0,QTableWidgetItem(nm or ""))
            t.setItem(r,1,QTableWidgetItem(role or ""))
            t.setItem(r,2,QTableWidgetItem(iso_to_ddmmyyyy(s) if s else ""))
            t.setItem(r,3,QTableWidgetItem(iso_to_ddmmyyyy(e) if e else ""))
            t.setItem(r,4,QTableWidgetItem(str(pct or "")))
            t.setItem(r,5,QTableWidgetItem(notes or ""))
        conn.close()
        dlg.exec_()

    def export_csv(self):
        from PyQt5.QtWidgets import QFileDialog, QMessageBox
        import csv
        path, _ = QFileDialog.getSaveFileName(self, "Export Projects", "projects.csv", "CSV (*.csv)")
        if not path: return
        conn = connect(); cur = conn.cursor()
        cur.execute("""SELECT name, client, location, start_date, end_date, status FROM projects ORDER BY name""")
        rows = cur.fetchall(); conn.close()
        with open(path,"w",newline="",encoding="utf-8") as f:
            w=csv.writer(f); w.writerow(["Name","Client","Location","Start","End","Status"])
            for name, client, loc, s, e, st in rows:
                w.writerow([name, client, loc, iso_to_ddmmyyyy(s) if s else "", iso_to_ddmmyyyy(e) if e else "", st or ""])
        QMessageBox.information(self, "Export", f"Saved: {path}")

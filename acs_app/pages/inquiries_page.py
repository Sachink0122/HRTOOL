# acs_app/pages/inquiries_page.py
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLineEdit,
    QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox
)
from ..utils.paths_db import connect
from ..dialogs.inquiry_dialog import InquiryDialog
from ..utils.dates import iso_to_ddmmyyyy
from ..utils.style import style_table

class InquiriesPage(QWidget):
    def __init__(self, parent=None, on_changed=None):
        super().__init__(parent)
        self.on_changed = on_changed

        v = QVBoxLayout(self); v.setContentsMargins(12,12,12,12)

        # Top bar: New Inquiry + Refresh + search
        bar = QHBoxLayout()
        self.btn_new = QPushButton("New Inquiry")
        self.btn_new.clicked.connect(self.new_inquiry)
        self.btn_refresh = QPushButton("Refresh")
        self.btn_refresh.clicked.connect(self.reload)
        self.q = QLineEdit(); self.q.setPlaceholderText("Search (ref / client / manager / project / location / status)…")
        self.q.textChanged.connect(self.reload)
        bar.addWidget(self.btn_new)
        bar.addWidget(self.btn_refresh)
        bar.addStretch(1)
        bar.addWidget(self.q, 3)
        v.addLayout(bar)

        # Table
        self.tbl = QTableWidget()
        v.addWidget(self.tbl, 1)
        self.tbl.setColumnCount(10)
        self.tbl.setHorizontalHeaderLabels([
            "Ref No", "Client", "PM", "Project", "Location", "Needed",
            "Status", "Date", "Edit", "Delete"
        ])
        style_table(self.tbl)
        h = self.tbl.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(1, QHeaderView.Stretch)
        for c in (2,3,4,5,6,7,8,9):
            h.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        self.tbl.verticalHeader().setVisible(False)

        self.reload()

    def new_inquiry(self):
        dlg = InquiryDialog(self, None)
        if dlg.exec_():
            self.reload()
            if self.on_changed: self.on_changed()

    def edit_inquiry(self, inq_id):
        dlg = InquiryDialog(self, inq_id)
        if dlg.exec_():
            self.reload()
            if self.on_changed: self.on_changed()

    def del_inquiry(self, inq_id, ref):
        if QMessageBox.question(self, "Delete Inquiry",
                                f"Delete inquiry '{ref}'?",
                                QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        con = connect(); cur = con.cursor()
        cur.execute("DELETE FROM inquiry_candidates WHERE inquiry_id=?", (inq_id,))
        cur.execute("DELETE FROM inquiries WHERE id=?", (inq_id,))
        con.commit(); con.close()
        self.reload()
        if self.on_changed: self.on_changed()

    def reload(self):
        qtext = (self.q.text() or "").strip().lower()
        con = connect(); cur = con.cursor()
        if qtext:
            like = f"%{qtext}%"
            cur.execute("""
                SELECT i.id, i.ref_no, COALESCE(c.name,''), COALESCE(i.pm_name,''),
                       COALESCE(i.project_name,''), COALESCE(i.project_location,''),
                       COALESCE(i.engineers_needed,0), COALESCE(i.status,''),
                       COALESCE(i.inquiry_date,'')
                FROM inquiries i
                LEFT JOIN clients c ON c.id = i.client_id
                WHERE LOWER(i.ref_no) LIKE ? OR LOWER(COALESCE(c.name,'')) LIKE ?
                   OR LOWER(COALESCE(i.pm_name,'')) LIKE ?
                   OR LOWER(COALESCE(i.project_name,'')) LIKE ?
                   OR LOWER(COALESCE(i.project_location,'')) LIKE ?
                   OR LOWER(COALESCE(i.status,'')) LIKE ?
                ORDER BY i.id DESC
            """, (like, like, like, like, like, like))
        else:
            cur.execute("""
                SELECT i.id, i.ref_no, COALESCE(c.name,''), COALESCE(i.pm_name,''),
                       COALESCE(i.project_name,''), COALESCE(i.project_location,''),
                       COALESCE(i.engineers_needed,0), COALESCE(i.status,''),
                       COALESCE(i.inquiry_date,'')
                FROM inquiries i
                LEFT JOIN clients c ON c.id = i.client_id
                ORDER BY i.id DESC
            """)
        rows = cur.fetchall(); con.close()

        self.tbl.setRowCount(0)
        for (iid, ref, client, pm, proj, loc, need, status, d) in rows:
            r = self.tbl.rowCount(); self.tbl.insertRow(r)
            self.tbl.setItem(r, 0, QTableWidgetItem(ref or ""))
            self.tbl.setItem(r, 1, QTableWidgetItem(client or ""))
            self.tbl.setItem(r, 2, QTableWidgetItem(pm or ""))
            self.tbl.setItem(r, 3, QTableWidgetItem(proj or ""))
            self.tbl.setItem(r, 4, QTableWidgetItem(loc or ""))
            self.tbl.setItem(r, 5, QTableWidgetItem(str(need or 0)))
            self.tbl.setItem(r, 6, QTableWidgetItem(status or ""))
            try:
                self.tbl.setItem(r, 7, QTableWidgetItem(iso_to_ddmmyyyy(d) if d else ""))
            except Exception:
                self.tbl.setItem(r, 7, QTableWidgetItem(d or ""))

            # Edit / Delete buttons
            btn_e = QPushButton("Edit")
            btn_e.clicked.connect(lambda _, x=iid: self.edit_inquiry(x))
            self.tbl.setCellWidget(r, 8, btn_e)

            btn_d = QPushButton("Delete")
            btn_d.clicked.connect(lambda _, x=iid, rr=ref: self.del_inquiry(x, rr or "(ref)"))
            self.tbl.setCellWidget(r, 9, btn_d)

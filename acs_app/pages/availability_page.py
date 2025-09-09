# acs_app/pages/availability_page.py
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox, QLabel, QLineEdit, QComboBox,
    QPushButton, QTableWidget, QTableWidgetItem, QHeaderView, QMessageBox
)
from PyQt5.QtCore import Qt
from ..utils.paths_db import connect
from ..utils.dates import ddmmyyyy_to_iso, iso_to_ddmmyyyy
from ..utils.style import style_table

class AvailabilityPage(QWidget):
    """
    Shows candidate availability on a chosen date, with filters.
      Status:
        - Assigned: has an assignment on the date
        - Bench: custom_fields('Bench') == 'Yes' (no active assignment)
        - Available: none of the above
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self); v.setContentsMargins(14,14,14,14)

        # Filters
        box = QGroupBox("Filters"); v.addWidget(box)
        hb = QHBoxLayout(box)
        hb.addWidget(QLabel("Date (DD-MM-YYYY):"))
        self.when = QLineEdit(); self.when.setPlaceholderText("DD-MM-YYYY")
        self.btn_apply = QPushButton("Apply"); self.btn_apply.clicked.connect(self.reload)
        hb.addWidget(self.when)
        hb.addSpacing(14)
        hb.addWidget(QLabel("Discipline:"))
        self.disc = QComboBox(); self.disc.addItems(["All","Mechanical","Electrical","Civil"])
        hb.addWidget(self.disc)
        hb.addSpacing(14)
        self.status = QComboBox(); self.status.addItems(["All","Available","Assigned","Bench"])
        hb.addWidget(QLabel("Status:")); hb.addWidget(self.status)
        hb.addSpacing(14)
        self.search_loc = QLineEdit(); self.search_loc.setPlaceholderText("Location filter…")
        hb.addWidget(self.search_loc,1)
        self.btn_export = QPushButton("Export"); self.btn_export.clicked.connect(self.export_csv)
        hb.addWidget(self.btn_export)

        # Table
        box2 = QGroupBox("Availability"); v.addWidget(box2,1)
        vb = QVBoxLayout(box2)
        self.tbl = QTableWidget(); vb.addWidget(self.tbl)
        self.tbl.setColumnCount(9)
        self.tbl.setHorizontalHeaderLabels(["Candidate","Discipline","Location","Status","Project","From","To","Alloc %","Bench?"])
        style_table(self.tbl)
        h = self.tbl.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        for c in (1,2,3,4,5,6,7,8): h.setSectionResizeMode(c, QHeaderView.ResizeToContents)

        self.tbl.cellClicked.connect(self._toggle_bench_clicked)

        # Default date = today
        from datetime import datetime
        self.when.setText(datetime.today().strftime("%d-%m-%Y"))
        self.reload()

    # ---- core ----
    def reload(self):
        try:
            iso_day = ddmmyyyy_to_iso((self.when.text() or "").strip())
        except Exception:
            QMessageBox.information(self,"Date","Invalid date. Use DD-MM-YYYY."); return

        disc = self.disc.currentText()
        status_filter = self.status.currentText()
        locq = (self.search_loc.text() or "").strip().lower()

        # Pull candidates
        conn = connect(); cur = conn.cursor()
        cur.execute("""SELECT id, TRIM(COALESCE(first_name,'')||' '||COALESCE(middle_name,'')||' '||COALESCE(last_name,'')),
                              discipline, location
                       FROM candidates""")
        cands = cur.fetchall()

        # prefetch bench flags
        cur.execute("""SELECT candidate_id, field_value FROM custom_fields 
                       WHERE field_label='Bench'""")
        bench = {cid:(val or "").strip().lower() in ("yes","true","1") for cid,val in cur.fetchall()}

        self.tbl.setRowCount(0)

        for cid, name, dsc, loc in cands:
            # discipline filter
            if disc != "All" and (dsc or "") != disc:
                continue
            if locq and loc and locq not in loc.lower():
                continue

            # active assignment that day?
            cur.execute("""
                SELECT p.name, a.start_date, a.end_date, a.allocation_pct
                FROM assignments a
                JOIN projects p ON p.id=a.project_id
                WHERE a.candidate_id=? AND date(?) BETWEEN date(a.start_date) AND date(COALESCE(a.end_date,'9999-12-31'))
                ORDER BY a.start_date DESC LIMIT 1
            """, (cid, iso_day))
            a = cur.fetchone()

            if a:
                st = "Assigned"; proj, s,e,pct = a
                from_dt = iso_to_ddmmyyyy(s) if s else ""
                to_dt   = iso_to_ddmmyyyy(e) if e else ""
                bench_flag = "No"
            else:
                # no active assignment: bench or available
                if bench.get(cid, False):
                    st = "Bench"; proj=""; from_dt=to_dt=""; pct=""
                    bench_flag = "Yes"
                else:
                    st = "Available"; proj=""; from_dt=to_dt=""; pct=""
                    bench_flag = "No"

            # status filter
            if status_filter != "All" and st != status_filter:
                continue

            r = self.tbl.rowCount(); self.tbl.insertRow(r)
            vals = [name or "", dsc or "", loc or "", st, proj, from_dt, to_dt, str(pct or ""), bench_flag]
            for i,val in enumerate(vals):
                it = QTableWidgetItem(val)
                if i==0: it.setData(32, cid)   # Qt.UserRole
                self.tbl.setItem(r, i, it)

    def _toggle_bench_clicked(self, row, col):
        if col != 8: return
        it = self.tbl.item(row,0)
        if not it: return
        cid = it.data(32)
        if not cid: return
        cur_txt = self.tbl.item(row, 8).text().strip()
        new_val = "No" if cur_txt=="Yes" else "Yes"
        conn = connect(); cur = conn.cursor()
        if new_val == "Yes":
            cur.execute("""
                INSERT INTO custom_fields(candidate_id, field_label, field_value)
                VALUES(?, 'Bench', 'Yes')
                ON CONFLICT(candidate_id, field_label)
                DO UPDATE SET field_value='Yes'
            """, (cid,))
        else:
            # either set to 'No' or remove the flag — we'll remove
            cur.execute("DELETE FROM custom_fields WHERE candidate_id=? AND field_label='Bench'", (cid,))
        conn.commit(); conn.close()
        self.tbl.setItem(row, 8, QTableWidgetItem(new_val))

    def export_csv(self):
        from PyQt5.QtWidgets import QFileDialog
        import csv
        path, _ = QFileDialog.getSaveFileName(self, "Export Availability", "availability.csv", "CSV (*.csv)")
        if not path: return
        with open(path,"w",newline="",encoding="utf-8") as f:
            w=csv.writer(f); 
            w.writerow(["Candidate","Discipline","Location","Status","Project","From","To","Allocation %","Bench?"])
            for r in range(self.tbl.rowCount()):
                row = [self.tbl.item(r,c).text() if self.tbl.item(r,c) else "" for c in range(self.tbl.columnCount())]
                w.writerow(row)

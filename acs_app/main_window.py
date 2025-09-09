# acs_app/main_window.py
from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QListWidget, QStackedWidget, QToolBar,
    QAction, QLineEdit, QSizePolicy, QLabel, QTableWidget, QTableWidgetItem,
    QGroupBox, QVBoxLayout, QHeaderView, QMessageBox, QFileDialog, QPushButton
)
from PyQt5.QtCore import Qt, QSize
from PyQt5.QtGui import QColor, QBrush
import os, csv
from datetime import datetime

# DB / utils
from .utils.paths_db import ensure_db, connect, DOCS_DIR
from .utils.dates import iso_to_ddmmyyyy
from .utils.style import style_table

# Schemas
from .utils.schema_projects import ensure_projects_schema
from .utils.schema_masters import ensure_masters_schema
from .utils.schema_candidates import ensure_passout_year_column
from .utils.schema_inquiries import ensure_inquiries_schema

# Pages / dialogs
from .charts.bar_chart import BarChartWidget
from .dialogs.candidate_form import CandidateDialog
from .dialogs.candidate_docs import DocsDialog
from .pages.projects_page import ProjectsPage
from .pages.availability_page import AvailabilityPage
from .pages.masters_page import MastersPage
from .pages.inquiries_page import InquiriesPage


class MainWindow(QMainWindow):
    """
    Shell:
      - Sidebar: CV Repository, Dashboard, Projects, Inquiries, Availability, Masters
      - Toolbar: New, Docs, Import, Export, Print Chart, Compact toggle, Global Search
      - CV Repository: table + actions
      - Dashboard: KPIs, Top Locations chart + table, Expired NDT, Today’s Birthdays
      - Projects, Inquiries, Availability, Masters
    """
    def __init__(self):
        super().__init__()
        # Ensure DB and schemas (safe to call every start)
        ensure_db()
        ensure_projects_schema()
        ensure_masters_schema()
        ensure_passout_year_column()
        ensure_inquiries_schema()

        self.setWindowTitle("ACS • HR CV Management")
        self.resize(1320, 880)

        # ---------- central layout ----------
        central = QWidget(); self.setCentralWidget(central)
        root = QHBoxLayout(central); root.setContentsMargins(0, 0, 0, 0)

        # Sidebar
        self.sidebar = QListWidget()
        # Keep order in sync with stack pages below
        self.sidebar.addItems(["CV Repository", "Dashboard", "Projects", "Inquiries", "Availability", "Masters"])
        self.sidebar.setFixedWidth(220)
        root.addWidget(self.sidebar)

        # Pages stack
        self.stack = QStackedWidget(); root.addWidget(self.stack)

        # ---------- toolbar ----------
        tb = QToolBar("Main"); tb.setIconSize(QSize(20, 20))
        tb.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self.addToolBar(Qt.TopToolBarArea, tb)

        style = self.style()
        act_new    = QAction(style.standardIcon(style.SP_FileIcon), "New", self, triggered=self.open_form)
        act_docs   = QAction(style.standardIcon(style.SP_DirOpenIcon), "Docs", self, triggered=self.manage_documents)
        act_import = QAction(style.standardIcon(style.SP_DialogOpenButton), "Import", self, triggered=self.open_import_wizard)
        act_export = QAction(style.standardIcon(style.SP_DialogSaveButton), "Export", self, triggered=self.export_excel)
        act_print  = QAction(style.standardIcon(style.SP_ComputerIcon), "Print Chart", self, triggered=self.print_chart)
        self.act_compact = QAction(style.standardIcon(style.SP_ToolBarHorizontalExtensionButton),
                                   "Compact", self, checkable=True, triggered=self.toggle_compact)

        tb.addAction(act_new); tb.addAction(act_docs); tb.addAction(act_import)
        tb.addAction(act_export); tb.addAction(act_print)
        tb.addSeparator(); tb.addAction(self.act_compact); tb.addSeparator()

        # Global search (CV Repository)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search (name / mobile / email / qualification / certificates / discipline / location)…")
        self.search.setMinimumHeight(38); self.search.setMinimumWidth(620)
        self.search.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.search.textChanged.connect(self.refresh_all)
        tb.addWidget(QLabel("  ")); tb.addWidget(self.search)

        # ---------- CV Repository page ----------
        self.page_cv = QWidget()
        cv = QVBoxLayout(self.page_cv); cv.setContentsMargins(14, 14, 14, 14)

        box = QGroupBox("Candidates (Table View)"); cv.addWidget(box)
        v = QVBoxLayout(box)

        self.tbl = QTableWidget(); v.addWidget(self.tbl)

        # Visible Passout Year (next to Exp)
        self.tbl.setColumnCount(15)
        self.tbl.setHorizontalHeaderLabels([
            "Name", "Mobile", "Email", "DOB", "Gender",
            "Exp (Yrs)", "Passout Year",
            "Qualification", "Certificates", "Discipline", "Location",
            "NDT Expiry", "Docs", "Edit", "Delete"
        ])
        style_table(self.tbl)
        self.tbl.cellDoubleClicked.connect(self.open_docs_from_row)
        self.stack.addWidget(self.page_cv)

        # ---------- Dashboard ----------
        self.page_dash = QWidget()
        dash = QVBoxLayout(self.page_dash); dash.setContentsMargins(14, 14, 14, 14)

        def kpi(title):
            g = QGroupBox(title); vv = QVBoxLayout(g)
            lab = QLabel("0"); lab.setAlignment(Qt.AlignCenter)
            lab.setStyleSheet("font-size:30px;font-weight:800;padding:10px;")
            vv.addWidget(lab); return g, lab

        krow = QWidget(); kl = QHBoxLayout(krow); kl.setContentsMargins(0,0,0,0)
        self.card_total = kpi("Total Candidates"); kl.addWidget(self.card_total[0])
        self.card_mech  = kpi("Mechanical");       kl.addWidget(self.card_mech[0])
        self.card_elec  = kpi("Electrical");       kl.addWidget(self.card_elec[0])
        self.card_civil = kpi("Civil");            kl.addWidget(self.card_civil[0])
        dash.addWidget(krow)

        g = QGroupBox("Top Locations Chart"); dash.addWidget(g)
        gg = QVBoxLayout(g)
        self.chart = BarChartWidget(self); gg.addWidget(self.chart)

        g2 = QGroupBox("Top Locations (Summary)"); dash.addWidget(g2)
        v2 = QVBoxLayout(g2)
        self.tbl_top = QTableWidget(); self.tbl_top.setColumnCount(2)
        self.tbl_top.setHorizontalHeaderLabels(["Location", "Count"])
        style_table(self.tbl_top, stretch_first_col=False)
        self.tbl_top.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        v2.addWidget(self.tbl_top)

        g3 = QGroupBox("Expired NDT Certifications"); dash.addWidget(g3)
        v3 = QVBoxLayout(g3)
        self.tbl_expired = QTableWidget(); self.tbl_expired.setColumnCount(2)
        self.tbl_expired.setHorizontalHeaderLabels(["Candidate Name", "NDT Expiry Date"])
        style_table(self.tbl_expired, stretch_first_col=True)
        v3.addWidget(self.tbl_expired)

        g4 = QGroupBox("Today's Birthdays"); dash.addWidget(g4)
        v4 = QVBoxLayout(g4)
        self.tbl_bday = QTableWidget(); self.tbl_bday.setColumnCount(2)
        self.tbl_bday.setHorizontalHeaderLabels(["Candidate Name", "DOB"])
        style_table(self.tbl_bday, stretch_first_col=True)
        v4.addWidget(self.tbl_bday)

        self.stack.addWidget(self.page_dash)

        # ---------- Projects page ----------
        self.page_projects = ProjectsPage(self, on_changed=self.refresh_all)
        self.stack.addWidget(self.page_projects)

        # ---------- Inquiries page ----------
        self.page_inquiries = InquiriesPage(self, on_changed=self.refresh_all)
        self.stack.addWidget(self.page_inquiries)

        # ---------- Availability page ----------
        self.page_avail = AvailabilityPage(self)
        self.stack.addWidget(self.page_avail)

        # ---------- Masters page ----------
        self.page_masters = MastersPage(self)
        self.stack.addWidget(self.page_masters)

        # wiring
        self.sidebar.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.stack.setCurrentIndex(0)

        self.apply_header_sizing()
        self.refresh_all()

    # ------------ UI helpers ------------
    def apply_header_sizing(self):
        h = self.tbl.horizontalHeader()
        # data columns (0..10) compact; Name (0) stretches
        for col in range(0, 11):  # up to Location (index 10)
            h.setSectionResizeMode(col, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        # NDT + action buttons
        for col in [11, 12, 13, 14]:
            h.setSectionResizeMode(col, QHeaderView.ResizeToContents)

    def toggle_compact(self, checked=False):
        tb = self.findChildren(QToolBar)[0]
        tb.setToolButtonStyle(Qt.ToolButtonIconOnly if checked else Qt.ToolButtonTextBesideIcon)

    # ------------ Data helpers ------------
    def all_rows(self):
        """
        Returns raw candidate rows, including passout_year.
        Cols: id, first_name, middle_name, last_name, discipline, location, dob, email, mobile,
              qualification, certificates, gender, passout_year
        """
        q = (self.search.text() or "").strip().lower()
        conn = connect(); cur = conn.cursor()
        if q:
            like = f"%{q}%"
            cur.execute("""
                SELECT id, first_name, middle_name, last_name, discipline, location, dob, email, mobile,
                       qualification, certificates, gender, passout_year
                FROM candidates
                WHERE LOWER(COALESCE(first_name,'') || ' ' || COALESCE(middle_name,'') || ' ' || COALESCE(last_name,'')) LIKE ?
                   OR LOWER(COALESCE(mobile,'')) LIKE ?
                   OR LOWER(COALESCE(email,'')) LIKE ?
                   OR LOWER(COALESCE(qualification,'')) LIKE ?
                   OR LOWER(COALESCE(certificates,'')) LIKE ?
                   OR LOWER(COALESCE(discipline,'')) LIKE ?
                   OR LOWER(COALESCE(location,'')) LIKE ?
            """, (like, like, like, like, like, like, like))
        else:
            cur.execute("""
                SELECT id, first_name, middle_name, last_name, discipline, location, dob, email, mobile,
                       qualification, certificates, gender, passout_year
                FROM candidates
            """)
        rows = cur.fetchall(); conn.close()
        return rows

    def _experience_from(self, passout_year, cid):
        """
        Compute experience years as string:
        1) If passout_year integer -> now.year - passout_year
        2) Else try custom_fields labels:
           'Experience' / 'Total Experience' / 'Years of Experience'
        """
        try:
            if passout_year is not None and str(passout_year).strip():
                py = int(str(passout_year).strip())
                this_year = datetime.now().year
                if 1970 <= py <= this_year + 1:
                    return str(max(0, this_year - py))
        except Exception:
            pass

        # fallback to custom_fields text (leave as-is)
        con = connect(); cur = con.cursor()
        cur.execute("""
            SELECT field_value
            FROM custom_fields
            WHERE candidate_id=? AND LOWER(field_label) IN
                  ('experience','total experience','years of experience')
            LIMIT 1
        """, (cid,))
        r = cur.fetchone(); con.close()
        return (r[0] if r and r[0] else "")

    def refresh_all(self):
        self.refresh_table()
        self.refresh_dashboard()
        if hasattr(self, "page_avail"): self.page_avail.reload()
        if hasattr(self, "page_projects"): self.page_projects.reload()
        if hasattr(self, "page_inquiries"): self.page_inquiries.reload()

    def refresh_table(self):
        rows = self.all_rows()
        self.tbl.setRowCount(0)

        def get_ndt(cid):
            conn = connect(); cur = conn.cursor()
            cur.execute("SELECT field_value FROM custom_fields WHERE candidate_id=? AND field_label='NDT Expiry Date' LIMIT 1", (cid,))
            r = cur.fetchone(); conn.close()
            if r and r[0]:
                try: return iso_to_ddmmyyyy(r[0])
                except Exception: return r[0]
            return ""

        for r in rows:
            cid = r[0]
            full_name = " ".join([x for x in [r[1], r[2], r[3]] if x]).strip()
            try:
                dob = iso_to_ddmmyyyy(r[6]) if r[6] else ""
            except Exception:
                dob = r[6] or ""
            exp_years = self._experience_from(r[12], cid)                  # passout_year at index 12
            passout_year_str = str(r[12]) if r[12] is not None else ""     # visible column
            ndt = get_ndt(cid)

            row_idx = self.tbl.rowCount()
            self.tbl.insertRow(row_idx)
            # Map to headers order
            values = [
                full_name,            # 0 Name
                r[8] or "",           # 1 Mobile
                r[7] or "",           # 2 Email
                dob,                  # 3 DOB
                r[11] or "",          # 4 Gender
                exp_years,            # 5 Exp (Yrs)
                passout_year_str,     # 6 Passout Year
                r[9] or "",           # 7 Qualification
                r[10] or "",          # 8 Certificates
                r[4] or "",           # 9 Discipline
                r[5] or "",           # 10 Location
                ndt                   # 11 NDT Expiry
            ]
            for col, val in enumerate(values):
                it = QTableWidgetItem(val)
                if col == 0:
                    it.setData(Qt.UserRole, cid)
                self.tbl.setItem(row_idx, col, it)

            # actions (shifted due to Passout Year col)
            self._put_action_buttons(row_idx, cid, full_name)

    def _put_action_buttons(self, row_idx, cid, full_name):
        # Docs
        b_docs = QPushButton("Docs")
        b_docs.clicked.connect(lambda _, c=cid: DocsDialog(c, self).exec_())
        self.tbl.setCellWidget(row_idx, 12, b_docs)  # NDT=11, Docs=12

        # Edit
        b_edit = QPushButton("Edit")
        b_edit.clicked.connect(lambda _, c=cid: self.edit_candidate(c))
        self.tbl.setCellWidget(row_idx, 13, b_edit)

        # Delete
        b_del = QPushButton("Delete")
        b_del.clicked.connect(lambda _, c=cid, n=full_name: self.delete_candidate(c, n))
        self.tbl.setCellWidget(row_idx, 14, b_del)

    def refresh_dashboard(self):
        rows = self.all_rows()
        total = len(rows)
        mech  = sum(1 for r in rows if (r[4] or "").lower() == "mechanical")
        elec  = sum(1 for r in rows if (r[4] or "").lower() == "electrical")
        civil = sum(1 for r in rows if (r[4] or "").lower() == "civil")
        self.card_total[1].setText(str(total))
        self.card_mech[1].setText(str(mech))
        self.card_elec[1].setText(str(elec))
        self.card_civil[1].setText(str(civil))

        # top locations
        counts = {}
        for r in rows:
            loc = (r[5] or "").strip()
            if loc:
                counts[loc] = counts.get(loc, 0) + 1
        top = sorted(counts.items(), key=lambda x: (-x[1], x[0]))[:10]
        self.chart.plot(top, title="Top Locations")

        self.tbl_top.setRowCount(0)
        for loc, cnt in sorted(counts.items(), key=lambda x: (-x[1], x[0])):
            rr = self.tbl_top.rowCount()
            self.tbl_top.insertRow(rr)
            self.tbl_top.setItem(rr, 0, QTableWidgetItem(loc))
            self.tbl_top.setItem(rr, 1, QTableWidgetItem(str(cnt)))

        # expired ndt
        conn = connect(); cur = conn.cursor()
        cur.execute("""
            SELECT c.first_name, c.middle_name, c.last_name, f.field_value
            FROM custom_fields f
            JOIN candidates c ON c.id = f.candidate_id
            WHERE f.field_label = 'NDT Expiry Date' AND date(f.field_value) < date('now')
        """)
        expired = cur.fetchall()
        self.tbl_expired.setRowCount(0)
        for fn, mn, ln, exp_iso in expired:
            name = " ".join([x for x in [fn, mn, ln] if x])
            try:
                dd = iso_to_ddmmyyyy(exp_iso)
            except Exception:
                dd = exp_iso or ""
            r = self.tbl_expired.rowCount(); self.tbl_expired.insertRow(r)
            itn = QTableWidgetItem(name); itd = QTableWidgetItem(dd)
            itn.setForeground(QBrush(QColor("red"))); itd.setForeground(QBrush(QColor("red")))
            self.tbl_expired.setItem(r, 0, itn); self.tbl_expired.setItem(r, 1, itd)
        conn.close()

        # birthdays today
        today_mmdd = datetime.today().strftime("%m-%d")
        conn = connect(); cur = conn.cursor()
        cur.execute("SELECT first_name, middle_name, last_name, dob FROM candidates")
        self.tbl_bday.setRowCount(0)
        for fn, mn, ln, dob_iso in cur.fetchall():
            try:
                if dob_iso and datetime.strptime(dob_iso, "%Y-%m-%d").strftime("%m-%d") == today_mmdd:
                    r = self.tbl_bday.rowCount(); self.tbl_bday.insertRow(r)
                    self.tbl_bday.setItem(r, 0, QTableWidgetItem(" ".join([x for x in [fn, mn, ln] if x])))
                    self.tbl_bday.setItem(r, 1, QTableWidgetItem(iso_to_ddmmyyyy(dob_iso)))
            except Exception:
                pass
        conn.close()

    # ------------ actions ------------
    def open_docs_from_row(self, row, *_):
        it = self.tbl.item(row, 0)
        if not it: return
        cid = it.data(Qt.UserRole)
        if cid: DocsDialog(cid, self).exec_()

    def open_form(self):
        dlg = CandidateDialog(self, None)
        if dlg.exec_():
            self.refresh_all()

    def edit_candidate(self, cid):
        dlg = CandidateDialog(self, cid)
        if dlg.exec_():
            self.refresh_all()

    def delete_candidate(self, cid, name):
        if QMessageBox.question(
            self, "Delete Candidate", f"Delete '{name}' and all their documents?",
            QMessageBox.Yes | QMessageBox.No
        ) != QMessageBox.Yes:
            return
        conn = connect(); cur = conn.cursor()
        # delete docs from disk
        cur.execute("SELECT enc_filename FROM documents WHERE candidate_id=?", (cid,))
        for (enc,) in cur.fetchall():
            try: os.remove(os.path.join(DOCS_DIR, enc))
            except Exception: pass
        # delete db rows
        cur.execute("DELETE FROM documents WHERE candidate_id=?", (cid,))
        cur.execute("DELETE FROM custom_fields WHERE candidate_id=?", (cid,))
        cur.execute("DELETE FROM candidates WHERE id=?", (cid,))
        conn.commit(); conn.close()
        self.refresh_all()

    def export_excel(self):
        rows = self.all_rows()
        if not rows:
            QMessageBox.information(self, "Export", "Nothing to export."); return
        path, _ = QFileDialog.getSaveFileName(self, "Export", "cv_repository.xlsx",
                                              "Excel Files (*.xlsx);;CSV Files (*.csv)")
        if not path: return

        def get_ndt(cid):
            conn = connect(); cur = conn.cursor()
            cur.execute("SELECT field_value FROM custom_fields WHERE candidate_id=? AND field_label='NDT Expiry Date' LIMIT 1", (cid,))
            r = cur.fetchone(); conn.close()
            if r and r[0]:
                try: return iso_to_ddmmyyyy(r[0])
                except Exception: return r[0]
            return ""

        headers = ["ID","Full Name","Mobile","Email","DOB","Gender",
                   "Exp (Yrs)","Passout Year",
                   "Qualification","Certificates","Discipline","Location",
                   "NDT Expiry"]
        if path.lower().endswith(".xlsx"):
            try:
                from openpyxl import Workbook
                wb = Workbook(); ws = wb.active; ws.title="Candidates"; ws.append(headers)
                for r in rows:
                    cid = r[0]; fullname = " ".join([x for x in [r[1],r[2],r[3]] if x])
                    try: dob = iso_to_ddmmyyyy(r[6]) if r[6] else ""
                    except Exception: dob = r[6] or ""
                    exp_years = self._experience_from(r[12], cid)
                    ws.append([cid, fullname, r[8], r[7], dob, r[11],
                               exp_years, r[12],
                               r[9], r[10], r[4], r[5], get_ndt(cid)])
                wb.save(path)
                QMessageBox.information(self, "Export", f"Exported to:\n{path}")
            except Exception:
                # fallback to CSV if openpyxl missing or error saving
                path = os.path.splitext(path)[0] + ".csv"
                self._export_csv(path, rows, headers, get_ndt)
        else:
            self._export_csv(path, rows, headers, get_ndt)

    def _export_csv(self, path, rows, headers, get_ndt):
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(headers)
            for r in rows:
                cid = r[0]; fullname = " ".join([x for x in [r[1],r[2],r[3]] if x])
                try: dob = iso_to_ddmmyyyy(r[6]) if r[6] else ""
                except Exception: dob = r[6] or ""
                exp_years = self._experience_from(r[12], cid)
                w.writerow([cid, fullname, r[8], r[7], dob, r[11],
                            exp_years, r[12],
                            r[9], r[10], r[4], r[5], get_ndt(cid)])
        QMessageBox.information(self, "Export", f"Exported to:\n{path}")

    def print_chart(self):
        """Print the Top Locations chart from the Dashboard."""
        if not hasattr(self, "chart"):
            QMessageBox.information(self, "Print", "Open the Dashboard once to generate the chart.")
            return
        import tempfile
        from PyQt5.QtGui import QPixmap, QPainter
        from PyQt5.QtPrintSupport import QPrinter, QPrintDialog

        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".png")
        tmp_path = tmp.name; tmp.close()
        try:
            self.chart.figure.savefig(tmp_path, dpi=200, bbox_inches="tight")
            pix = QPixmap(tmp_path)
        finally:
            try: os.remove(tmp_path)
            except Exception: pass

        printer = QPrinter(QPrinter.HighResolution)
        dlg = QPrintDialog(printer, self)
        dlg.setWindowTitle("Print Top Locations Chart")
        if dlg.exec_() == QPrintDialog.Accepted:
            painter = QPainter(printer)
            rect = painter.viewport()
            size = pix.size(); size.scale(rect.size(), Qt.KeepAspectRatio)
            painter.setViewport(rect.x(), rect.y(), size.width(), size.height())
            painter.setWindow(pix.rect())
            painter.drawPixmap(0, 0, pix)
            painter.end()

    def manage_documents(self):
        """Pick a candidate and open the Docs dialog."""
        conn = connect(); cur = conn.cursor()
        cur.execute("""
            SELECT id,
                   TRIM(COALESCE(first_name,'') || ' ' || COALESCE(middle_name,'') || ' ' || COALESCE(last_name,'')) AS nm
            FROM candidates
            ORDER BY 2 COLLATE NOCASE
        """)
        rows = cur.fetchall(); conn.close()
        if not rows:
            QMessageBox.information(self, "No candidates", "Please add a candidate first.")
            return
        names = [f"{(n or '(no name)')} (ID:{cid})" for cid, n in rows]

        # quick picker
        from PyQt5.QtWidgets import QInputDialog
        choice, ok = QInputDialog.getItem(self, "Select Candidate", "Candidate:", names, 0, False)
        if not ok or not choice:
            return
        idx = names.index(choice)
        DocsDialog(rows[idx][0], self).exec_()

    def open_import_wizard(self):
        """Excel/CSV Import Wizard"""
        from .dialogs.import_wizard import ImportWizard
        dlg = ImportWizard(self)
        if dlg.exec_():
            self.refresh_all()
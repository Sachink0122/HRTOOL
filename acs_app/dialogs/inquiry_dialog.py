# acs_app/dialogs/inquiry_dialog.py
import os
from datetime import datetime

from PyQt5.QtCore import Qt, QDate, QTime
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QGroupBox,
    QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QTextEdit,
    QDateEdit, QTimeEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QDialogButtonBox, QInputDialog,
    QScrollArea, QWidget
)

from ..utils.paths_db import connect
from ..utils.style import style_table
from ..utils.dates import iso_to_ddmmyyyy

# Optional helper: generate a new inquiry reference if your util isn't available
try:
    from ..utils.schema_inquiries import new_inquiry_ref
except Exception:
    def new_inquiry_ref() -> str:
        return datetime.utcnow().strftime("INQ%y%m%d-%H%M%S")


# ---------- helpers ----------

def ddmmyyyy_to_iso(s: str) -> str:
    """Accepts 'DD-MM-YYYY' and returns 'YYYY-MM-DD' or empty string on failure."""
    s = (s or "").strip()
    try:
        d = datetime.strptime(s, "%d-%m-%Y")
        return d.strftime("%Y-%m-%d")
    except Exception:
        return ""


def to_ddmmyyyy_iso(date_edit: QDateEdit):
    """Return (dd-mm-yyyy string, iso yyyy-mm-dd string) from a QDateEdit."""
    d = date_edit.date()
    return d.toString("dd-MM-yyyy"), d.toString("yyyy-MM-dd")


# ============================ Candidate Picker ============================

class CandidatePicker(QDialog):
    """Simple picker from candidates with search."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Select Candidate")
        self.resize(720, 520)

        v = QVBoxLayout(self)

        # Search bar
        top = QHBoxLayout()
        self.q = QLineEdit()
        self.q.setPlaceholderText("Search (name / qualification / branch / location)…")
        b = QPushButton("Search")
        b.clicked.connect(self.reload)
        top.addWidget(self.q, 1)
        top.addWidget(b)
        v.addLayout(top)

        # Table
        self.tbl = QTableWidget()
        v.addWidget(self.tbl, 1)
        self.tbl.setColumnCount(6)
        self.tbl.setHorizontalHeaderLabels(
            ["Name", "Qualification", "Experience", "Branch", "Location", "ID"]
        )
        style_table(self.tbl)
        self.tbl.verticalHeader().setVisible(False)
        h = self.tbl.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        for c in (1, 2, 3, 4, 5):
            h.setSectionResizeMode(c, QHeaderView.ResizeToContents)

        self.reload()

        # OK/Cancel
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    def reload(self):
        qtext = (self.q.text() or "").strip().lower()

        con = connect()
        cur = con.cursor()

        # detect if candidates.experience exists
        cur.execute("PRAGMA table_info(candidates)")
        cols = {r[1] for r in cur.fetchall()}
        has_exp = "experience" in cols

        # name & experience expressions
        nm_expr = (
            "TRIM(COALESCE(c.first_name,'') || ' ' || COALESCE(c.middle_name,'') || ' ' || "
            "COALESCE(c.last_name,''))"
        )
        exp_expr = (
            "c.experience"
            if has_exp
            else "(SELECT field_value FROM custom_fields WHERE candidate_id=c.id "
                 "AND LOWER(field_label) IN ('experience','total experience','years of experience') LIMIT 1)"
        )

        if qtext:
            like = f"%{qtext}%"
            cur.execute(
                f"""
                SELECT c.id,
                       {nm_expr} AS nm,
                       c.qualification,
                       {exp_expr} AS exp,
                       c.discipline,
                       c.location
                FROM candidates c
                WHERE LOWER({nm_expr}) LIKE ?
                   OR LOWER(COALESCE(c.qualification,'')) LIKE ?
                   OR LOWER(COALESCE({exp_expr},'')) LIKE ?
                   OR LOWER(COALESCE(c.discipline,'')) LIKE ?
                   OR LOWER(COALESCE(c.location,'')) LIKE ?
                ORDER BY nm
                """,
                (like, like, like, like, like),
            )
        else:
            cur.execute(
                f"""
                SELECT c.id,
                       {nm_expr} AS nm,
                       c.qualification,
                       {exp_expr} AS exp,
                       c.discipline,
                       c.location
                FROM candidates c
                ORDER BY nm
                """
            )

        rows = cur.fetchall()
        con.close()

        self.tbl.setRowCount(0)
        for cid, nm, qual, exp, branch, loc in rows:
            r = self.tbl.rowCount()
            self.tbl.insertRow(r)
            self.tbl.setItem(r, 0, QTableWidgetItem(nm or ""))
            self.tbl.setItem(r, 1, QTableWidgetItem(qual or ""))
            self.tbl.setItem(r, 2, QTableWidgetItem(exp or ""))
            self.tbl.setItem(r, 3, QTableWidgetItem(branch or ""))
            self.tbl.setItem(r, 4, QTableWidgetItem(loc or ""))
            it = QTableWidgetItem(str(cid))
            it.setData(Qt.UserRole, cid)
            self.tbl.setItem(r, 5, it)

    def selected(self):
        r = self.tbl.currentRow()
        if r < 0:
            return None
        it = self.tbl.item(r, 5)
        return int(it.data(Qt.UserRole)), self.tbl.item(r, 0).text()


# ============================ Inquiry Dialog ============================

class InquiryDialog(QDialog):
    """Create/Edit inquiry with per-person salaries and margin slab."""
    def __init__(self, parent=None, inquiry_id=None):
        super().__init__(parent)
        self.inquiry_id = inquiry_id
        self.setWindowTitle("Inquiry")
        # Scrollable shell for small screens
        self.resize(900, 620)
        outer = QVBoxLayout(self)
        area = QScrollArea(self)
        area.setWidgetResizable(True)
        container = QWidget()
        v = QVBoxLayout(container)
        area.setWidget(container)
        outer.addWidget(area)

        # --- Header group --- #
        g = QGroupBox("Inquiry Header")
        v.addWidget(g)
        f = QFormLayout(g)

        self.ref = QLineEdit()
        self.ref.setReadOnly(True)

        self.client = QComboBox()
        self.pm_name = QLineEdit()
        self.pm_desg = QLineEdit()
        self.pm_mobile = QLineEdit()
        self.pm_email = QLineEdit()

        self.project_name = QLineEdit()
        self.project_loc = QLineEdit()
        self.budget = QDoubleSpinBox()
        self.budget.setRange(0, 1e12)
        self.budget.setDecimals(2)
        self.duration = QLineEdit()

        self.needed = QSpinBox()
        self.needed.setRange(0, 999)

        self.qual = QLineEdit()
        self.exp = QLineEdit()
        self.branch = QLineEdit()
        self.expert = QLineEdit()

        self.hours = QDoubleSpinBox()
        self.hours.setRange(0, 24)
        self.hours.setDecimals(1)
        self.days = QDoubleSpinBox()
        self.days.setRange(0, 7)
        self.days.setDecimals(0)

        self.accom = QLineEdit()   # Yes/No or scope
        self.food = QLineEdit()
        self.travel = QLineEdit()
        self.other = QTextEdit()

        self.date = QDateEdit(calendarPopup=True)
        self.date.setDisplayFormat("dd-MM-yyyy")
        self.time = QTimeEdit()
        self.time.setDisplayFormat("hh:mm AP")

        self.slab = QComboBox()
        self.slab.setEditable(False)
        self.margin_pct = QDoubleSpinBox()
        self.margin_pct.setRange(0, 10000)
        self.margin_pct.setDecimals(2)

        # Layout rows
        f.addRow("Inquiry No.:", self.ref)
        f.addRow("Client:", self.client)
        f.addRow("Project Manager:", self.pm_name)
        f.addRow("Designation:", self.pm_desg)
        f.addRow("Contact No.:", self.pm_mobile)
        f.addRow("Email:", self.pm_email)
        f.addRow("Project Name:", self.project_name)
        f.addRow("Project Location:", self.project_loc)
        f.addRow("Budget:", self.budget)
        f.addRow("Project Duration:", self.duration)
        f.addRow("Number of Engineers Needed:", self.needed)
        f.addRow("Qualification Required:", self.qual)
        f.addRow("Experience Required:", self.exp)
        f.addRow("Branch:", self.branch)
        f.addRow("Specific Expertise:", self.expert)
        f.addRow("Working Hours Per Day:", self.hours)
        f.addRow("Working Days Per Week:", self.days)
        f.addRow("Accommodation Provided (Y/N or scope):", self.accom)
        f.addRow("Fooding Scope:", self.food)
        f.addRow("Travelling Scope:", self.travel)
        f.addRow("Other Instructions:", self.other)
        hf = QHBoxLayout()
        hf.addWidget(self.date)
        hf.addWidget(self.time)
        hf.addStretch(1)
        f.addRow("Inquiry Date & Time:", hf)
        h2 = QHBoxLayout()
        h2.addWidget(self.slab)
        h2.addWidget(self.margin_pct)
        h2.addStretch(1)
        f.addRow("Percentage Slab / Margin%:", h2)

        # --- Assigned people table --- #
        g2 = QGroupBox("Assigned Engineers / Salary & Margin")
        v.addWidget(g2)
        vv = QVBoxLayout(g2)

        bar = QHBoxLayout()
        b_add = QPushButton("Add Candidate…")
        b_add.clicked.connect(self.add_candidate)
        b_rem = QPushButton("Remove Row")
        b_rem.clicked.connect(self.remove_row)
        b_elg = QPushButton("Check Eligibility")
        b_elg.clicked.connect(self.check_eligibility)
        bar.addWidget(b_add)
        bar.addWidget(b_rem)
        bar.addStretch(1)
        bar.addWidget(b_elg)
        vv.addLayout(bar)

        self.tbl = QTableWidget()
        vv.addWidget(self.tbl)
        self.tbl.setColumnCount(6)
        self.tbl.setHorizontalHeaderLabels(
            ["Candidate", "Salary", "Margin %", "Margin Value", "Total", "ID"]
        )
        style_table(self.tbl)
        h = self.tbl.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        for c in (1, 2, 3, 4, 5):
            h.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        self.tbl.verticalHeader().setVisible(False)

        # --- footer --- #
        btns = QDialogButtonBox()
        btns.addButton("Cancel", QDialogButtonBox.RejectRole)
        b_save = btns.addButton("Save", QDialogButtonBox.AcceptRole)
        b_save_quit = btns.addButton("Save & Close", QDialogButtonBox.AcceptRole)
        btns.accepted.connect(self.save)
        btns.rejected.connect(self.reject)
        v.addWidget(btns)

        # data
        self.load_clients()
        self.load_slabs()

        if inquiry_id:
            self._load()
        else:
            self._prefill_new()

        self.slab.currentIndexChanged.connect(self.apply_slab)
        self.margin_pct.valueChanged.connect(self.apply_slab)

    # ---------- loads ----------

    def load_clients(self):
        con = connect()
        cur = con.cursor()
        cur.execute("SELECT id, name FROM clients WHERE COALESCE(active,1)=1 ORDER BY name")
        self._clients = cur.fetchall()
        con.close()
        self.client.clear()
        for cid, nm in self._clients:
            self.client.addItem(nm or "(Unnamed)", cid)

    def load_slabs(self):
        con = connect()
        cur = con.cursor()
        cur.execute(
            "SELECT id, name, percent FROM percentage_slabs WHERE COALESCE(active,1)=1 ORDER BY name"
        )
        self._slabs = cur.fetchall()
        con.close()
        self.slab.clear()
        self.slab.addItem("(None)", -1)
        for sid, nm, pct in self._slabs:
            self.slab.addItem(f"{nm} ({pct:.2f}%)", sid)
        self.margin_pct.setValue(0.0)

    def _prefill_new(self):
        self.ref.setText(new_inquiry_ref())
        self.date.setDate(QDate.currentDate())
        self.time.setTime(QTime.currentTime())
        self.margin_pct.setValue(0.0)

    def _load(self):
        con = connect()
        cur = con.cursor()
        cur.execute(
            """
            SELECT ref_no, client_id, pm_name, pm_designation, pm_mobile, pm_email,
                   project_name, project_location, budget, project_duration, engineers_needed,
                   qualification_required, experience_required, branch, expertise,
                   hours_per_day, days_per_week, accommodation, fooding, travelling, other_instructions,
                   inquiry_date, inquiry_time, slab_id, margin_pct
            FROM inquiries WHERE id=?
            """,
            (self.inquiry_id,),
        )
        r = cur.fetchone()
        if not r:
            con.close()
            return
        (
            ref, client_id, pmn, des, mob, em, pname, ploc, bud, dur, need, qual, exp, br, expt,
            hrs, dys, accom, food, trav, other, idate, itime, slab_id, mpct
        ) = r

        self.ref.setText(ref or "")
        idx = self.client.findData(client_id)
        if idx >= 0:
            self.client.setCurrentIndex(idx)
        self.pm_name.setText(pmn or "")
        self.pm_desg.setText(des or "")
        self.pm_mobile.setText(mob or "")
        self.pm_email.setText(em or "")
        self.project_name.setText(pname or "")
        self.project_loc.setText(ploc or "")
        self.budget.setValue(float(bud or 0))
        self.duration.setText(dur or "")
        self.needed.setValue(int(need or 0))
        self.qual.setText(qual or "")
        self.exp.setText(exp or "")
        self.branch.setText(br or "")
        self.expert.setText(expt or "")
        self.hours.setValue(float(hrs or 0))
        self.days.setValue(float(dys or 0))
        self.accom.setText(accom or "")
        self.food.setText(food or "")
        self.travel.setText(trav or "")
        self.other.setPlainText(other or "")
        try:
            if idate:
                d = QDate.fromString(iso_to_ddmmyyyy(idate), "dd-MM-yyyy")
                if d.isValid():
                    self.date.setDate(d)
        except Exception:
            pass
        try:
            hh, mm = (itime or "09:00")[:5].split(":")
            self.time.setTime(QTime(int(hh), int(mm)))
        except Exception:
            pass
        idx = self.slab.findData(slab_id)
        if idx >= 0:
            self.slab.setCurrentIndex(idx)
        self.margin_pct.setValue(float(mpct or 0))

        # load existing persons
        cur.execute(
            """
            SELECT c.id,
                   TRIM(COALESCE(c.first_name,'')||' '||COALESCE(c.middle_name,'')||' '||COALESCE(c.last_name,'')) as nm,
                   ic.salary, ic.margin_pct, ic.margin_value
            FROM inquiry_candidates ic
            JOIN candidates c ON c.id = ic.candidate_id
            WHERE ic.inquiry_id=?
            """,
            (self.inquiry_id,),
        )
        people = cur.fetchall()
        con.close()

        self.tbl.setRowCount(0)
        for cid, nm, sal, mpct_row, mval in people:
            r = self.tbl.rowCount()
            self.tbl.insertRow(r)
            self.tbl.setItem(r, 0, QTableWidgetItem(nm or ""))
            self.tbl.setItem(r, 1, QTableWidgetItem(f"{float(sal or 0):.2f}"))
            self.tbl.setItem(r, 2, QTableWidgetItem("" if mpct_row is None else f"{float(mpct_row):.2f}"))
            self.tbl.setItem(r, 3, QTableWidgetItem(f"{float(mval or 0):.2f}"))
            tot = float(sal or 0) + float(mval or 0)
            self.tbl.setItem(r, 4, QTableWidgetItem(f"{tot:.2f}"))
            it = QTableWidgetItem(str(cid))
            it.setData(Qt.UserRole, cid)
            self.tbl.setItem(r, 5, it)

    # ---------- actions ----------

    def check_eligibility(self):
        """
        Find eligible candidates by free-text (qualification / certificates / discipline /
        location / mobile / email / name / experience). 'Experience' prefers passout_year.
        """
        q_line = getattr(self, "q", None)
        qtext = (q_line.text() if q_line else "").strip().lower()

        # Clear any previous results list/table if present
        if hasattr(self, "tbl_eligible"):
            try:
                self.tbl_eligible.setRowCount(0)
            except Exception:
                pass

        if not qtext:
            lbl = getattr(self, "lbl_eligible", None)
            if lbl:
                lbl.setText("Type qualification / discipline / location / experience…")
            return

        con = connect()
        cur = con.cursor()

        # discover columns
        cur.execute("PRAGMA table_info(candidates)")
        cols = {r[1] for r in cur.fetchall()}

        # build experience expression (prefer passout_year)
        if "passout_year" in cols:
            exp_expr = (
                "CASE WHEN c.passout_year IS NOT NULL AND c.passout_year <> '' "
                "THEN CAST(CAST(strftime('%Y','now') AS INTEGER) - CAST(c.passout_year AS INTEGER) AS TEXT) "
                "ELSE NULL END"
            )
        elif "experience" in cols:
            exp_expr = "c.experience"
        else:
            exp_expr = (
                "(SELECT field_value FROM custom_fields "
                " WHERE candidate_id=c.id "
                "   AND LOWER(field_label) IN ('experience','total experience','years of experience') "
                " LIMIT 1)"
            )

        nm_expr = (
            "TRIM(COALESCE(c.first_name,'') || ' ' || COALESCE(c.middle_name,'') || ' ' || COALESCE(c.last_name,''))"
        )

        like = f"%{qtext}%"
        sql = (
            "SELECT c.id, "
            f" {nm_expr} AS full_name, "
            " c.mobile, c.email, c.qualification, c.certificates, c.discipline, c.location, "
            f" {exp_expr} AS exp_text, c.passout_year "
            "FROM candidates c "
            "WHERE "
            f"  LOWER(COALESCE({nm_expr},'')) LIKE ? OR "
            "  LOWER(COALESCE(c.mobile,'')) LIKE ? OR "
            "  LOWER(COALESCE(c.email,'')) LIKE ? OR "
            "  LOWER(COALESCE(c.qualification,'')) LIKE ? OR "
            "  LOWER(COALESCE(c.certificates,'')) LIKE ? OR "
            "  LOWER(COALESCE(c.discipline,'')) LIKE ? OR "
            "  LOWER(COALESCE(c.location,'')) LIKE ? OR "
            f"  LOWER(COALESCE({exp_expr},'')) LIKE ? "
            "ORDER BY full_name COLLATE NOCASE"
        )
        args = (like, like, like, like, like, like, like, like)

        cur.execute(sql, args)
        rows = cur.fetchall()
        con.close()

        lbl = getattr(self, "lbl_eligible", None)
        if lbl:
            lbl.setText(f"Eligible candidates: {len(rows)}")

        if hasattr(self, "tbl_eligible"):
            try:
                self.tbl_eligible.setRowCount(0)
                for r_i, r in enumerate(rows):
                    self.tbl_eligible.insertRow(r_i)
                    self.tbl_eligible.setItem(r_i, 0, QTableWidgetItem(r[1] or ""))           # Name
                    self.tbl_eligible.setItem(r_i, 1, QTableWidgetItem(r[6] or ""))           # Discipline
                    self.tbl_eligible.setItem(r_i, 2, QTableWidgetItem(r[8] or ""))           # Exp text
                    self.tbl_eligible.setItem(r_i, 3, QTableWidgetItem(str(r[9] or "")))      # Passout Year
            except Exception:
                pass

    def add_candidate(self):
        dlg = CandidatePicker(self)
        if dlg.exec_() != QDialog.Accepted:
            return
        sel = dlg.selected()
        if not sel:
            return
        cid, name = sel
        ok, salary = QInputDialog.getDouble(
            self, "Salary", f"Enter base salary for {name}:", 0.0, 0, 1e12, 2
        )
        if not ok:
            return
        mp = self.margin_pct.value() or 0.0
        mv = (salary * mp) / 100.0
        total = salary + mv
        r = self.tbl.rowCount()
        self.tbl.insertRow(r)
        self.tbl.setItem(r, 0, QTableWidgetItem(name))
        self.tbl.setItem(r, 1, QTableWidgetItem(f"{salary:.2f}"))
        self.tbl.setItem(r, 2, QTableWidgetItem("" if mp == 0 else f"{mp:.2f}"))
        self.tbl.setItem(r, 3, QTableWidgetItem(f"{mv:.2f}"))
        self.tbl.setItem(r, 4, QTableWidgetItem(f"{total:.2f}"))
        it = QTableWidgetItem(str(cid))
        it.setData(Qt.UserRole, cid)
        self.tbl.setItem(r, 5, it)

    def remove_row(self):
        r = self.tbl.currentRow()
        if r >= 0:
            self.tbl.removeRow(r)

    def apply_slab(self):
        """When slab or header margin% changes, recalc each row (rows can override)."""
        mp = self._current_slab_percent()
        if mp is None:
            mp = 0.0
        header_override = self.margin_pct.value() or mp
        for r in range(self.tbl.rowCount()):
            try:
                sal = float(self.tbl.item(r, 1).text() or 0)
            except Exception:
                sal = 0.0
            # if row has its own %, use it; otherwise inherit header
            try:
                row_pct_text = self.tbl.item(r, 2).text().strip()
                rp = float(row_pct_text) if row_pct_text else header_override
            except Exception:
                rp = header_override
            mv = sal * rp / 100.0
            self.tbl.setItem(r, 3, QTableWidgetItem(f"{mv:.2f}"))
            self.tbl.setItem(r, 4, QTableWidgetItem(f"{sal + mv:.2f}"))

    def _current_slab_percent(self):
        sid = self.slab.currentData()
        if sid is None or sid == -1:
            return None
        for (idv, _nm, pct) in getattr(self, "_slabs", []):
            if idv == sid:
                return float(pct or 0)
        return None

    def save(self):
        # collect header
        _, iso_date = to_ddmmyyyy_iso(self.date)
        hhmm = self.time.time().toString("HH:mm")

        client_id = self.client.currentData()
        mpct = self.margin_pct.value() or (self._current_slab_percent() or 0.0)
        ref = self.ref.text().strip()

        con = connect()
        cur = con.cursor()
        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")

        if self.inquiry_id:
            cur.execute(
                """UPDATE inquiries SET
                      ref_no=?, client_id=?, pm_name=?, pm_designation=?, pm_mobile=?, pm_email=?,
                      project_name=?, project_location=?, budget=?, project_duration=?, engineers_needed=?,
                      qualification_required=?, experience_required=?, branch=?, expertise=?,
                      hours_per_day=?, days_per_week=?, accommodation=?, fooding=?, travelling=?, other_instructions=?,
                      inquiry_date=?, inquiry_time=?, slab_id=?, margin_pct=?, updated_on=?
                   WHERE id=?""",
                (
                    ref,
                    client_id,
                    self.pm_name.text(),
                    self.pm_desg.text(),
                    self.pm_mobile.text(),
                    self.pm_email.text(),
                    self.project_name.text(),
                    self.project_loc.text(),
                    float(self.budget.value()),
                    self.duration.text(),
                    int(self.needed.value()),
                    self.qual.text(),
                    self.exp.text(),
                    self.branch.text(),
                    self.expert.text(),
                    float(self.hours.value()),
                    float(self.days.value()),
                    self.accom.text(),
                    self.food.text(),
                    self.travel.text(),
                    self.other.toPlainText(),
                    iso_date,
                    hhmm,
                    self.slab.currentData(),
                    float(mpct),
                    now,
                    self.inquiry_id,
                ),
            )
            inq_id = self.inquiry_id
            # replace people
            cur.execute("DELETE FROM inquiry_candidates WHERE inquiry_id=?", (inq_id,))
        else:
            cur.execute(
                """INSERT INTO inquiries
                    (ref_no, client_id, pm_name, pm_designation, pm_mobile, pm_email,
                     project_name, project_location, budget, project_duration, engineers_needed,
                     qualification_required, experience_required, branch, expertise,
                     hours_per_day, days_per_week, accommodation, fooding, travelling, other_instructions,
                     inquiry_date, inquiry_time, status, revision, slab_id, margin_pct, created_on, updated_on)
                 VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    ref,
                    client_id,
                    self.pm_name.text(),
                    self.pm_desg.text(),
                    self.pm_mobile.text(),
                    self.pm_email.text(),
                    self.project_name.text(),
                    self.project_loc.text(),
                    float(self.budget.value()),
                    self.duration.text(),
                    int(self.needed.value()),
                    self.qual.text(),
                    self.exp.text(),
                    self.branch.text(),
                    self.expert.text(),
                    float(self.hours.value()),
                    float(self.days.value()),
                    self.accom.text(),
                    self.food.text(),
                    self.travel.text(),
                    self.other.toPlainText(),
                    iso_date,
                    hhmm,
                    "New",
                    0,
                    self.slab.currentData(),
                    float(mpct),
                    now,
                    now,
                ),
            )
            inq_id = cur.lastrowid

        # people
        total_basic = 0.0
        total_margin = 0.0
        for r in range(self.tbl.rowCount()):
            cid = int(self.tbl.item(r, 5).data(Qt.UserRole))
            sal = float(self.tbl.item(r, 1).text() or 0)
            # allow row-level override; blank means header
            txt = (self.tbl.item(r, 2).text() or "").strip()
            row_pct = float(txt) if txt else None
            mv = float(self.tbl.item(r, 3).text() or 0)
            cur.execute(
                """INSERT INTO inquiry_candidates(inquiry_id, candidate_id, salary, margin_pct, margin_value)
                   VALUES(?,?,?,?,?)""",
                (inq_id, cid, sal, row_pct, mv),
            )
            total_basic += sal
            total_margin += mv

        # totals (add tax here later if you want)
        tax_pct = 0.0
        tax_val = (total_basic + total_margin) * tax_pct / 100.0
        grand = total_basic + total_margin + tax_val

        cur.execute(
            """UPDATE inquiries
               SET total_basic=?, total_margin_value=?, tax_pct=?, tax_value=?, grand_total=?
               WHERE id=?""",
            (total_basic, total_margin, tax_pct, tax_val, grand, inq_id),
        )

        con.commit()
        con.close()
        self.accept()

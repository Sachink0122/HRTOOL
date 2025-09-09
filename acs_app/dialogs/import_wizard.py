# dialogs/import_wizard.py
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QFormLayout, QLabel, QPushButton,
    QFileDialog, QComboBox, QCheckBox, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QGroupBox
)
from PyQt5.QtCore import Qt
from ..utils.paths_db import connect
from ..utils.dates import ddmmyyyy_to_iso
import os, csv

TRY_XLSX = True
try:
    from openpyxl import load_workbook  # supports .xlsx/.xlsm
except Exception:
    TRY_XLSX = False

DB_FIELDS = [
    ("first_name", "First Name"),
    ("middle_name", "Middle Name"),
    ("last_name", "Last Name"),
    ("mobile", "Mobile"),
    ("email", "Email"),
    ("dob", "DOB (DD-MM-YYYY)"),
    ("gender", "Gender"),
    ("qualification", "Qualification"),
    ("certificates", "Certificates"),
    ("discipline", "Discipline (Mechanical/Electrical/Civil)"),
    ("location", "Location/City"),
    ("ndt_expiry", "NDT Expiry (DD-MM-YYYY)")  # stored in custom_fields
]

GUESS = {
    "first_name": ["first", "first name", "fname", "given name"],
    "middle_name": ["middle", "mname", "middle name"],
    "last_name": ["last", "surname", "lname", "family name"],
    "mobile": ["mobile", "phone", "cell", "contact no", "contact"],
    "email": ["email", "mail", "e-mail"],
    "dob": ["dob", "birth", "birth date", "date of birth"],
    "gender": ["gender", "sex"],
    "qualification": ["qualification", "edu", "education", "degree"],
    "certificates": ["certificate", "certificates", "certs"],
    "discipline": ["discipline", "trade", "dept", "department"],
    "location": ["location", "city", "place", "town"],
    "ndt_expiry": ["ndt", "ndt expiry", "expiry", "exp date"]
}

def _norm(s: str) -> str:
    return (s or "").strip().lower().replace("_", " ")

class ImportWizard(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Import from Excel / CSV")
        self.resize(980, 640)
        self.path = None
        self.headers = []
        self.rows = []

        v = QVBoxLayout(self)

        # file chooser
        top = QHBoxLayout()
        self.lbl_path = QLabel("No file selected")
        btn_browse = QPushButton("Browse…")
        btn_browse.clicked.connect(self.browse_file)
        top.addWidget(self.lbl_path); top.addStretch(1); top.addWidget(btn_browse)
        v.addLayout(top)

        # mapping box
        gb = QGroupBox("Map columns → Fields")
        form = QFormLayout(gb)
        self.cmb_map = {}
        self.chk_update = QCheckBox("Update existing candidates if found (by mobile/email/name&DOB)")
        for key, label in DB_FIELDS:
            cmb = QComboBox(); cmb.setMinimumWidth(260); cmb.addItem("(not mapped)", -1)
            self.cmb_map[key] = cmb
            form.addRow(label + ":", cmb)
        form.addRow("", self.chk_update)
        v.addWidget(gb)

        # preview table
        self.tbl = QTableWidget()
        self.tbl.setAlternatingRowColors(True)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        v.addWidget(self.tbl, 1)

        # actions
        bottom = QHBoxLayout()
        self.btn_validate = QPushButton("Validate")
        self.btn_import = QPushButton("Import"); self.btn_import.setEnabled(False)
        self.btn_validate.clicked.connect(self.validate_data)
        self.btn_import.clicked.connect(self.do_import)
        bottom.addStretch(1); bottom.addWidget(self.btn_validate); bottom.addWidget(self.btn_import)
        v.addLayout(bottom)

    # -------- file load --------
    def browse_file(self):
        filt = "Excel/CSV (*.xlsx *.xlsm *.csv)"
        path, _ = QFileDialog.getOpenFileName(self, "Select file", "", filt)
        if not path: return
        self.path = path; self.lbl_path.setText(path)
        ext = os.path.splitext(path)[1].lower()
        try:
            if ext in [".xlsx", ".xlsm"] and TRY_XLSX:
                self._load_xlsx(path)
            elif ext == ".csv":
                self._load_csv(path)
            else:
                raise RuntimeError("Unsupported file type. Use .xlsx, .xlsm, or .csv")
        except Exception as e:
            QMessageBox.information(self, "Import", f"Failed to read file: {e}")
            return

        # populate mapping combos
        for cmb in self.cmb_map.values():
            # keep the first "(not mapped)" option
            cmb.clear(); cmb.addItem("(not mapped)", -1)
            for i, h in enumerate(self.headers):
                cmb.addItem(h or f"Column {i+1}", i)

        # auto-guess
        for key in self.cmb_map:
            want = GUESS.get(key, [])
            best = -1
            for i, h in enumerate(self.headers):
                hh = _norm(h)
                if hh in want or any(w in hh for w in want):
                    best = i; break
            if best != -1:
                self.cmb_map[key].setCurrentIndex(best + 1)

        # preview table
        self.tbl.clear()
        self.tbl.setColumnCount(len(self.headers))
        self.tbl.setHorizontalHeaderLabels(self.headers)
        self.tbl.setRowCount(0)
        for r in self.rows[:400]:
            rr = self.tbl.rowCount(); self.tbl.insertRow(rr)
            for c, val in enumerate(r):
                self.tbl.setItem(rr, c, QTableWidgetItem(val))
        self.tbl.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)

    def _load_xlsx(self, path):
        wb = load_workbook(path, read_only=True, data_only=True)
        ws = wb.active
        # headers
        for row in ws.iter_rows(min_row=1, max_row=1, values_only=True):
            self.headers = [("" if c is None else str(c)).strip() for c in row]
        # rows
        self.rows = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            self.rows.append([("" if c is None else str(c)).strip() for c in row])
            if len(self.rows) >= 5000: break
        wb.close()

    def _load_csv(self, path):
        self.rows = []
        with open(path, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            all_rows = list(reader)
        if not all_rows:
            raise RuntimeError("Empty CSV")
        self.headers = [c.strip() for c in all_rows[0]]
        for r in all_rows[1:]:
            self.rows.append([(c or "").strip() for c in r])

    # -------- validate & import --------
    def validate_data(self):
        if not self.path or not self.headers:
            QMessageBox.information(self, "Import", "Select a file first."); return
        need = ["first_name", "last_name"]
        for key in need:
            idx = self.cmb_map[key].currentData()
            if idx is None or int(idx) < 0:
                QMessageBox.information(self, "Import", "Map at least First Name and Last Name.")
                return
        self.btn_import.setEnabled(True)
        QMessageBox.information(self, "Import", "Looks good. Click Import to proceed.")

    def _get(self, row, key):
        idx = self.cmb_map[key].currentData()
        if idx is None or int(idx) < 0: return ""
        try:
            return row[int(idx)] if int(idx) < len(row) else ""
        except Exception:
            return ""

    def do_import(self):
        if not self.btn_import.isEnabled(): return
        upd = self.chk_update.isChecked()
        conn = connect(); cur = conn.cursor()
        inserted = updated = skipped = errors = 0

        for row in self.rows:
            first = self._get(row, "first_name").strip()
            middle = self._get(row, "middle_name").strip()
            last  = self._get(row, "last_name").strip()
            email = self._get(row, "email").strip().lower()
            mobile= self._get(row, "mobile").strip()
            dob_ui= self._get(row, "dob").strip()
            gender= self._get(row, "gender").strip()
            qual  = self._get(row, "qualification").strip()
            certs = self._get(row, "certificates").strip()
            disc  = self._get(row, "discipline").strip().capitalize()
            loc   = self._get(row, "location").strip()
            ndt   = self._get(row, "ndt_expiry").strip()

            if not first and not last:
                skipped += 1; continue

            # DOB normalize
            dob_iso = None
            if dob_ui:
                try:
                    dob_iso = ddmmyyyy_to_iso(dob_ui)
                except Exception:
                    dob_iso = None  # keep empty if parse fails

            # look for existing
            cur.execute("""
                SELECT id FROM candidates WHERE
                (LOWER(COALESCE(email,'')) = LOWER(?) AND email <> '')
                OR (COALESCE(mobile,'') = ? AND mobile <> '')
                OR (
                    LOWER(COALESCE(first_name,'')) = LOWER(?)
                    AND LOWER(COALESCE(last_name,'')) = LOWER(?)
                    AND COALESCE(dob,'') = COALESCE(?, '')
                )
            """, (email, mobile, first, last, dob_iso))
            ex = cur.fetchone()

            full_name = f"{first} {middle} {last}".replace("  "," ").strip()

            try:
                cur.execute("BEGIN")
                if ex:
                    cid = ex[0]
                    if upd:
                        cur.execute("""
                            UPDATE candidates SET first_name=?, middle_name=?, last_name=?, name=?,
                                location=?, dob=?, email=?, mobile=?, gender=?, qualification=?, certificates=?, discipline=?
                            WHERE id=?
                        """, (first, middle, last, full_name, loc, dob_iso, email, mobile, gender, qual, certs, disc, cid))
                        updated += 1
                    else:
                        skipped += 1
                else:
                    cur.execute("""
                        INSERT INTO candidates(first_name,middle_name,last_name,name,location,dob,email,mobile,gender,qualification,certificates,discipline)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
                    """, (first, middle, last, full_name, loc, dob_iso, email, mobile, gender, qual, certs, disc))
                    cid = cur.lastrowid
                    inserted += 1

                # NDT expiry -> custom_fields upsert
                if ndt:
                    try:
                        ndt_iso = ddmmyyyy_to_iso(ndt)
                        cur.execute("""
                            INSERT INTO custom_fields(candidate_id, field_label, field_value)
                            VALUES (?, 'NDT Expiry Date', ?)
                            ON CONFLICT(candidate_id, field_label)
                            DO UPDATE SET field_value=excluded.field_value
                        """, (cid, ndt_iso))
                    except Exception:
                        pass
                cur.execute("COMMIT")
            except Exception:
                cur.execute("ROLLBACK"); errors += 1

        conn.commit(); conn.close()
        QMessageBox.information(self, "Import Summary",
            f"Inserted: {inserted}\nUpdated: {updated}\nSkipped: {skipped}\nErrors: {errors}")
        self.accept()

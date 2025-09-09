# acs_app/dialogs/candidate_form.py
from datetime import datetime
from PyQt5.QtCore import Qt, QDate
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QGroupBox, QLineEdit, QComboBox,
    QDateEdit, QDialogButtonBox, QSpinBox, QMessageBox
)
from ..utils.paths_db import connect
from ..utils.dates import iso_to_ddmmyyyy

GENDERS = ["", "Male", "Female", "Other"]
DISCIPLINES = ["", "Mechanical", "Electrical", "Civil"]

def ddmmyyyy_to_iso(s: str) -> str:
    s = (s or "").strip()
    try:
        d = datetime.strptime(s, "%d-%m-%Y")
        return d.strftime("%Y-%m-%d")
    except Exception:
        return ""

class CandidateDialog(QDialog):
    def __init__(self, parent=None, candidate_id=None):
        super().__init__(parent)
        self.candidate_id = candidate_id
        self.setWindowTitle("Candidate")
        self.resize(720, 620)

        root = QVBoxLayout(self)

        box = QGroupBox("Basic Info")
        root.addWidget(box)
        f = QFormLayout(box)

        # Names
        self.first = QLineEdit()
        self.middle = QLineEdit()
        self.last = QLineEdit()

        # Contacts
        self.mobile = QLineEdit()
        self.email = QLineEdit()

        # Dates / gender
        self.dob = QDateEdit(calendarPopup=True)
        self.dob.setDisplayFormat("dd-MM-yyyy")
        self.gender = QComboBox(); self.gender.addItems(GENDERS)

        # Education
        self.qualification = QLineEdit()
        self.certificates = QLineEdit()
        self.discipline = QComboBox(); self.discipline.addItems(DISCIPLINES)

        # Location
        self.location = QLineEdit()

        # NEW — Passout Year
        self.passout_year = QSpinBox()
        self.passout_year.setRange(1970, datetime.now().year + 1)
        self.passout_year.setSpecialValueText("(not set)")
        self.passout_year.setValue(self.passout_year.minimum())  # default = not set

        f.addRow("First Name:", self.first)
        f.addRow("Middle Name:", self.middle)
        f.addRow("Last Name:", self.last)
        f.addRow("Mobile:", self.mobile)
        f.addRow("Email:", self.email)
        f.addRow("DOB:", self.dob)
        f.addRow("Gender:", self.gender)
        f.addRow("Qualification:", self.qualification)
        f.addRow("Certificates:", self.certificates)
        f.addRow("Discipline:", self.discipline)
        f.addRow("Location:", self.location)
        f.addRow("Passout Year:", self.passout_year)  # <-- visible on both New & Edit

        # Buttons
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.save)
        bb.rejected.connect(self.reject)
        root.addWidget(bb)

        if self.candidate_id:
            self._load()

    def _load(self):
        con = connect(); cur = con.cursor()
        cur.execute("""
            SELECT first_name, middle_name, last_name, mobile, email, dob, gender,
                   qualification, certificates, discipline, location, passout_year
            FROM candidates WHERE id=?
        """, (self.candidate_id,))
        r = cur.fetchone(); con.close()
        if not r:
            return
        (fn, mn, ln, mob, em, dob, gen, qual, cert, disc, loc, pyear) = r
        self.first.setText(fn or "")
        self.middle.setText(mn or "")
        self.last.setText(ln or "")
        self.mobile.setText(mob or "")
        self.email.setText(em or "")
        try:
            if dob:
                d = QDate.fromString(iso_to_ddmmyyyy(dob), "dd-MM-yyyy")
                if d.isValid(): self.dob.setDate(d)
        except Exception:
            pass
        gi = self.gender.findText(gen or "", Qt.MatchFixedString)
        if gi >= 0: self.gender.setCurrentIndex(gi)
        self.qualification.setText(qual or "")
        self.certificates.setText(cert or "")
        di = self.discipline.findText(disc or "", Qt.MatchFixedString)
        if di >= 0: self.discipline.setCurrentIndex(di)
        self.location.setText(loc or "")
        try:
            if pyear and str(pyear).strip():
                self.passout_year.setValue(int(pyear))
        except Exception:
            pass

    def save(self):
        fn = self.first.text().strip()
        if not fn:
            QMessageBox.warning(self, "Required", "First name is required.")
            return

        iso_dob = self.dob.date().toString("yyyy-MM-dd")
        gender = self.gender.currentText()
        disc = self.discipline.currentText()
        pyear_val = self.passout_year.value()
        pyear = None if pyear_val == self.passout_year.minimum() else pyear_val

        con = connect(); cur = con.cursor()
        if self.candidate_id:
            cur.execute("""
                UPDATE candidates SET
                    first_name=?, middle_name=?, last_name=?, mobile=?, email=?, dob=?, gender=?,
                    qualification=?, certificates=?, discipline=?, location=?, passout_year=?
                WHERE id=?
            """, (fn, self.middle.text().strip(), self.last.text().strip(),
                  self.mobile.text().strip(), self.email.text().strip(),
                  iso_dob, gender, self.qualification.text().strip(),
                  self.certificates.text().strip(), disc, self.location.text().strip(),
                  pyear, self.candidate_id))
        else:
            cur.execute("""
                INSERT INTO candidates
                    (first_name, middle_name, last_name, mobile, email, dob, gender,
                     qualification, certificates, discipline, location, passout_year)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
            """, (fn, self.middle.text().strip(), self.last.text().strip(),
                  self.mobile.text().strip(), self.email.text().strip(),
                  iso_dob, gender, self.qualification.text().strip(),
                  self.certificates.text().strip(), disc, self.location.text().strip(),
                  pyear))
        con.commit(); con.close()
        self.accept()

# acs_app/pages/masters_page.py
import os, shutil, csv
from datetime import datetime
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTabWidget, QGroupBox, QFormLayout,
    QLineEdit, QTextEdit, QPushButton, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QFileDialog, QDialog, QCheckBox, QDoubleSpinBox,
    QLabel
)
from PyQt5.QtCore import Qt
from ..utils.paths_db import connect, DOCS_DIR
from ..utils.style import style_table

# ensure questionnaires folder (works even if paths_db didn't define a constant)
QUESTIONNAIRE_DIR = os.path.join(DOCS_DIR, "questionnaires")
os.makedirs(QUESTIONNAIRE_DIR, exist_ok=True)

# ---------- Helpers ----------
def _yesno(x): return "Yes" if (x or 0) else "No"

def _export_table(tbl, default_name):
    path, _ = QFileDialog.getSaveFileName(tbl, "Export", default_name, "CSV (*.csv)")
    if not path: return
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        headers = [tbl.horizontalHeaderItem(c).text() for c in range(tbl.columnCount())]
        w.writerow(headers)
        for r in range(tbl.rowCount()):
            row = []
            for c in range(tbl.columnCount()):
                it = tbl.item(r, c)
                row.append(it.text() if it else "")
            w.writerow(row)
    QMessageBox.information(tbl, "Export", f"Saved: {path}")

# ---------- Dialogs ----------
class ClientDialog(QDialog):
    def __init__(self, parent=None, cid=None):
        super().__init__(parent); self.cid = cid
        self.setWindowTitle("Client"); self.resize(520, 480)
        v = QVBoxLayout(self)
        box = QGroupBox("Client Details"); v.addWidget(box)
        f = QFormLayout(box)

        self.name = QLineEdit(); self.name.setPlaceholderText("Company / Client Name *")
        self.person = QLineEdit(); self.person.setPlaceholderText("Contact Person")
        self.mobile = QLineEdit(); self.email = QLineEdit()
        self.address = QTextEdit(); self.city = QLineEdit(); self.gst = QLineEdit()
        self.notes = QTextEdit(); self.active = QCheckBox("Active"); self.active.setChecked(True)

        f.addRow("Name:", self.name); f.addRow("Contact Person:", self.person)
        f.addRow("Mobile:", self.mobile); f.addRow("Email:", self.email)
        f.addRow("Address:", self.address); f.addRow("City:", self.city); f.addRow("GST:", self.gst)
        f.addRow("Notes:", self.notes); f.addRow("", self.active)

        hb = QHBoxLayout(); bsave = QPushButton("Save"); bclose = QPushButton("Close")
        bsave.clicked.connect(self.save); bclose.clicked.connect(self.accept)
        hb.addStretch(1); hb.addWidget(bsave); hb.addWidget(bclose); v.addLayout(hb)

        if cid: self._load()

    def _load(self):
        con = connect(); cur = con.cursor()
        cur.execute("""SELECT name,contact_person,mobile,email,address,city,gst,notes,active
                       FROM clients WHERE id=?""", (self.cid,))
        r = cur.fetchone(); con.close()
        if not r: return
        self.name.setText(r[0] or ""); self.person.setText(r[1] or "")
        self.mobile.setText(r[2] or ""); self.email.setText(r[3] or "")
        self.address.setPlainText(r[4] or ""); self.city.setText(r[5] or "")
        self.gst.setText(r[6] or ""); self.notes.setPlainText(r[7] or "")
        self.active.setChecked(bool(r[8]))

    def save(self):
        nm = (self.name.text() or "").strip()
        if not nm:
            QMessageBox.information(self, "Client", "Name is required."); return
        con = connect(); cur = con.cursor()
        if self.cid:
            cur.execute("""UPDATE clients SET name=?, contact_person=?, mobile=?, email=?, address=?,
                           city=?, gst=?, notes=?, active=? WHERE id=?""",
                        (nm, self.person.text(), self.mobile.text(), self.email.text(),
                         self.address.toPlainText(), self.city.text(), self.gst.text(),
                         self.notes.toPlainText(), 1 if self.active.isChecked() else 0, self.cid))
        else:
            cur.execute("""INSERT INTO clients(name, contact_person, mobile, email, address, city, gst, notes, active)
                           VALUES(?,?,?,?,?,?,?,?,?)""",
                        (nm, self.person.text(), self.mobile.text(), self.email.text(),
                         self.address.toPlainText(), self.city.text(), self.gst.text(),
                         self.notes.toPlainText(), 1 if self.active.isChecked() else 0))
            self.cid = cur.lastrowid
        con.commit(); con.close()
        QMessageBox.information(self, "Saved", "Client saved."); self.accept()

class SlabDialog(QDialog):
    def __init__(self, parent=None, sid=None):
        super().__init__(parent); self.sid = sid
        self.setWindowTitle("Percentage Slab"); self.resize(420, 260)
        v = QVBoxLayout(self)
        box = QGroupBox("Details"); v.addWidget(box)
        f = QFormLayout(box)
        self.name = QLineEdit(); self.name.setPlaceholderText("Slab Name *")
        self.percent = QDoubleSpinBox(); self.percent.setRange(0.0, 10000.0); self.percent.setDecimals(2); self.percent.setValue(0.0)
        self.notes = QTextEdit(); self.active = QCheckBox("Active"); self.active.setChecked(True)
        f.addRow("Name:", self.name); f.addRow("Percent (%):", self.percent); f.addRow("Notes:", self.notes); f.addRow("", self.active)
        hb = QHBoxLayout(); bsave = QPushButton("Save"); bclose = QPushButton("Close")
        bsave.clicked.connect(self.save); bclose.clicked.connect(self.accept)
        hb.addStretch(1); hb.addWidget(bsave); hb.addWidget(bclose); v.addLayout(hb)
        if sid: self._load()

    def _load(self):
        con = connect(); cur = con.cursor()
        cur.execute("SELECT name, percent, notes, active FROM percentage_slabs WHERE id=?", (self.sid,))
        r = cur.fetchone(); con.close()
        if not r: return
        self.name.setText(r[0] or ""); self.percent.setValue(float(r[1] or 0)); self.notes.setPlainText(r[2] or ""); self.active.setChecked(bool(r[3]))

    def save(self):
        nm = (self.name.text() or "").strip()
        if not nm:
            QMessageBox.information(self, "Slab", "Name is required."); return
        con = connect(); cur = con.cursor()
        if self.sid:
            cur.execute("""UPDATE percentage_slabs SET name=?, percent=?, notes=?, active=? WHERE id=?""",
                        (nm, float(self.percent.value()), self.notes.toPlainText(), 1 if self.active.isChecked() else 0, self.sid))
        else:
            cur.execute("""INSERT INTO percentage_slabs(name, percent, notes, active)
                           VALUES(?,?,?,?)""",
                        (nm, float(self.percent.value()), self.notes.toPlainText(), 1 if self.active.isChecked() else 0))
            self.sid = cur.lastrowid
        con.commit(); con.close()
        QMessageBox.information(self, "Saved", "Slab saved."); self.accept()

class CommodityDialog(QDialog):
    def __init__(self, parent=None, cmid=None):
        super().__init__(parent); self.cmid = cmid
        self.setWindowTitle("Commodity"); self.resize(420, 240)
        v = QVBoxLayout(self)
        box = QGroupBox("Details"); v.addWidget(box)
        f = QFormLayout(box)
        self.name = QLineEdit(); self.name.setPlaceholderText("Commodity Name *")
        self.desc = QTextEdit()
        self.active = QCheckBox("Active"); self.active.setChecked(True)
        f.addRow("Name:", self.name); f.addRow("Description:", self.desc); f.addRow("", self.active)
        hb = QHBoxLayout(); bsave = QPushButton("Save"); bclose = QPushButton("Close")
        bsave.clicked.connect(self.save); bclose.clicked.connect(self.accept)
        hb.addStretch(1); hb.addWidget(bsave); hb.addWidget(bclose); v.addLayout(hb)
        if cmid: self._load()

    def _load(self):
        con = connect(); cur = con.cursor()
        cur.execute("SELECT name, description, active FROM commodities WHERE id=?", (self.cmid,))
        r = cur.fetchone(); con.close()
        if not r: return
        self.name.setText(r[0] or ""); self.desc.setPlainText(r[1] or ""); self.active.setChecked(bool(r[2]))

    def save(self):
        nm = (self.name.text() or "").strip()
        if not nm:
            QMessageBox.information(self, "Commodity", "Name is required."); return
        con = connect(); cur = con.cursor()
        if self.cmid:
            cur.execute("""UPDATE commodities SET name=?, description=?, active=? WHERE id=?""",
                        (nm, self.desc.toPlainText(), 1 if self.active.isChecked() else 0, self.cmid))
        else:
            cur.execute("""INSERT INTO commodities(name, description, active)
                           VALUES(?,?,?)""", (nm, self.desc.toPlainText(), 1 if self.active.isChecked() else 0))
            self.cmid = cur.lastrowid
        con.commit(); con.close()
        QMessageBox.information(self, "Saved", "Commodity saved."); self.accept()

class QuestionnaireDialog(QDialog):
    def __init__(self, parent=None, qid=None):
        super().__init__(parent); self.qid = qid; self.chosen_path = None
        self.setWindowTitle("Questionnaire"); self.resize(520, 240)
        v = QVBoxLayout(self)
        box = QGroupBox("Questionnaire"); v.addWidget(box)
        f = QFormLayout(box)
        self.title = QLineEdit(); self.title.setPlaceholderText("Title / Tag *")
        self.file_lbl = QLabel("(no file selected)")
        bfile = QPushButton("Choose File…"); bfile.clicked.connect(self.choose)
        hb = QHBoxLayout(); hb.addWidget(self.file_lbl, 1); hb.addWidget(bfile)
        f.addRow("Title:", self.title); f.addRow("File:", hb)
        hb2 = QHBoxLayout(); bsave = QPushButton("Save"); bclose = QPushButton("Close")
        bsave.clicked.connect(self.save); bclose.clicked.connect(self.accept)
        hb2.addStretch(1); hb2.addWidget(bsave); hb2.addWidget(bclose); v.addLayout(hb2)
        if qid: self._load()

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select file", "", "All Files (*.*)")
        if not path: return
        self.chosen_path = path; self.file_lbl.setText(os.path.basename(path))

    def _load(self):
        con = connect(); cur = con.cursor()
        cur.execute("SELECT title, stored_filename, original_filename FROM questionnaires WHERE id=?", (self.qid,))
        r = cur.fetchone(); con.close()
        if not r: return
        self.title.setText(r[0] or "")
        self.file_lbl.setText(r[2] or r[1])

    def save(self):
        title = (self.title.text() or "").strip()
        if not title:
            QMessageBox.information(self, "Questionnaire", "Title is required."); return

        con = connect(); cur = con.cursor()
        if self.qid:  # update (optional new file)
            if self.chosen_path:
                sf = datetime.now().strftime("%Y%m%d_%H%M%S_%f") + "_" + os.path.basename(self.chosen_path)
                dst = os.path.join(QUESTIONNAIRE_DIR, sf)
                shutil.copy2(self.chosen_path, dst)
                size = os.path.getsize(dst)
                cur.execute("""UPDATE questionnaires 
                               SET title=?, stored_filename=?, original_filename=?, file_size=?, uploaded_on=?
                               WHERE id=?""",
                            (title, sf, os.path.basename(self.chosen_path), size, datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S"), self.qid))
            else:
                cur.execute("""UPDATE questionnaires SET title=? WHERE id=?""", (title, self.qid))
        else:
            if not self.chosen_path:
                QMessageBox.information(self, "Questionnaire", "Please choose a file."); return
            sf = datetime.now().strftime("%Y%m%d_%H%M%S_%f") + "_" + os.path.basename(self.chosen_path)
            dst = os.path.join(QUESTIONNAIRE_DIR, sf)
            shutil.copy2(self.chosen_path, dst)
            size = os.path.getsize(dst)
            cur.execute("""INSERT INTO questionnaires(title, stored_filename, original_filename, file_size, uploaded_on)
                           VALUES(?,?,?,?,?)""",
                        (title, sf, os.path.basename(self.chosen_path), size, datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")))
            self.qid = cur.lastrowid
        con.commit(); con.close()
        QMessageBox.information(self, "Saved", "Questionnaire saved."); self.accept()

# ---------- Tabs ----------
class ClientsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        top = QHBoxLayout()
        bnew = QPushButton("Add"); bnew.clicked.connect(self.add)
        bexport = QPushButton("Export"); bexport.clicked.connect(lambda: _export_table(self.tbl, "clients.csv"))
        top.addWidget(bnew); top.addStretch(1); top.addWidget(bexport)
        v.addLayout(top)

        box = QGroupBox("Clients"); vb = QVBoxLayout(box); v.addWidget(box, 1)
        self.tbl = QTableWidget(); vb.addWidget(self.tbl)
        self.tbl.setColumnCount(8)
        self.tbl.setHorizontalHeaderLabels(["Name","Contact Person","Mobile","Email","City","GST","Active",""])
        style_table(self.tbl)
        h = self.tbl.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        for c in range(1,7): h.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.setAlternatingRowColors(True)
        self.tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        self.reload()

    def reload(self):
        con = connect(); cur = con.cursor()
        cur.execute("""SELECT id,name,contact_person,mobile,email,city,gst,active FROM clients ORDER BY name""")
        rows = cur.fetchall(); con.close()
        self.tbl.setRowCount(0)
        for cid, name, person, mobile, email, city, gst, active in rows:
            r = self.tbl.rowCount(); self.tbl.insertRow(r)
            vals = [name or "", person or "", mobile or "", email or "", city or "", gst or "", _yesno(active)]
            for i, val in enumerate(vals):
                it = QTableWidgetItem(val)
                if i == 0: it.setData(Qt.UserRole, cid)
                self.tbl.setItem(r, i, it)
            # actions
            w = QWidget(); hb = QHBoxLayout(w); hb.setContentsMargins(0,0,0,0)
            bed = QPushButton("Edit"); bed.clicked.connect(lambda _, id=cid: self.edit(id))
            bdel = QPushButton("Delete"); bdel.clicked.connect(lambda _, id=cid, nm=name: self.delete(id, nm))
            hb.addWidget(bed); hb.addWidget(bdel); hb.addStretch(1)
            self.tbl.setCellWidget(r, 7, w)

    def add(self):
        if ClientDialog(self).exec_(): self.reload()
    def edit(self, cid):
        if ClientDialog(self, cid).exec_(): self.reload()
    def delete(self, cid, name):
        if QMessageBox.question(self, "Delete", f"Delete client '{name}'?",
                                QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        con = connect(); cur = con.cursor()
        cur.execute("DELETE FROM clients WHERE id=?", (cid,))
        con.commit(); con.close()
        self.reload()

class SlabsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)

        top = QHBoxLayout()
        bnew = QPushButton("Add"); bnew.clicked.connect(self.add)
        bexport = QPushButton("Export")
        bexport.clicked.connect(lambda: _export_table(self.tbl, "percentage_slabs.csv"))
        top.addWidget(bnew); top.addStretch(1); top.addWidget(bexport)
        v.addLayout(top)

        box = QGroupBox("Percentage Slabs"); vb = QVBoxLayout(box); v.addWidget(box, 1)
        self.tbl = QTableWidget(); vb.addWidget(self.tbl)
        self.tbl.setColumnCount(5)
        self.tbl.setHorizontalHeaderLabels(["Name", "Percent %", "Notes", "Active", ""])
        style_table(self.tbl)

        h = self.tbl.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        for c in (1, 2, 3):
            h.setSectionResizeMode(c, QHeaderView.ResizeToContents)

        self.tbl.verticalHeader().setVisible(False)
        self.tbl.setAlternatingRowColors(True)
        self.tbl.setEditTriggers(QTableWidget.NoEditTriggers)

        self.reload()

    def reload(self):
        con = connect()
        cur = con.cursor()
        cur.execute("SELECT id, name, percent, notes, active FROM percentage_slabs ORDER BY name")
        rows = cur.fetchall()
        con.close()

        self.tbl.setRowCount(0)
        for sid, name, pct, notes, active in rows:
            r = self.tbl.rowCount()
            self.tbl.insertRow(r)
            vals = [name or "", f"{float(pct or 0):.2f}", notes or "", _yesno(active)]
            for i, val in enumerate(vals):
                it = QTableWidgetItem(val)
                if i == 0:
                    it.setData(Qt.UserRole, sid)
                self.tbl.setItem(r, i, it)

            w = QWidget()
            hb = QHBoxLayout(w); hb.setContentsMargins(0, 0, 0, 0)
            bed = QPushButton("Edit"); bed.clicked.connect(lambda _, id=sid: self.edit(id))
            bdel = QPushButton("Delete"); bdel.clicked.connect(lambda _, id=sid, nm=name: self.delete(id, nm))
            hb.addWidget(bed); hb.addWidget(bdel); hb.addStretch(1)
            self.tbl.setCellWidget(r, 4, w)

    def add(self):
        if SlabDialog(self).exec_():
            self.reload()

    def edit(self, sid):
        if SlabDialog(self, sid).exec_():
            self.reload()

    def delete(self, sid, name):
        if QMessageBox.question(self, "Delete", f"Delete slab '{name}'?",
                                QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        con = connect(); cur = con.cursor()
        cur.execute("DELETE FROM percentage_slabs WHERE id=?", (sid,))
        con.commit(); con.close()
        self.reload()

    def add(self):
        if SlabDialog(self).exec_(): self.reload()
    def edit(self, sid):
        if SlabDialog(self, sid).exec_(): self.reload()
    def delete(self, sid, name):
        if QMessageBox.question(self, "Delete", f"Delete slab '{name}'?",
                                QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        con = connect(); cur = con.cursor()
        cur.execute("DELETE FROM percentage_slabs WHERE id=?", (sid,))
        con.commit(); con.close()
        self.reload()

class CommoditiesTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        top = QHBoxLayout()
        bnew = QPushButton("Add"); bnew.clicked.connect(self.add)
        bexport = QPushButton("Export"); bexport.clicked.connect(lambda: _export_table(self.tbl, "commodities.csv"))
        top.addWidget(bnew); top.addStretch(1); top.addWidget(bexport)
        v.addLayout(top)

        box = QGroupBox("Commodities"); vb = QVBoxLayout(box); v.addWidget(box, 1)
        self.tbl = QTableWidget(); vb.addWidget(self.tbl)
        self.tbl.setColumnCount(4)
        self.tbl.setHorizontalHeaderLabels(["Name","Description","Active",""])
        style_table(self.tbl)
        h = self.tbl.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        for c in (1,2): h.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.setAlternatingRowColors(True)
        self.tbl.setEditTriggers(QTableWidget.NoEditTriggers)
        self.reload()

    def reload(self):
        con = connect(); cur = con.cursor()
        cur.execute("SELECT id,name,description,active FROM commodities ORDER BY name")
        rows = cur.fetchall(); con.close()
        self.tbl.setRowCount(0)
        for cid, name, desc, active in rows:
            r = self.tbl.rowCount(); self.tbl.insertRow(r)
            vals = [name or "", desc or "", _yesno(active)]
            for i, val in enumerate(vals):
                it = QTableWidgetItem(val)
                if i == 0: it.setData(Qt.UserRole, cid)
                self.tbl.setItem(r, i, it)
            w = QWidget(); hb = QHBoxLayout(w); hb.setContentsMargins(0,0,0,0)
            bed = QPushButton("Edit"); bed.clicked.connect(lambda _, id=cid: self.edit(id))
            bdel = QPushButton("Delete"); bdel.clicked.connect(lambda _, id=cid, nm=name: self.delete(id, nm))
            hb.addWidget(bed); hb.addWidget(bdel); hb.addStretch(1)
            self.tbl.setCellWidget(r, 3, w)

    def add(self):
        if CommodityDialog(self).exec_(): self.reload()
    def edit(self, cid):
        if CommodityDialog(self, cid).exec_(): self.reload()
    def delete(self, cid, name):
        if QMessageBox.question(self, "Delete", f"Delete commodity '{name}'?",
                                QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        con = connect(); cur = con.cursor()
        cur.execute("DELETE FROM commodities WHERE id=?", (cid,))
        con.commit(); con.close()
        self.reload()

class QuestionnairesTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        top = QHBoxLayout()
        bnew = QPushButton("Add"); bnew.clicked.connect(self.add)
        bexport = QPushButton("Export List"); bexport.clicked.connect(lambda: _export_table(self.tbl, "questionnaires.csv"))
        top.addWidget(bnew); top.addStretch(1); top.addWidget(bexport)
        v.addLayout(top)

        box = QGroupBox("Questionnaires"); vb = QVBoxLayout(box); v.addWidget(box, 1)
        self.tbl = QTableWidget(); vb.addWidget(self.tbl)
        self.tbl.setColumnCount(6)
        self.tbl.setHorizontalHeaderLabels(["Title","Original File","Size (KB)","Uploaded","Download",""])
        style_table(self.tbl)
        h = self.tbl.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        for c in (1,2,3,4,5): h.setSectionResizeMode(c, QHeaderView.ResizeToContents)
        self.tbl.verticalHeader().setVisible(False)
        self.tbl.setAlternatingRowColors(True)
        self.reload()

    def reload(self):
        con = connect(); cur = con.cursor()
        cur.execute("""SELECT id, title, stored_filename, original_filename, file_size, uploaded_on
                       FROM questionnaires ORDER BY uploaded_on DESC""")
        rows = cur.fetchall(); con.close()
        self.tbl.setRowCount(0)
        for qid, title, stored, original, size, up in rows:
            r = self.tbl.rowCount(); self.tbl.insertRow(r)
            vals = [title or "", original or stored, f"{(size or 0)/1024:.1f}", (up or "").replace("T"," ")]
            for i, val in enumerate(vals):
                it = QTableWidgetItem(val)
                if i == 0: it.setData(Qt.UserRole, qid)
                self.tbl.setItem(r, i, it)
            # download
            w1 = QWidget(); hb1 = QHBoxLayout(w1); hb1.setContentsMargins(0,0,0,0)
            bdl = QPushButton("Download"); bdl.clicked.connect(lambda _, s=stored, o=original: self.download(s, o))
            hb1.addWidget(bdl); hb1.addStretch(1); self.tbl.setCellWidget(r, 4, w1)
            # actions
            w2 = QWidget(); hb2 = QHBoxLayout(w2); hb2.setContentsMargins(0,0,0,0)
            bed = QPushButton("Edit"); bed.clicked.connect(lambda _, id=qid: self.edit(id))
            bdel = QPushButton("Delete"); bdel.clicked.connect(lambda _, id=qid, t=title: self.delete(id, t))
            hb2.addWidget(bed); hb2.addWidget(bdel); hb2.addStretch(1)
            self.tbl.setCellWidget(r, 5, w2)

    def add(self):
        if QuestionnaireDialog(self).exec_(): self.reload()
    def edit(self, qid):
        if QuestionnaireDialog(self, qid).exec_(): self.reload()

    def download(self, stored, original):
        src = os.path.join(QUESTIONNAIRE_DIR, stored)
        if not os.path.exists(src):
            QMessageBox.information(self, "Download", "File not found on disk."); return
        dst, _ = QFileDialog.getSaveFileName(self, "Save as", original or os.path.basename(stored), "All Files (*.*)")
        if not dst: return
        shutil.copy2(src, dst)
        QMessageBox.information(self, "Download", f"Saved: {dst}")

    def delete(self, qid, title):
        if QMessageBox.question(self, "Delete", f"Delete questionnaire '{title}' and its file?",
                                QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        con = connect(); cur = con.cursor()
        cur.execute("SELECT stored_filename FROM questionnaires WHERE id=?", (qid,))
        r = cur.fetchone()
        if r and r[0]:
            try: os.remove(os.path.join(QUESTIONNAIRE_DIR, r[0]))
            except Exception: pass
        cur.execute("DELETE FROM questionnaires WHERE id=?", (qid,))
        con.commit(); con.close()
        self.reload()

# ---------- Main Masters Page ----------
class MastersPage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)

        # Local styles to ensure titles are readable on dark themes
        self.setStyleSheet("""
        QGroupBox {
            border: 1px solid rgba(255,255,255,0.18);
            margin-top: 12px;
            border-radius: 8px;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 12px;
            padding: 0px 6px;
            color: #e6e9ef;       /* readable on dark */
            background: transparent;
        }
        QTabBar::tab {
            height: 28px;
            padding: 6px 12px;
            margin-right: 4px;
            color: #cfd8dc;       /* unselected text */
        }
        QTabBar::tab:selected {
            color: #ffffff;
            border-bottom: 2px solid #3b82f6;
        }
        """)

        v = QVBoxLayout(self); v.setContentsMargins(14,14,14,14)

        # Page header that follows active tab
        self.header = QLabel("Masters · Clients")
        self.header.setStyleSheet("font-size:18px;font-weight:600;margin-bottom:8px;")
        v.addWidget(self.header)

        tabs = QTabWidget(); v.addWidget(tabs)
        self.clients = ClientsTab(self); tabs.addTab(self.clients, "Clients")
        self.slabs = SlabsTab(self); tabs.addTab(self.slabs, "Percentage Slabs")
        self.commos = CommoditiesTab(self); tabs.addTab(self.commos, "Commodities")
        self.qs = QuestionnairesTab(self); tabs.addTab(self.qs, "Questionnaires")

        tabs.currentChanged.connect(lambda i: self.header.setText(f"Masters · {tabs.tabText(i)}"))
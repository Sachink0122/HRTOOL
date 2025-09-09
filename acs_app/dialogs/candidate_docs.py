# acs_app/dialogs/candidate_docs.py
from PyQt5.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QHeaderView, QFileDialog, QComboBox, QLabel, QMessageBox
)
from PyQt5.QtCore import Qt
import os, time

from ..utils.paths_db import connect, DOCS_DIR
from security import encrypt_file, decrypt_file


class DocsDialog(QDialog):
    """
    Manage encrypted documents for a candidate:
      - Upload (encrypt)
      - Download (decrypt)
      - Delete
    """
    def __init__(self, candidate_id: int, parent=None):
        super().__init__(parent)
        self.candidate_id = candidate_id
        self.setWindowTitle(f"Documents — Candidate #{candidate_id}")
        self.resize(820, 520)

        v = QVBoxLayout(self)

        # Upload row
        top = QHBoxLayout()
        top.addWidget(QLabel("Kind:"))
        self.kind = QComboBox(); self.kind.addItems(["CV", "Certificate", "Offer", "Other"])
        self.btn_up = QPushButton("Upload…"); self.btn_up.clicked.connect(self.upload)
        top.addWidget(self.kind); top.addWidget(self.btn_up); top.addStretch(1)
        v.addLayout(top)

        # Table
        self.tbl = QTableWidget()
        self.tbl.setColumnCount(5)
        self.tbl.setHorizontalHeaderLabels(["ID", "Kind", "Original Name", "Uploaded", "Actions"])
        self.tbl.verticalHeader().setVisible(False)
        h = self.tbl.horizontalHeader()
        h.setSectionResizeMode(2, QHeaderView.Stretch)
        for i in [0, 1, 3, 4]:
            h.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        v.addWidget(self.tbl, 1)

        self.reload()

    # ---------- core ----------
    def reload(self):
        self.tbl.setRowCount(0)
        conn = connect(); cur = conn.cursor()
        cur.execute("""
            SELECT id, kind, original_name, uploaded_at
            FROM documents WHERE candidate_id=?
            ORDER BY uploaded_at DESC
        """, (self.candidate_id,))
        rows = cur.fetchall(); conn.close()

        for doc_id, kind, orig, up in rows:
            r = self.tbl.rowCount(); self.tbl.insertRow(r)
            self.tbl.setItem(r, 0, QTableWidgetItem(str(doc_id)))
            self.tbl.setItem(r, 1, QTableWidgetItem(kind or ""))
            self.tbl.setItem(r, 2, QTableWidgetItem(orig or ""))
            self.tbl.setItem(r, 3, QTableWidgetItem(up or ""))

            # actions
            box = self._action_buttons(doc_id, orig)
            self.tbl.setCellWidget(r, 4, box)

    def _action_buttons(self, doc_id: int, orig_name: str):
        from PyQt5.QtWidgets import QWidget, QHBoxLayout
        w = QWidget(); hb = QHBoxLayout(w); hb.setContentsMargins(0, 0, 0, 0)
        b1 = QPushButton("Download"); b2 = QPushButton("Delete")
        b1.clicked.connect(lambda _, d=doc_id, n=orig_name: self.download(d, n))
        b2.clicked.connect(lambda _, d=doc_id, n=orig_name: self.delete(d, n))
        hb.addWidget(b1); hb.addWidget(b2); hb.addStretch(1)
        return w

    def upload(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select file", "", "All Files (*)")
        if not path:
            return
        kind = self.kind.currentText()
        base = os.path.basename(path)
        enc_name = self._make_enc_name(base)

        try:
            os.makedirs(DOCS_DIR, exist_ok=True)
            enc_path = os.path.join(DOCS_DIR, enc_name)
            encrypt_file(path, enc_path)
        except Exception as e:
            QMessageBox.information(self, "Upload", f"Failed to encrypt/save: {e}")
            return

        conn = connect(); cur = conn.cursor()
        cur.execute("""
            INSERT INTO documents(candidate_id, enc_filename, original_name, kind)
            VALUES (?, ?, ?, ?)
        """, (self.candidate_id, enc_name, base, kind))
        conn.commit(); conn.close()
        self.reload()

    def download(self, doc_id: int, orig_name: str):
        conn = connect(); cur = conn.cursor()
        cur.execute("SELECT enc_filename FROM documents WHERE id=?", (doc_id,))
        row = cur.fetchone(); conn.close()
        if not row:
            return
        enc_file = row[0]
        save, _ = QFileDialog.getSaveFileName(self, "Save As", orig_name or "document")
        if not save:
            return
        try:
            decrypt_file(os.path.join(DOCS_DIR, enc_file), save)
        except Exception as e:
            QMessageBox.information(self, "Download", f"Failed to decrypt: {e}")

    def delete(self, doc_id: int, orig_name: str):
        from PyQt5.QtWidgets import QMessageBox
        if QMessageBox.question(self, "Delete",
                                f"Delete '{orig_name}'? This cannot be undone.",
                                QMessageBox.Yes | QMessageBox.No) != QMessageBox.Yes:
            return
        conn = connect(); cur = conn.cursor()
        cur.execute("SELECT enc_filename FROM documents WHERE id=?", (doc_id,))
        row = cur.fetchone()
        if row:
            try:
                os.remove(os.path.join(DOCS_DIR, row[0]))
            except Exception:
                pass
        cur.execute("DELETE FROM documents WHERE id=?", (doc_id,))
        conn.commit(); conn.close()
        self.reload()

    def _make_enc_name(self, base: str) -> str:
        # Unique encrypted filename
        ts = int(time.time())
        safe_base = "".join(ch for ch in base if ch.isalnum() or ch in ("-", "_", ".")).strip(".")
        return f"d_{self.candidate_id}_{ts}_{safe_base}.enc"

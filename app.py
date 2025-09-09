# app.py
import sys
from PyQt5.QtCore import Qt, QCoreApplication
from PyQt5.QtWidgets import QApplication
from acs_app.utils.paths_db import ensure_db, ensure_default_admin
from acs_app.utils.style import apply_app_style
from acs_app.main_window import MainWindow
from security import hash_password

def main():
    # HiDPI for crisp UI (must be set before QApplication)
    QCoreApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QCoreApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    ensure_db()
    # Create default admin user once (not used until we add login UI)
    try:
        ensure_default_admin(hash_password, username="admin", password="admin")
    except Exception:
        pass

    app = QApplication(sys.argv)
    # Theme (set compact=False by default; toolbar has a toggle)
    apply_app_style(app, compact=False)

    w = MainWindow()
    w.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()

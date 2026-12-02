"""Trombinoscope : application de bureau PyQt6."""


def _install_error_handler() -> None:
    """Sans console (exe compilé), une exception non rattrapée passerait
    inaperçue : on l'écrit dans un fichier et on l'affiche dans une boîte."""
    import sys
    import traceback
    from datetime import datetime

    def handler(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        if sys.__stderr__ is not None:  # None quand il n'y a pas de console
            sys.__stderr__.write(text)
        try:
            from .paths import log_path

            with open(log_path(), "a", encoding="utf-8") as f:
                f.write(f"\n--- {datetime.now():%Y-%m-%d %H:%M:%S} ---\n{text}")
            where = f"\n\nDétails enregistrés dans :\n{log_path()}"
        except OSError:
            where = ""
        from PyQt6.QtWidgets import QApplication, QMessageBox

        if QApplication.instance() is not None:
            QMessageBox.critical(None, "Erreur inattendue", f"{exc_type.__name__} : {exc}{where}")

    sys.excepthook = handler


def main() -> None:
    import sys

    if "--self-test" in sys.argv:
        from .selftest import run

        sys.exit(run())

    from PyQt6.QtGui import QIcon
    from PyQt6.QtWidgets import QApplication

    from .paths import ICON_PATH
    from .ui.main_window import MainWindow

    _install_error_handler()
    app = QApplication(sys.argv)
    app.setApplicationName("Trombinoscope")
    app.setWindowIcon(QIcon(str(ICON_PATH)))
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

def _install_error_handler():
    # pas de console dans l'exe, donc on écrit les erreurs dans un fichier
    import sys
    import traceback
    from datetime import datetime

    def handler(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        if sys.__stderr__ is not None:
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


def _install_french(app):
    # sinon les boutons standard de Qt restent en anglais ("Cancel", "Yes"...)
    from PyQt6.QtCore import QLibraryInfo, QLocale, QTranslator

    from .paths import ASSETS_DIR

    # dans l'exe, nuitka ne copie pas les traductions de Qt : le script de build
    # met qtbase_fr.qm dans assets/. Avec uv run on prend celle de PyQt6.
    translator = QTranslator(app)
    for folder in (ASSETS_DIR, QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        if translator.load(QLocale("fr_FR"), "qtbase", "_", str(folder)):
            app.installTranslator(translator)
            break


def main():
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
    _install_french(app)
    app.setWindowIcon(QIcon(str(ICON_PATH)))
    window = MainWindow()
    window.show()
    sys.exit(app.exec())

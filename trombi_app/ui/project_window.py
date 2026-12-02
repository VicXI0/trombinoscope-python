"""Fenêtre d'un trombinoscope : onglets Étudiants / Photos / Organisation."""

from __future__ import annotations

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtGui import QAction, QKeySequence
from PyQt6.QtWidgets import QMainWindow, QMessageBox, QTabWidget

from ..model import TrombiProject
from .export_dialog import run_export
from .organisation_tab import OrganisationTab
from .photos_tab import PhotosTab
from .students_tab import StudentsTab


class ProjectWindow(QMainWindow):
    closed = pyqtSignal()

    def __init__(self, project: TrombiProject):
        super().__init__()
        self.project = project
        self.setWindowTitle(f"Trombinoscope — {project.name}")
        self.resize(1000, 700)

        self.tabs = QTabWidget()
        self.setCentralWidget(self.tabs)
        self._build_tabs()
        self._build_menu()

    def _build_tabs(self) -> None:
        self.students_tab = StudentsTab(self.project)
        self.tabs.addTab(self.students_tab, "Étudiants")
        self.photos_tab = PhotosTab(self.project)
        self.tabs.addTab(self.photos_tab, "Photos")
        self.organisation_tab = OrganisationTab(self.project)
        self.organisation_tab.exportRequested.connect(self.export_word)
        self.tabs.addTab(self.organisation_tab, "Organisation")
        # La grille d'organisation dépend des étudiants et des photos :
        # on la reconstruit chaque fois qu'on affiche l'onglet.
        self.tabs.currentChanged.connect(self._on_tab_changed)

    def _on_tab_changed(self, index: int) -> None:
        if self.tabs.widget(index) is self.organisation_tab:
            self.organisation_tab.refresh()

    def _build_menu(self) -> None:
        file_menu = self.menuBar().addMenu("&Fichier")
        save = QAction("Enregistrer", self)
        save.setShortcut(QKeySequence.StandardKey.Save)
        save.triggered.connect(self.save)
        file_menu.addAction(save)
        export = QAction("Exporter en Word…", self)
        export.setShortcut("Ctrl+E")
        export.triggered.connect(self.export_word)
        file_menu.addAction(export)
        file_menu.addSeparator()
        close = QAction("Fermer", self)
        close.setShortcut(QKeySequence.StandardKey.Close)
        close.triggered.connect(self.close)
        file_menu.addAction(close)

    def export_word(self) -> None:
        if run_export(self.project, self):
            self.organisation_tab.columns.setValue(self.project.columns)

    def save(self) -> bool:
        try:
            self.project.save()
        except OSError as exc:
            QMessageBox.critical(self, "Erreur", f"Sauvegarde impossible :\n{exc}")
            return False
        self.statusBar().showMessage("Enregistré", 2000)
        return True

    def closeEvent(self, event):
        """Redéfinition de QWidget.closeEvent : Qt l'appelle quand la fenêtre
        va se fermer (croix, Ctrl+W, fermeture de l'application)."""
        if self.photos_tab.is_importing():
            QMessageBox.information(self, "Fermer", "Attendez la fin de l'import des photos.")
            event.ignore()
            return
        if not self.save():
            answer = QMessageBox.question(
                self, "Fermer", "La sauvegarde a échoué. Fermer quand même ?"
            )
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        self.closed.emit()
        super().closeEvent(event)

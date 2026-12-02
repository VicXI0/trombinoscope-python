"""Fenêtre principale : liste des trombinoscopes, création et ouverture."""

from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .. import paths
from ..version import get_version
from ..model import PROJECT_FILE, TrombiProject
from ..text import invalid_folder_name_reason
from .project_window import ProjectWindow


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Trombinoscope")
        self.resize(480, 420)
        self.open_windows: dict[str, ProjectWindow] = {}

        self.list = QListWidget()
        self.list.itemDoubleClicked.connect(self.open_selected)

        new_btn = QPushButton("Nouveau…")
        new_btn.clicked.connect(self.create_project)
        open_btn = QPushButton("Ouvrir")
        open_btn.clicked.connect(self.open_selected)

        buttons = QHBoxLayout()
        buttons.addWidget(new_btn)
        buttons.addWidget(open_btn)
        buttons.addStretch()

        folder_label = QLabel(f"Dossier : {paths.data_dir()}")
        folder_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        folder_label.setStyleSheet("color: gray")

        layout = QVBoxLayout()
        layout.addWidget(QLabel("<b>Mes trombinoscopes</b> (double-clic pour ouvrir)"))
        layout.addWidget(self.list)
        layout.addLayout(buttons)
        layout.addWidget(folder_label)
        central = QWidget()
        central.setLayout(layout)
        self.setCentralWidget(central)

        help_menu = self.menuBar().addMenu("&Aide")
        help_menu.addAction("À propos…", self.show_about)

        self.refresh()

    def show_about(self) -> None:
        QMessageBox.about(
            self,
            "À propos",
            f"<h3>Trombinoscope {get_version()}</h3>"
            "<p>Création de trombinoscopes : import Excel, recadrage automatique "
            "des photos, export Word.</p>"
            f"<p>Données : {paths.data_dir()}</p>",
        )

    def refresh(self) -> None:
        self.list.clear()
        root = paths.data_dir()
        names = sorted(
            (d.name for d in root.iterdir() if d.is_dir() and (d / PROJECT_FILE).exists()),
            key=str.casefold,
        )
        for name in names:
            self.list.addItem(QListWidgetItem(name))

    def create_project(self) -> None:
        name, ok = QInputDialog.getText(self, "Nouveau trombinoscope", "Nom :")
        if not ok:
            return
        name = name.strip()
        reason = invalid_folder_name_reason(name)
        if reason is None and (paths.data_dir() / name).exists():
            reason = f"Un trombinoscope « {name} » existe déjà."
        if reason:
            QMessageBox.warning(self, "Nom invalide", reason)
            return
        project = TrombiProject(name)
        project.save()
        self.refresh()
        self.open_project(name)

    def open_selected(self, *_args) -> None:
        item = self.list.currentItem()
        if item is None:
            QMessageBox.information(self, "Ouvrir", "Sélectionnez un trombinoscope.")
            return
        self.open_project(item.text())

    def open_project(self, name: str) -> None:
        if name in self.open_windows:  # déjà ouvert : on le remet au premier plan
            win = self.open_windows[name]
            win.raise_()
            win.activateWindow()
            return
        try:
            project = TrombiProject.load(name)
        except Exception as exc:  # fichier corrompu, ancienne version incompatible…
            QMessageBox.critical(self, "Erreur", f"Impossible d'ouvrir « {name} » :\n{exc}")
            return
        win = ProjectWindow(project)
        win.closed.connect(lambda n=name: self.open_windows.pop(n, None))
        self.open_windows[name] = win
        win.show()

    def closeEvent(self, event):
        # Fermer la fenêtre principale ferme (et donc sauvegarde) les trombis ouverts.
        for win in list(self.open_windows.values()):
            win.close()
        super().closeEvent(event)

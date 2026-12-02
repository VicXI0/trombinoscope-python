"""Onglet « Photos » : import, liste des photos."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..imaging import IMAGE_EXTENSIONS, is_image
from ..model import Photo, TrombiProject
from ..text import sort_key
from .import_worker import ImportWorker, start_import

LIST_ICON = QSize(48, 64)


def photo_status(photo: Photo) -> str:
    if photo.faces_found == 0:
        return "aucun visage détecté"
    if photo.faces_found > 1:
        return f"{photo.faces_found} visages (le plus grand est retenu)"
    return "visage détecté"


class PhotosTab(QWidget):
    changed = pyqtSignal()

    def __init__(self, project: TrombiProject, parent=None):
        super().__init__(parent)
        self.project = project
        self._thread = None
        self._worker: ImportWorker | None = None

        self.list = QListWidget()
        self.list.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.list.setIconSize(LIST_ICON)

        folder_btn = QPushButton("Importer un dossier…")
        folder_btn.clicked.connect(self.import_folder)
        add_btn = QPushButton("Ajouter des photos…")
        add_btn.clicked.connect(self.add_photos)
        del_btn = QPushButton("Supprimer")
        del_btn.clicked.connect(self.delete_selected)
        self.count_label = QLabel()

        self.buttons = QHBoxLayout()
        for w in (folder_btn, add_btn, del_btn):
            self.buttons.addWidget(w)
        self.buttons.addStretch()
        self.buttons.addWidget(self.count_label)

        layout = QVBoxLayout(self)
        layout.addLayout(self.buttons)
        layout.addWidget(self.list)
        self.refresh()

    # ---------------------------------------------------------- affichage
    def sorted_photos(self) -> list[Photo]:
        return sorted(self.project.photos, key=lambda p: sort_key(p.filename))

    def _make_item(self, photo: Photo) -> QListWidgetItem:
        item = QListWidgetItem(f"{photo.filename}\n{photo_status(photo)}")
        pixmap = QPixmap(str(self.project.photo_path(photo)))
        if not pixmap.isNull():
            item.setIcon(QIcon(pixmap.scaled(
                QSize(240, 320), Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )))
        item.setData(Qt.ItemDataRole.UserRole, photo.filename)
        if photo.faces_found != 1:
            item.setToolTip("À vérifier : " + photo_status(photo))
        return item

    def refresh(self) -> None:
        selected = {i.data(Qt.ItemDataRole.UserRole) for i in self.list.selectedItems()}
        self.list.clear()
        for photo in self.sorted_photos():
            item = self._make_item(photo)
            self.list.addItem(item)
            if photo.filename in selected:
                item.setSelected(True)
        n = len(self.project.photos)
        missing = sum(1 for p in self.project.photos if p.faces_found == 0)
        self.count_label.setText(
            f"{n} photo(s)" + (f" — {missing} sans visage détecté" if missing else "")
        )

    def selected_photos(self) -> list[Photo]:
        names = [i.data(Qt.ItemDataRole.UserRole) for i in self.list.selectedItems()]
        return [p for p in (self.project.photo_by_filename(n) for n in names) if p]

    # ---------------------------------------------------------- import
    def import_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Dossier de photos")
        if folder:
            files = sorted(
                (p for p in Path(folder).iterdir() if p.is_file() and is_image(p)),
                key=lambda p: sort_key(p.name),
            )
            if not files:
                QMessageBox.information(self, "Import", "Aucune image dans ce dossier.")
                return
            self.start_import(files)

    def add_photos(self) -> None:
        patterns = " ".join(f"*{e}" for e in sorted(IMAGE_EXTENSIONS))
        files, _ = QFileDialog.getOpenFileNames(self, "Ajouter des photos", "", f"Images ({patterns})")
        if files:
            self.start_import([Path(f) for f in files])

    def start_import(self, files: list[Path]) -> None:
        if self._thread is not None:
            return  # un import est déjà en cours
        self._errors: list[str] = []
        self._imported = 0
        self._progress = QProgressDialog("Import des photos…", "Annuler", 0, len(files), self)
        self._progress.setWindowTitle("Import")
        self._progress.setWindowModality(Qt.WindowModality.WindowModal)
        self._progress.setMinimumDuration(0)
        self._progress.setValue(0)

        worker = ImportWorker(
            files, self.project.originals_dir, self.project.photos_dir, self.project.ratio
        )
        worker.progress.connect(self._on_progress)
        worker.photo_ready.connect(self._on_photo_ready)
        worker.failed.connect(lambda name, msg: self._errors.append(f"{name} : {msg}"))
        worker.finished.connect(self._on_finished)
        self._progress.canceled.connect(worker.cancel)
        self._worker = worker
        self._thread = start_import(worker, self)

    def _on_progress(self, index: int, name: str) -> None:
        self._progress.setLabelText(f"Import de {name}…")
        self._progress.setValue(index)

    def _on_photo_ready(self, photo: Photo) -> None:
        self.project.photos.append(photo)  # dans le thread de l'interface
        self._imported += 1

    def _on_finished(self) -> None:
        self._progress.setValue(self._progress.maximum())
        self._progress.close()
        self._thread = None
        self._worker = None
        self.refresh()
        self.changed.emit()
        msg = f"{self._imported} photo(s) importée(s)."
        if self._errors:
            msg += "\n\nErreurs :\n" + "\n".join(self._errors[:10])
        QMessageBox.information(self, "Import terminé", msg)

    def is_importing(self) -> bool:
        return self._thread is not None

    # ---------------------------------------------------------- suppression
    def delete_selected(self) -> None:
        photos = self.selected_photos()
        if not photos:
            return
        answer = QMessageBox.question(
            self, "Supprimer", f"Supprimer {len(photos)} photo(s) (et leurs originaux) ?"
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        for photo in photos:
            self.project.remove_photo(photo)
        self.refresh()
        self.changed.emit()

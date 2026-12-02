"""Onglet « Photos » : import, liste / grille, aperçu et recadrage manuel."""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QSize, Qt, pyqtSignal
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QProgressDialog,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from ..imaging import IMAGE_EXTENSIONS, is_image, load_oriented, recrop_for_ratio, render_crop
from ..model import PHOTO_FORMATS, Photo, TrombiProject
from ..text import sort_key
from .common import load_pixmap
from .crop_editor import CropDialog
from .import_worker import ImportWorker, start_import

LIST_ICON = QSize(48, 64)
GRID_ICON = QSize(120, 160)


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
        self.list.currentItemChanged.connect(lambda *_: self.update_preview())
        self.list.itemDoubleClicked.connect(lambda *_: self.edit_current())

        # Aperçu en grand de la photo sélectionnée
        self.preview = QLabel("Sélectionnez une photo")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(240, 320)
        self.preview.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Ignored)
        self.preview_info = QLabel()
        self.preview_info.setWordWrap(True)
        self.crop_btn = QPushButton("Recadrer…")
        self.crop_btn.clicked.connect(self.edit_current)
        self.crop_btn.setEnabled(False)
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.addWidget(self.preview, 1)
        right_layout.addWidget(self.preview_info)
        right_layout.addWidget(self.crop_btn)

        splitter = QSplitter()
        splitter.addWidget(self.list)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 3)
        splitter.setStretchFactor(1, 2)

        self.view_btn = QPushButton("Vue grille")
        self.view_btn.setCheckable(True)
        self.view_btn.toggled.connect(self.set_grid_view)

        self.format_box = QComboBox()
        self.format_box.addItems(PHOTO_FORMATS)
        current = next(
            (k for k, v in PHOTO_FORMATS.items() if abs(v - project.ratio) < 1e-6), None
        )
        if current:
            self.format_box.setCurrentText(current)
        self.format_box.currentTextChanged.connect(self.change_format)

        folder_btn = QPushButton("Importer un dossier…")
        folder_btn.clicked.connect(self.import_folder)
        add_btn = QPushButton("Ajouter des photos…")
        add_btn.clicked.connect(self.add_photos)
        del_btn = QPushButton("Supprimer")
        del_btn.clicked.connect(self.delete_selected)
        self.count_label = QLabel()

        self.buttons = QHBoxLayout()
        for w in (folder_btn, add_btn, del_btn, self.view_btn):
            self.buttons.addWidget(w)
        self.buttons.addWidget(QLabel("Format :"))
        self.buttons.addWidget(self.format_box)
        self.buttons.addStretch()
        self.buttons.addWidget(self.count_label)

        layout = QVBoxLayout(self)
        layout.addLayout(self.buttons)
        layout.addWidget(splitter, 1)
        self.refresh()

    # ---------------------------------------------------------- affichage
    def sorted_photos(self) -> list[Photo]:
        return sorted(self.project.photos, key=lambda p: sort_key(p.filename))

    def _make_item(self, photo: Photo) -> QListWidgetItem:
        grid = self.list.viewMode() == QListWidget.ViewMode.IconMode
        text = photo.filename if grid else f"{photo.filename}\n{photo_status(photo)}"
        item = QListWidgetItem(text)
        pixmap = load_pixmap(self.project.photo_path(photo), QSize(240, 320))
        if not pixmap.isNull():
            item.setIcon(QIcon(pixmap))
        item.setData(Qt.ItemDataRole.UserRole, photo.filename)
        if photo.faces_found != 1:
            item.setToolTip("À vérifier : " + photo_status(photo))
        return item

    def refresh(self) -> None:
        selected = {i.data(Qt.ItemDataRole.UserRole) for i in self.list.selectedItems()}
        current = self.list.currentItem()
        current_name = current.data(Qt.ItemDataRole.UserRole) if current else None
        self.list.blockSignals(True)
        self.list.clear()
        for photo in self.sorted_photos():
            item = self._make_item(photo)
            self.list.addItem(item)
            if photo.filename == current_name:
                self.list.setCurrentItem(item)
            if photo.filename in selected:
                item.setSelected(True)
        self.list.blockSignals(False)
        self.update_preview()
        n = len(self.project.photos)
        missing = sum(1 for p in self.project.photos if p.faces_found == 0)
        self.count_label.setText(
            f"{n} photo(s)" + (f" — {missing} sans visage détecté" if missing else "")
        )

    def selected_photos(self) -> list[Photo]:
        names = [i.data(Qt.ItemDataRole.UserRole) for i in self.list.selectedItems()]
        return [p for p in (self.project.photo_by_filename(n) for n in names) if p]

    def current_photo(self) -> Photo | None:
        item = self.list.currentItem()
        return self.project.photo_by_filename(item.data(Qt.ItemDataRole.UserRole)) if item else None

    # ------------------------------------------------- vue liste / grille
    def set_grid_view(self, grid: bool) -> None:
        if grid:
            self.list.setViewMode(QListWidget.ViewMode.IconMode)
            self.list.setIconSize(GRID_ICON)
            self.list.setGridSize(QSize(GRID_ICON.width() + 24, GRID_ICON.height() + 36))
            self.list.setResizeMode(QListWidget.ResizeMode.Adjust)  # recalcul au redimensionnement
            self.list.setMovement(QListWidget.Movement.Static)      # pas de déplacement libre
            self.list.setWordWrap(True)
            self.view_btn.setText("Vue liste")
        else:
            self.list.setViewMode(QListWidget.ViewMode.ListMode)
            self.list.setIconSize(LIST_ICON)
            self.list.setGridSize(QSize())
            self.view_btn.setText("Vue grille")
        self.refresh()  # le texte des éléments dépend du mode

    # ---------------------------------------------------------- aperçu
    def update_preview(self) -> None:
        photo = self.current_photo()
        self.crop_btn.setEnabled(photo is not None)
        if photo is None:
            self.preview.setPixmap(QPixmap())
            self.preview.setText("Sélectionnez une photo")
            self.preview_info.clear()
            return
        pixmap = load_pixmap(self.project.photo_path(photo), self.preview.size())
        self.preview.setPixmap(pixmap)
        size_kb = self.project.photo_path(photo).stat().st_size / 1000
        x, y, w, h = photo.crop
        self.preview_info.setText(
            f"<b>{photo.filename}</b> — {photo_status(photo)}<br>"
            f"{size_kb:.0f} Ko, cadre {w}×{h} px dans l'original"
        )

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_preview()  # l'aperçu suit la taille de la fenêtre

    # ---------------------------------------------------------- recadrage
    def edit_current(self) -> None:
        photo = self.current_photo()
        if photo is None:
            return
        try:
            original = load_oriented(self.project.original_path(photo))
        except OSError as exc:
            QMessageBox.critical(self, "Erreur", f"Original introuvable :\n{exc}")
            return
        dialog = CropDialog(original, photo.crop, self.project.ratio, photo.filename, self)
        if dialog.exec() != CropDialog.DialogCode.Accepted:
            return
        photo.crop = dialog.box()
        render_crop(original, photo.crop, self.project.photo_path(photo))  # depuis l'original
        self.refresh()
        self.changed.emit()

    def change_format(self, label: str) -> None:
        ratio = PHOTO_FORMATS[label]
        if abs(ratio - self.project.ratio) < 1e-6:
            return
        if self.project.photos:
            answer = QMessageBox.question(
                self, "Format des photos",
                f"Recadrer les {len(self.project.photos)} photos au format « {label} » ?\n"
                "Les recadrages manuels seront recalculés.",
            )
            if answer != QMessageBox.StandardButton.Yes:
                self.format_box.blockSignals(True)
                old = next(k for k, v in PHOTO_FORMATS.items() if abs(v - self.project.ratio) < 1e-6)
                self.format_box.setCurrentText(old)
                self.format_box.blockSignals(False)
                return
        self.project.ratio = ratio
        progress = QProgressDialog("Recadrage…", None, 0, len(self.project.photos), self)
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setMinimumDuration(0)
        for i, photo in enumerate(self.project.photos):
            progress.setValue(i)
            QApplication.processEvents()  # opération courte : pas besoin d'un thread
            original = load_oriented(self.project.original_path(photo))
            photo.crop = recrop_for_ratio(photo, original.width, original.height, ratio)
            render_crop(original, photo.crop, self.project.photo_path(photo))
        progress.close()
        self.refresh()
        self.changed.emit()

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

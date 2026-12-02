"""Onglet « Organisation » : grille photo + nom, glisser-déposer pour échanger.

Glisser-déposer dans Qt :
1. ``mousePressEvent`` mémorise la position du clic ;
2. ``mouseMoveEvent`` : si la souris s'est assez éloignée, on crée un
   ``QDrag`` portant un ``QMimeData`` (ici l'indice de la case source) ;
   ``drag.exec()`` bloque jusqu'au lâcher ;
3. côté cible, ``dragEnterEvent`` accepte ou refuse selon le type MIME,
   puis ``dropEvent`` lit les données et demande l'échange.
"""

from __future__ import annotations

from PyQt6.QtCore import QByteArray, QMimeData, QPoint, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QDrag
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..model import Photo, Student, TrombiProject
from .common import load_pixmap

MIME_TYPE = "application/x-trombi-slot"
THUMB_WIDTH = 130


class SlotWidget(QFrame):
    """Une case du trombinoscope : photo + « Prénom NOM »."""

    swapRequested = pyqtSignal(int, int)  # case source, case cible

    def __init__(self, index: int, student: Student | None, photo: Photo | None,
                 project: TrombiProject, parent=None):
        super().__init__(parent)
        self.index = index
        self.has_photo = photo is not None
        self._press_pos: QPoint | None = None
        self.setAcceptDrops(True)
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setObjectName("slot")
        self._set_highlight(False)

        thumb_size = QSize(THUMB_WIDTH, round(THUMB_WIDTH / project.ratio))
        self.image = QLabel()
        self.image.setFixedSize(thumb_size)
        self.image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if photo is not None:
            self.image.setPixmap(load_pixmap(project.photo_path(photo), thumb_size))
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self.setToolTip(photo.filename)
        else:
            self.image.setText("Pas de photo")
            self.image.setStyleSheet("background: #e6e6e6; color: #888;")

        if student is not None:
            name = QLabel(student.display_name)
        else:
            name = QLabel("<i>photo non attribuée</i>")
            name.setStyleSheet("color: #888;")
        name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        name.setWordWrap(True)
        name.setFixedWidth(THUMB_WIDTH)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 6, 6, 6)
        layout.addWidget(self.image, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(name)

    def _set_highlight(self, on: bool) -> None:
        border = "2px solid #2f7fd8" if on else "1px solid #ccc"
        self.setStyleSheet(f"QFrame#slot {{ border: {border}; border-radius: 4px; background: white; }}")

    # ------------------------------------------------------- source du drag
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.has_photo:
            self._press_pos = event.position().toPoint()

    def mouseMoveEvent(self, event):
        if self._press_pos is None:
            return
        # petit seuil pour ne pas démarrer un drag sur un simple clic
        if (event.position().toPoint() - self._press_pos).manhattanLength() < QApplication.startDragDistance():
            return
        mime = QMimeData()
        mime.setData(MIME_TYPE, QByteArray(str(self.index).encode()))
        drag = QDrag(self)
        drag.setMimeData(mime)
        pixmap = self.image.pixmap()
        if pixmap is not None and not pixmap.isNull():
            drag.setPixmap(pixmap.scaledToWidth(80))
            drag.setHotSpot(QPoint(40, 40))
        self._press_pos = None
        drag.exec(Qt.DropAction.MoveAction)

    def mouseReleaseEvent(self, event):
        self._press_pos = None

    # ------------------------------------------------------- cible du drop
    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat(MIME_TYPE) and event.source() is not self:
            event.acceptProposedAction()
            self._set_highlight(True)

    def dragLeaveEvent(self, event):
        self._set_highlight(False)

    def dropEvent(self, event):
        self._set_highlight(False)
        source = int(bytes(event.mimeData().data(MIME_TYPE)).decode())
        event.acceptProposedAction()
        self.swapRequested.emit(source, self.index)


class OrganisationTab(QWidget):
    changed = pyqtSignal()
    exportRequested = pyqtSignal()

    def __init__(self, project: TrombiProject, parent=None):
        super().__init__(parent)
        self.project = project

        self.columns = QSpinBox()
        self.columns.setRange(1, 10)
        self.columns.setValue(project.columns)
        self.columns.valueChanged.connect(self._on_columns_changed)
        self.summary = QLabel()

        top = QHBoxLayout()
        top.addWidget(QLabel("Glissez une photo sur une autre case pour les échanger."))
        top.addStretch()
        top.addWidget(self.summary)
        top.addSpacing(20)
        top.addWidget(QLabel("Colonnes :"))
        top.addWidget(self.columns)
        export_btn = QPushButton("Exporter en Word…")
        export_btn.clicked.connect(self.exportRequested)
        top.addWidget(export_btn)

        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setSpacing(10)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.grid_host)

        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(scroll, 1)

    def refresh(self) -> None:
        while self.grid.count():  # on vide la grille
            widget = self.grid.takeAt(0).widget()
            if widget is not None:
                # deleteLater() et non delete : refresh() peut être appelé depuis
                # le dropEvent, pendant le drag.exec() de la case source. On masque
                # tout de suite pour ne pas voir l'ancienne case jusqu'à sa suppression.
                widget.hide()
                widget.deleteLater()
        slots = self.project.slots()
        cols = self.project.columns
        for i, (student, photo) in enumerate(slots):
            slot = SlotWidget(i, student, photo, self.project)
            slot.swapRequested.connect(self.swap)
            self.grid.addWidget(slot, i // cols, i % cols)

        n_students = len(self.project.students)
        empty = sum(1 for s, p in slots if s is not None and p is None)
        extra = sum(1 for s, _ in slots if s is None)
        parts = [f"{n_students} étudiant(s)"]
        if empty:
            parts.append(f"{empty} sans photo")
        if extra:
            parts.append(f"{extra} photo(s) non attribuée(s)")
        self.summary.setText(", ".join(parts))

    def swap(self, source: int, target: int) -> None:
        if source == target:
            return
        self.project.swap_slots(source, target)
        self.refresh()
        self.changed.emit()

    def _on_columns_changed(self, value: int) -> None:
        self.project.columns = value
        self.refresh()
        self.changed.emit()

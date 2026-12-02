"""Éditeur de recadrage manuel.

L'image originale est affichée réduite pour tenir dans le widget. Le cadre
est mémorisé en coordonnées de l'IMAGE ORIGINALE ; on convertit à chaque
fois entre les deux repères :

    widget = offset + image × scale        image = (widget − offset) / scale
"""

from __future__ import annotations

from PIL import Image
from PyQt6.QtCore import QPointF, QRectF, QSizeF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..imaging import auto_crop, default_crop
from ..model import Box
from .common import pil_to_qimage

HANDLE = 10      # demi-taille des poignées, en pixels écran
MIN_SIZE = 40    # largeur minimale du cadre, en pixels de l'image


class CropWidget(QWidget):
    cropChanged = pyqtSignal()

    def __init__(self, image: Image.Image, crop: Box, ratio: float, parent=None):
        super().__init__(parent)
        self.pixmap = QPixmap.fromImage(pil_to_qimage(image))
        self.img_w, self.img_h = image.width, image.height
        self.ratio = ratio
        self.crop = QRectF(*crop)
        self._mode: str | None = None       # "move" ou "resize" pendant un glisser
        self._grab = QPointF()              # décalage souris / coin du cadre (move)
        self._anchor = QPointF()            # coin opposé fixe (resize)
        self._dir = (1, 1)                  # sens du redimensionnement
        self.setMouseTracking(True)         # mouseMoveEvent même sans bouton (curseur)
        self.setMinimumSize(400, 400)

    # ------------------------------------------------- changement de repère
    def _scale_offset(self) -> tuple[float, float, float]:
        scale = min(self.width() / self.img_w, self.height() / self.img_h)
        ox = (self.width() - self.img_w * scale) / 2
        oy = (self.height() - self.img_h * scale) / 2
        return scale, ox, oy

    def to_image(self, p: QPointF) -> QPointF:
        s, ox, oy = self._scale_offset()
        return QPointF((p.x() - ox) / s, (p.y() - oy) / s)

    def to_widget_rect(self, r: QRectF) -> QRectF:
        s, ox, oy = self._scale_offset()
        return QRectF(ox + r.x() * s, oy + r.y() * s, r.width() * s, r.height() * s)

    # ------------------------------------------------------------ dessin
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        image_rect = self.to_widget_rect(QRectF(0, 0, self.img_w, self.img_h))
        painter.drawPixmap(image_rect, self.pixmap, QRectF(self.pixmap.rect()))

        crop = self.to_widget_rect(self.crop)
        # assombrit tout sauf le cadre (règle pair-impair : le trou n'est pas rempli)
        shade = QPainterPath()
        shade.setFillRule(Qt.FillRule.OddEvenFill)
        shade.addRect(image_rect)
        shade.addRect(crop)
        painter.fillPath(shade, QColor(0, 0, 0, 140))

        painter.setPen(QPen(QColor(255, 255, 255, 90), 1, Qt.PenStyle.DashLine))
        for i in (1, 2):  # règle des tiers
            x = crop.left() + crop.width() * i / 3
            y = crop.top() + crop.height() * i / 3
            painter.drawLine(QPointF(x, crop.top()), QPointF(x, crop.bottom()))
            painter.drawLine(QPointF(crop.left(), y), QPointF(crop.right(), y))

        painter.setPen(QPen(QColor("white"), 2))
        painter.drawRect(crop)
        painter.setBrush(QColor("white"))
        for corner in self._corners(crop):
            painter.drawRect(QRectF(corner.x() - HANDLE / 2, corner.y() - HANDLE / 2, HANDLE, HANDLE))

    @staticmethod
    def _corners(r: QRectF) -> list[QPointF]:
        return [r.topLeft(), r.topRight(), r.bottomLeft(), r.bottomRight()]

    # ------------------------------------------------------------ souris
    def _hit_corner(self, pos: QPointF) -> int | None:
        for i, c in enumerate(self._corners(self.to_widget_rect(self.crop))):
            if abs(pos.x() - c.x()) <= HANDLE and abs(pos.y() - c.y()) <= HANDLE:
                return i
        return None

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return
        pos = event.position()
        corner = self._hit_corner(pos)
        if corner is not None:
            corners = self._corners(self.crop)
            self._anchor = corners[3 - corner]          # coin opposé
            grabbed = corners[corner]
            self._dir = (1 if grabbed.x() > self._anchor.x() else -1,
                         1 if grabbed.y() > self._anchor.y() else -1)
            self._mode = "resize"
        else:
            p = self.to_image(pos)
            if not self.crop.contains(p):  # clic hors du cadre : on le centre là
                self.crop.moveCenter(p)
                self._clamp_position()
            self._grab = p - self.crop.topLeft()
            self._mode = "move"
        self.update()

    def mouseMoveEvent(self, event):
        pos = event.position()
        if self._mode is None:  # simple survol : on adapte le curseur
            corner = self._hit_corner(pos)
            if corner in (0, 3):
                self.setCursor(Qt.CursorShape.SizeFDiagCursor)
            elif corner in (1, 2):
                self.setCursor(Qt.CursorShape.SizeBDiagCursor)
            elif self.crop.contains(self.to_image(pos)):
                self.setCursor(Qt.CursorShape.SizeAllCursor)
            else:
                self.unsetCursor()
            return
        p = self.to_image(pos)
        if self._mode == "move":
            self.crop.moveTopLeft(p - self._grab)
            self._clamp_position()
        else:
            self._resize_to(p)
        self.update()

    def mouseReleaseEvent(self, event):
        if self._mode is not None:
            self._mode = None
            self.cropChanged.emit()

    def wheelEvent(self, event):
        """Molette : agrandit / réduit le cadre autour de son centre."""
        factor = 0.95 if event.angleDelta().y() > 0 else 1.05
        center = self.crop.center()
        w = max(MIN_SIZE, min(self.crop.width() * factor, self.img_w, self.img_h * self.ratio))
        self.crop.setSize(self._size(w))
        self.crop.moveCenter(center)
        self._clamp_position()
        self.update()
        self.cropChanged.emit()

    # ------------------------------------------------------------ calculs
    def _size(self, w: float) -> QSizeF:
        return QSizeF(w, w / self.ratio)

    def _clamp_position(self) -> None:
        x = max(0.0, min(self.crop.x(), self.img_w - self.crop.width()))
        y = max(0.0, min(self.crop.y(), self.img_h - self.crop.height()))
        self.crop.moveTo(x, y)

    def _resize_to(self, p: QPointF) -> None:
        """Redimensionne depuis un coin en gardant le ratio et le coin opposé fixe."""
        ax, ay = self._anchor.x(), self._anchor.y()
        dx, dy = self._dir
        # Largeur demandée par la souris selon chaque axe ; on retient l'axe sur
        # lequel la souris s'est le plus éloignée de la largeur actuelle (avec
        # max(), on ne pourrait jamais réduire en tirant dans un seul sens).
        w_from_x = (p.x() - ax) * dx
        w_from_y = (p.y() - ay) * dy * self.ratio
        w0 = self.crop.width()
        w = w_from_x if abs(w_from_x - w0) >= abs(w_from_y - w0) else w_from_y
        w = max(w, MIN_SIZE)
        max_w = ax if dx < 0 else self.img_w - ax
        max_h = ay if dy < 0 else self.img_h - ay
        w = min(w, max_w, max_h * self.ratio)
        h = w / self.ratio
        x = ax if dx > 0 else ax - w
        y = ay if dy > 0 else ay - h
        self.crop = QRectF(x, y, w, h)

    def set_crop(self, box: Box) -> None:
        self.crop = QRectF(*box)
        self.update()
        self.cropChanged.emit()

    def box(self) -> Box:
        """Cadre final, arrondi en pixels entiers et contenu dans l'image."""
        h = min(self.img_h, round(self.crop.height()))
        w = min(self.img_w, round(h * self.ratio))
        x = max(0, min(round(self.crop.x()), self.img_w - w))
        y = max(0, min(round(self.crop.y()), self.img_h - h))
        return (x, y, w, h)


class CropDialog(QDialog):
    def __init__(self, image: Image.Image, crop: Box, ratio: float, title: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Recadrer — {title}")
        self.resize(900, 750)
        self.image = image
        self.ratio = ratio
        self.editor = CropWidget(image, crop, ratio)
        self.info = QLabel()
        self.editor.cropChanged.connect(self._update_info)

        auto_btn = QPushButton("Recadrage automatique")
        auto_btn.setToolTip("Revenir au cadre calculé à partir du visage détecté")
        auto_btn.clicked.connect(self._auto)
        full_btn = QPushButton("Image entière")
        full_btn.clicked.connect(
            lambda: self.editor.set_crop(default_crop(image.width, image.height, ratio))
        )
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        bottom = QHBoxLayout()
        bottom.addWidget(auto_btn)
        bottom.addWidget(full_btn)
        bottom.addWidget(self.info, 1)
        bottom.addWidget(buttons)

        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(
            "Glisser le cadre pour le déplacer, un coin pour le redimensionner, "
            "molette pour zoomer."
        ))
        layout.addWidget(self.editor, 1)
        layout.addLayout(bottom)
        self._update_info()

    def _auto(self) -> None:
        crop, _face, count = auto_crop(self.image, self.ratio)
        self.editor.set_crop(crop)
        if count == 0:
            self.info.setText("Aucun visage détecté : cadre par défaut.")

    def _update_info(self) -> None:
        x, y, w, h = self.editor.box()
        self.info.setText(f"Cadre : {w}×{h} px à ({x}, {y})")

    def box(self) -> Box:
        return self.editor.box()

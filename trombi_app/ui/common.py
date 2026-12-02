"""Fonctions utilitaires partagées par les widgets."""

from __future__ import annotations

from pathlib import Path

from PIL import Image
from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QImage, QPixmap


def load_pixmap(path: Path, max_size: QSize | None = None) -> QPixmap:
    """Charge une image depuis le disque, sans passer par le cache de QPixmap
    (sinon une photo recadrée pourrait s'afficher dans son ancienne version)."""
    image = QImage(str(path))
    if image.isNull():
        return QPixmap()
    if max_size is not None:
        image = image.scaled(
            max_size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        )
    return QPixmap.fromImage(image)


def pil_to_qimage(img: Image.Image) -> QImage:
    """Conversion d'une image Pillow RGB en QImage (copie des données)."""
    img = img.convert("RGB")
    data = img.tobytes("raw", "RGB")
    qimage = QImage(data, img.width, img.height, 3 * img.width, QImage.Format.Format_RGB888)
    return qimage.copy()  # `data` est libéré à la fin de la fonction : on copie

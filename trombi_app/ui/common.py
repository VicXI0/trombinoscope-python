from pathlib import Path

from PIL import Image
from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QImage, QPixmap


def load_pixmap(path: Path, max_size: QSize | None = None) -> QPixmap:
    # QImage plutôt que QPixmap(chemin) à cause du cache : sinon l'ancienne photo reste affichée
    image = QImage(str(path))
    if image.isNull():
        return QPixmap()
    if max_size is not None:
        image = image.scaled(
            max_size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        )
    return QPixmap.fromImage(image)


def pil_to_qimage(img: Image.Image) -> QImage:
    img = img.convert("RGB")
    data = img.tobytes("raw", "RGB")
    qimage = QImage(data, img.width, img.height, 3 * img.width, QImage.Format.Format_RGB888)
    return qimage.copy()

import os
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
ROOT_DIR = PACKAGE_DIR.parent
ASSETS_DIR = PACKAGE_DIR / "assets"
ICON_PATH = ASSETS_DIR / "icon.png"


def data_dir() -> Path:
    # TROMBI_DATA_DIR sert pour les tests
    override = os.environ.get("TROMBI_DATA_DIR")
    if override:
        root = Path(override)
    else:
        from PyQt6.QtCore import QStandardPaths

        documents = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DocumentsLocation
        )
        root = Path(documents or Path.home()) / "trombi"
    root.mkdir(parents=True, exist_ok=True)
    return root


def log_path() -> Path:
    return data_dir() / "erreurs.log"


def haarcascade_path() -> Path:
    bundled = ASSETS_DIR / "haarcascade_frontalface_default.xml"
    if bundled.exists():
        return bundled
    import cv2

    return Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"

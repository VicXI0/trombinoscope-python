"""Import des photos dans un thread séparé, pour ne pas figer l'interface.

Le worker ne touche pas au modèle : il ne fait que le travail lourd (lecture,
détection, compression) et renvoie des objets Photo via des signaux. Les
signaux émis depuis un autre thread sont mis en file d'attente par Qt et les
slots s'exécutent dans le thread de l'interface : pas d'accès concurrent.
"""

from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QObject, QThread, pyqtSignal

from ..imaging import import_photo
from ..model import Photo


class ImportWorker(QObject):
    progress = pyqtSignal(int, str)      # index, nom du fichier en cours
    photo_ready = pyqtSignal(object)     # Photo
    failed = pyqtSignal(str, str)        # fichier, message d'erreur
    finished = pyqtSignal()

    def __init__(self, files: list[Path], originals_dir: Path, photos_dir: Path, ratio: float):
        super().__init__()
        self.files = files
        self.originals_dir = originals_dir
        self.photos_dir = photos_dir
        self.ratio = ratio
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        for i, path in enumerate(self.files):
            if self._cancelled:
                break
            self.progress.emit(i, path.name)
            try:
                photo: Photo = import_photo(path, self.originals_dir, self.photos_dir, self.ratio)
            except Exception as exc:
                self.failed.emit(path.name, str(exc))
            else:
                self.photo_ready.emit(photo)
        self.finished.emit()


def start_import(worker: ImportWorker, parent: QObject) -> QThread:
    """Lance ``worker.run`` dans un nouveau QThread et renvoie ce thread."""
    thread = QThread(parent)
    worker.moveToThread(thread)
    thread.started.connect(worker.run)
    worker.finished.connect(thread.quit)
    worker.finished.connect(worker.deleteLater)
    thread.finished.connect(thread.deleteLater)
    thread.start()
    return thread

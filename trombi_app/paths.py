"""Emplacements des fichiers.

- Ressources fournies avec le programme (haarcascade…) : à côté du code,
  via ``Path(__file__).parent``. On ne dépend jamais du répertoire courant.
- Données de l'utilisateur (dossier ``trombi/``) : dans ses Documents, seul
  endroit où l'on est sûr de pouvoir écrire une fois le programme installé.
"""

from __future__ import annotations

import os
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = PACKAGE_DIR / "assets"


def data_dir() -> Path:
    """Dossier racine des trombinoscopes (créé s'il n'existe pas).

    La variable d'environnement ``TROMBI_DATA_DIR`` permet de le remplacer
    (utilisé par les tests pour ne pas toucher aux vrais Documents).
    """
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


def haarcascade_path() -> Path:
    """Fichier du classifieur de Haar pour la détection de visages."""
    bundled = ASSETS_DIR / "haarcascade_frontalface_default.xml"
    if bundled.exists():
        return bundled
    import cv2  # repli : copie livrée avec opencv-python

    return Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"

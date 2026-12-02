"""Emplacements des fichiers.

Deux sortes de fichiers, deux règles :

1. Ressources FOURNIES avec le programme (haarcascade, icône, pyproject.toml) :
   on les cherche à partir de ``Path(__file__)``, jamais à partir du
   répertoire courant (``os.getcwd()``), qui dépend de la façon dont le
   programme est lancé (VS Code, double-clic, raccourci du menu Démarrer…).

   - depuis les sources : __file__ = .../trombi-app/trombi_app/paths.py
   - compilé par Nuitka  : __file__ = .../main.dist/trombi_app/paths.py
     (Nuitka donne aux modules compilés un __file__ « virtuel » qui reproduit
     l'arborescence des sources à l'intérieur du dossier main.dist)

   Dans les deux cas, PACKAGE_DIR/assets contient les ressources, à condition
   que le script de build les copie au même chemin relatif
   (--include-data-files=...=trombi_app/assets/...).

2. Données de l'UTILISATEUR (ses trombinoscopes) : dans ses Documents.
   Une fois installé dans C:\\Program Files\\..., le programme n'a pas le
   droit d'écrire dans son propre dossier.
"""

from __future__ import annotations

import os
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent   # .../trombi_app
ROOT_DIR = PACKAGE_DIR.parent                   # racine des sources ou de main.dist
ASSETS_DIR = PACKAGE_DIR / "assets"
ICON_PATH = ASSETS_DIR / "icon.png"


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


def log_path() -> Path:
    """Fichier où sont écrites les erreurs inattendues (pas de console une
    fois compilé avec --windows-console-mode=disable)."""
    return data_dir() / "erreurs.log"


def haarcascade_path() -> Path:
    """Fichier du classifieur de Haar pour la détection de visages."""
    bundled = ASSETS_DIR / "haarcascade_frontalface_default.xml"
    if bundled.exists():
        return bundled
    import cv2  # repli : copie livrée avec opencv-python

    return Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"

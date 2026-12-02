"""Version de l'application, lue dans pyproject.toml (source unique).

Depuis les sources, pyproject.toml est dans le dossier parent du package.
Une fois compilé par Nuitka, le script de build copie pyproject.toml à la
racine du dossier main.dist, qui est aussi le parent du package : le même
chemin relatif fonctionne dans les deux cas.
"""

from __future__ import annotations

import tomllib

from .paths import ROOT_DIR


def get_version() -> str:
    try:
        with open(ROOT_DIR / "pyproject.toml", "rb") as f:
            return tomllib.load(f)["project"]["version"]
    except (OSError, KeyError, tomllib.TOMLDecodeError):
        return "inconnue"

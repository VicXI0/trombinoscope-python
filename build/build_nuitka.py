"""Compilation de l'application avec Nuitka.

Usage (depuis n'importe quel dossier) :
    uv run build/build_nuitka.py             # exécutable sans console
    uv run build/build_nuitka.py --console   # avec console, pour voir les erreurs

Résultat : dist/main.dist/trombinoscope.exe (Windows) — tout le dossier
main.dist est nécessaire, c'est lui que l'installateur Inno Setup copiera.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tomllib
from pathlib import Path

# Racine du projet déduite de l'emplacement de CE fichier, et non du
# répertoire courant : le script marche qu'on le lance depuis build/ ou ailleurs.
ROOT = Path(__file__).resolve().parent.parent


def project_version() -> str:
    with open(ROOT / "pyproject.toml", "rb") as f:
        return tomllib.load(f)["project"]["version"]


def nuitka_command(console: bool) -> list[str]:
    version = project_version()
    cmd = [
        sys.executable, "-m", "nuitka",
        # Dossier autonome (Python + bibliothèques + DLL) plutôt qu'un seul .exe
        # qui se décompresserait dans un dossier temporaire à chaque lancement.
        "--standalone",
        # Le plugin PyQt6 copie les plugins Qt indispensables (plateforme,
        # formats d'image JPEG/PNG…) que Nuitka ne peut pas deviner en lisant les imports.
        "--enable-plugin=pyqt6",
        # Fichiers de données : Nuitka ne compile que du code Python, il faut lui
        # dire explicitement de copier les autres fichiers. Destination =
        # même chemin relatif que dans les sources (cf. trombi_app/paths.py).
        "--include-data-dir=trombi_app/assets=trombi_app/assets",
        "--include-data-files=pyproject.toml=pyproject.toml",  # version (menu À propos)
        # NB : inutile d'ajouter les modèles de python-docx (default.docx) ni les
        # gabarits de pandas : la configuration intégrée à Nuitka les copie déjà.
        # Ne pas embarquer les outils de développement s'ils sont importés quelque part.
        "--nofollow-import-to=pytest",
        "--nofollow-import-to=nuitka",
        "--noinclude-setuptools-mode=nofollow",
        # Pas de question interactive (téléchargement de MinGW64, dépendances…).
        "--assume-yes-for-downloads",
        "--output-dir=dist",
    ]
    if sys.platform == "win32":
        cmd += [
            "--output-filename=trombinoscope.exe",
            # disable : pas de fenêtre noire derrière l'application ;
            # force : console visible, pour lire les erreurs en cas de plantage.
            f"--windows-console-mode={'force' if console else 'disable'}",
            "--windows-icon-from-ico=trombi_app/assets/icon.ico",
            # Métadonnées visibles dans Propriétés > Détails de l'exe
            "--company-name=Université",
            "--product-name=Trombinoscope",
            "--file-description=Création de trombinoscopes",
            f"--product-version={version}",
            f"--file-version={version}",
        ]
    else:
        # macOS / Linux : simple exécutable dans main.dist, pour tester la
        # compilation hors Windows (le rendu final se compile sous Windows).
        cmd += ["--output-filename=trombinoscope"]
    cmd.append("main.py")
    return cmd


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--console", action="store_true", help="garder une console (débogage)")
    args = parser.parse_args()

    cmd = nuitka_command(args.console)
    print(">", " ".join(cmd), flush=True)
    subprocess.run(cmd, cwd=ROOT, check=True)

    exe = ROOT / "dist" / "main.dist" / ("trombinoscope.exe" if sys.platform == "win32" else "trombinoscope")
    size = sum(f.stat().st_size for f in exe.parent.rglob("*") if f.is_file())
    print(f"\nTerminé : {exe}\nTaille de main.dist : {size / 1e6:.0f} Mo")


if __name__ == "__main__":
    main()

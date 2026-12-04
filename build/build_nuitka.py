# lancer avec : uv run build/build_nuitka.py  (--console pour voir les erreurs)
import argparse
import subprocess
import sys
import tomllib
from pathlib import Path

# pas os.getcwd() : le script doit marcher d'où qu'on le lance
ROOT = Path(__file__).resolve().parent.parent


def project_version():
    with open(ROOT / "pyproject.toml", "rb") as f:
        return tomllib.load(f)["project"]["version"]


def qt_french_translation():
    # boutons "Annuler", "Oui"... en français (nuitka ne copie pas les traductions de Qt)
    import PyQt6

    qm = Path(PyQt6.__file__).parent / "Qt6" / "translations" / "qtbase_fr.qm"
    return [f"--include-data-files={qm}=trombi_app/assets/qtbase_fr.qm"] if qm.exists() else []


def nuitka_command(console):
    version = project_version()
    cmd = [
        sys.executable, "-m", "nuitka",
        # un dossier avec tout dedans (pas --onefile, plus lent au lancement)
        "--standalone",
        # sinon il manque les plugins Qt
        "--enable-plugin=pyqt6",
        # nuitka copie que le code, il faut ajouter les fichiers à la main
        "--include-data-dir=trombi_app/assets=trombi_app/assets",
        "--include-data-files=pyproject.toml=pyproject.toml",  # version (menu À propos)
        *qt_french_translation(),
        # pas besoin de rajouter docx, nuitka le fait déjà
        "--nofollow-import-to=pytest",
        "--nofollow-import-to=nuitka",
        "--noinclude-setuptools-mode=nofollow",
        # pour qu'il télécharge mingw sans demander
        "--assume-yes-for-downloads",
        "--output-dir=dist",
    ]
    if sys.platform == "win32":
        cmd += [
            "--output-filename=trombinoscope.exe",
            # force = console pour voir les erreurs
            f"--windows-console-mode={'force' if console else 'disable'}",
            "--windows-icon-from-ico=trombi_app/assets/icon.ico",
            "--company-name=Université",
            "--product-name=Trombinoscope",
            "--file-description=Création de trombinoscopes",
            f"--product-version={version}",
            f"--file-version={version}",
        ]
    else:
        # sur mac pour tester, le vrai rendu se compile sous windows
        cmd += ["--output-filename=trombinoscope"]
    cmd.append("main.py")
    return cmd


def main():
    parser = argparse.ArgumentParser(description="Compile le trombinoscope avec Nuitka")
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

# lancer avec : uv run build/build_installer.py   (après build_nuitka.py, sous Windows)
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ISS = ROOT / "build" / "installer.iss"

# endroits habituels d'Inno Setup 6
ISCC_CANDIDATES = [
    Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Inno Setup 6" / "ISCC.exe",
    Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Inno Setup 6" / "ISCC.exe",
    Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Inno Setup 6" / "ISCC.exe",
]


def find_iscc():
    found = shutil.which("ISCC")
    if found:
        return Path(found)
    for path in ISCC_CANDIDATES:
        if path.exists():
            return path
    return None


def main():
    if not (ROOT / "dist" / "main.dist" / "trombinoscope.exe").exists():
        sys.exit("dist\\main.dist\\trombinoscope.exe introuvable : lancer d'abord build/build_nuitka.py")
    iscc = find_iscc()
    if iscc is None:
        sys.exit("ISCC.exe introuvable : installer Inno Setup 6 (winget install JRSoftware.InnoSetup)")

    with open(ROOT / "pyproject.toml", "rb") as f:
        version = tomllib.load(f)["project"]["version"]

    # même version que dans le menu À propos
    cmd = [str(iscc), f"/DMyAppVersion={version}", str(ISS)]
    print(">", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)
    print(f"\nInstallateur : {ROOT / 'dist' / 'installer' / f'trombinoscope_setup_{version}.exe'}")


if __name__ == "__main__":
    main()

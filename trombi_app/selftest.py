"""Auto-test sans interface : `trombinoscope --self-test`.

Sert à vérifier un exécutable compilé : les fichiers de données sont-ils
trouvés ? les bibliothèques fonctionnent-elles ? Rien n'est écrit dans les
Documents de l'utilisateur (tout se passe dans un dossier temporaire).
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path


def run() -> int:
    from PIL import Image

    from . import paths
    from .version import get_version

    checks: list[tuple[str, bool, str]] = []

    def check(name: str, func) -> None:
        try:
            detail = func()
            checks.append((name, True, str(detail or "")))
        except Exception as exc:
            checks.append((name, False, f"{type(exc).__name__}: {exc}"))

    check("version", get_version)
    def exists(path: Path) -> Path:
        if not path.exists():
            raise FileNotFoundError(path)
        return path

    check("haarcascade", lambda: exists(paths.haarcascade_path()))
    check("icône", lambda: exists(paths.ICON_PATH))

    def detection():
        from .imaging import detect_faces
        return f"{len(detect_faces(Image.new('RGB', (640, 480), 'gray')))} visage(s) sur une image vide"
    check("détection OpenCV", detection)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        def excel():
            import pandas as pd
            from .excel_import import detect_columns, read_table
            pd.DataFrame({"NOM": ["Durand"], "Prénom": ["Léa"]}).to_excel(tmp / "l.xlsx", index=False)
            return detect_columns(list(read_table(tmp / "l.xlsx").columns))
        check("lecture Excel", excel)

        def word():
            from .export_docx import export_docx
            from .imaging import import_photo
            from .model import TrombiProject
            project = TrombiProject("test", base_dir=tmp)
            Image.new("RGB", (300, 400), "gray").save(tmp / "p.jpg")
            project.photos.append(import_photo(tmp / "p.jpg", project.originals_dir, project.photos_dir, project.ratio))
            project.add_student("Léa", "Durand")
            project.save()
            out = export_docx(project, tmp / "t.docx", "Test")
            return f"{out.stat().st_size} octets"
        check("export Word", word)

    for name, ok, detail in checks:
        print(f"[{'OK' if ok else 'ÉCHEC'}] {name:<17} {detail}")
    print(f"exécutable : {sys.executable}\ndossier du package : {paths.PACKAGE_DIR}")
    return 0 if all(ok for _, ok, _ in checks) else 1

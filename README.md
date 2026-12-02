# Trombinoscope

Application de bureau (PyQt6) pour fabriquer un trombinoscope : import de la
liste des étudiants (Excel), import et recadrage automatique des photos
(détection de visage OpenCV), organisation par glisser-déposer, export Word.

## Lancement depuis les sources

```powershell
uv sync
uv run main.py
```

Les trombinoscopes sont enregistrés dans `Documents/trombi/<nom>/`.

## Compilation (Windows)

Prérequis : un compilateur C. Nuitka propose de télécharger MinGW64
automatiquement ; sinon installer « Visual Studio Build Tools » (C++).

```powershell
uv sync
uv run build/build_nuitka.py
```

Résultat : `dist\main.dist\trombinoscope.exe` (tout le dossier `main.dist` est
nécessaire). En cas de plantage silencieux, recompiler avec console pour voir
les erreurs :

```powershell
uv run build/build_nuitka.py --console
```

Les erreurs inattendues sont aussi enregistrées dans `Documents\trombi\erreurs.log`.

Vérification rapide de l'exécutable compilé (version `--console`), sans
interface : fichiers de données trouvés, détection OpenCV, Excel, export Word.

```powershell
dist\main.dist\trombinoscope.exe --self-test
```

## Tests

```powershell
uv run pytest
```

## Structure

| Fichier | Rôle |
|---|---|
| `main.py` | point d'entrée |
| `trombi_app/model.py` | modèle (`Student`, `Photo`, `TrombiProject`), sauvegarde pickle |
| `trombi_app/excel_import.py` | lecture Excel, détection des colonnes nom / prénom |
| `trombi_app/imaging.py` | EXIF, détection de visage, calcul du cadre, compression JPEG |
| `trombi_app/export_docx.py` | génération du document Word |
| `trombi_app/paths.py` | emplacement des ressources et des données utilisateur |
| `trombi_app/ui/` | interface PyQt6 (fenêtres, onglets, éditeur de recadrage) |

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

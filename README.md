# Trombinoscope - TP3

Appli PyQt6 pour faire un trombi : liste des étudiants depuis un Excel, photos recadrées
automatiquement (détection de visage avec OpenCV), on peut réorganiser en glissant les
photos, et export en Word.

## Lancer

```
uv sync
uv run main.py
```

Les trombis sont sauvegardés dans Documents/trombi.

## Compiler (Windows)

Il faut un compilateur C (Nuitka propose de télécharger MinGW tout seul).

```
uv run build/build_nuitka.py
```

L'exe est dans dist\main.dist\trombinoscope.exe, il faut garder tout le dossier main.dist.
Si ça plante sans message : recompiler avec `--console` pour voir l'erreur, ou regarder
Documents\trombi\erreurs.log.

`trombinoscope.exe --self-test` vérifie que tout est bien inclus dans l'exe.

## Tests

```
uv run pytest
```

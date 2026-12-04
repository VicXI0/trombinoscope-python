# Trombinoscope - TP3

Appli PyQt6 pour faire un trombi : liste des étudiants depuis un Excel, photos recadrées
automatiquement (détection de visage avec OpenCV), on peut réorganiser en glissant les
photos, et export en Word ou en PDF.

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

## Installateur (Windows)

Il faut Inno Setup 6.3 ou plus (`winget install JRSoftware.InnoSetup`), puis après la compilation Nuitka :

```
uv run build/build_installer.py
```

Le script lit la version dans pyproject.toml et la passe à `build/installer.iss`.
Résultat : `dist\installer\trombinoscope_setup_<version>.exe`.

Sans le script : `& "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" /DMyAppVersion=0.1.0 build\installer.iss`

## Tests

```
uv run pytest
```

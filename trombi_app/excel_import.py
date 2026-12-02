"""Lecture de la liste des étudiants depuis un fichier Excel (sans interface)."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from .text import normalize

# Noms d'en-têtes reconnus, déjà normalisés (sans accents, minuscules, sans espaces)
FIRST_NAME_HEADERS = ["prenom", "prenoms", "firstname", "givenname", "prenometudiant"]
LAST_NAME_HEADERS = [
    "nom", "noms", "lastname", "surname", "familyname", "nomdefamille",
    "nomdusage", "nometudiant", "name",
]


def _find(headers: list[str], candidates: list[str], exclude: set[str]) -> str | None:
    normalized = {h: normalize(h) for h in headers if h not in exclude}
    # 1) correspondance exacte, dans l'ordre de préférence des candidats
    for cand in candidates:
        for header, norm in normalized.items():
            if norm == cand:
                return header
    # 2) l'en-tête contient le mot-clé (« Nom de l'étudiant »…)
    for cand in candidates[:2]:
        for header, norm in normalized.items():
            if cand in norm:
                return header
    return None


def detect_columns(headers: list[str]) -> tuple[str | None, str | None]:
    """Renvoie (colonne prénom, colonne nom), ou None pour celles non trouvées.

    Le prénom est cherché en premier : « prenom » contient « nom », il ne
    faut donc pas que la colonne prénom soit prise pour la colonne nom.
    """
    headers = [str(h) for h in headers]
    first = _find(headers, FIRST_NAME_HEADERS, exclude=set())
    last = _find(headers, LAST_NAME_HEADERS, exclude={first} if first else set())
    return first, last


def read_table(path: str | Path) -> pd.DataFrame:
    """Lit la première feuille ; toutes les cellules en texte."""
    return pd.read_excel(path, dtype=str)


def extract_students(
    df: pd.DataFrame, first_col: str, last_col: str
) -> list[tuple[str, str]]:
    """Liste de (prénom, nom), en ignorant les lignes où les deux sont vides."""
    result = []
    for first, last in zip(df[first_col], df[last_col]):
        first = "" if pd.isna(first) else str(first).strip()
        last = "" if pd.isna(last) else str(last).strip()
        if first or last:
            result.append((first, last))
    return result

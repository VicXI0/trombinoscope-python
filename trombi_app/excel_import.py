from pathlib import Path

import pandas as pd

from .text import normalize

FIRST_NAME_HEADERS = ["prenom", "prenoms", "firstname", "givenname", "prenometudiant"]
LAST_NAME_HEADERS = [
    "nom", "noms", "lastname", "surname", "familyname", "nomdefamille",
    "nomdusage", "nometudiant", "name",
]


def _find(headers: list[str], candidates: list[str], exclude: set[str]) -> str | None:
    normalized = {h: normalize(h) for h in headers if h not in exclude}
    # d'abord le nom exact
    for cand in candidates:
        for header, norm in normalized.items():
            if norm == cand:
                return header
    # sinon si ça contient le mot
    for cand in candidates[:2]:
        for header, norm in normalized.items():
            if cand in norm:
                return header
    return None


def detect_columns(headers: list[str]) -> tuple[str | None, str | None]:
    # on cherche le prénom en premier sinon "prenom" est pris pour "nom"
    headers = [str(h) for h in headers]
    first = _find(headers, FIRST_NAME_HEADERS, exclude=set())
    last = _find(headers, LAST_NAME_HEADERS, exclude={first} if first else set())
    return first, last


def read_table(path: str | Path) -> pd.DataFrame:
    return pd.read_excel(path, dtype=str)


def extract_students(
    df: pd.DataFrame, first_col: str, last_col: str
) -> list[tuple[str, str]]:
    result = []
    for first, last in zip(df[first_col], df[last_col]):
        first = "" if pd.isna(first) else str(first).strip()
        last = "" if pd.isna(last) else str(last).strip()
        if first or last:
            result.append((first, last))
    return result

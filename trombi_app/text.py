"""Petites fonctions sur les chaînes (accents, tri, noms de fichiers)."""

from __future__ import annotations

import re
import unicodedata


def strip_accents(text: str) -> str:
    """« Émilie » -> « Emilie ».

    NFD décompose chaque lettre accentuée en lettre de base + accent
    « combinant » (é = e + U+0301) ; on supprime ensuite les caractères
    combinants (catégorie Unicode « Mn »).
    """
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn")


def normalize(text: str) -> str:
    """Forme de comparaison : sans accents, minuscules, uniquement lettres/chiffres."""
    return re.sub(r"[^a-z0-9]", "", strip_accents(str(text)).casefold())


def sort_key(text: str) -> str:
    """Clé de tri alphabétique « à la française » : Émilie avant Eric."""
    return strip_accents(text).casefold()


_FORBIDDEN_CHARS = set('<>:"/\\|?*')
_RESERVED_NAMES = {
    "con", "prn", "aux", "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}


def invalid_folder_name_reason(name: str) -> str | None:
    """Renvoie la raison pour laquelle ``name`` n'est pas un nom de dossier
    Windows valide, ou ``None`` s'il est valide."""
    if not name.strip():
        return "Le nom ne peut pas être vide."
    bad = sorted({c for c in name if c in _FORBIDDEN_CHARS or ord(c) < 32})
    if bad:
        return "Caractères interdits : " + " ".join(repr(c) for c in bad)
    if name != name.strip() or name.endswith("."):
        return "Le nom ne doit pas commencer/finir par un espace ni finir par un point."
    if name.split(".")[0].lower() in _RESERVED_NAMES:
        return f"« {name} » est un nom réservé par Windows."
    if len(name) > 100:
        return "Le nom est trop long (100 caractères max)."
    return None

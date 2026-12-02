import pandas as pd
import pytest

from trombi_app.excel_import import detect_columns, extract_students, read_table
from trombi_app.text import normalize, sort_key, strip_accents


@pytest.mark.parametrize(
    "headers, expected",
    [
        (["NOM", "Prénom"], ("Prénom", "NOM")),
        (["prenom", "nom"], ("prenom", "nom")),
        (["N° étudiant", "Nom de famille", "Prénom(s)", "Mail"], ("Prénom(s)", "Nom de famille")),
        (["First name", "Last name"], ("First name", "Last name")),
        (["  PRÉNOM  ", " Nom "], ("  PRÉNOM  ", " Nom ")),
        (["Nom de l'étudiant", "Prénom de l'étudiant"], ("Prénom de l'étudiant", "Nom de l'étudiant")),
        (["Colonne A", "Colonne B"], (None, None)),
        (["Prénom", "Groupe"], ("Prénom", None)),
    ],
)
def test_detect_columns(headers, expected):
    assert detect_columns(headers) == expected


def test_extract_students_skips_empty_rows():
    df = pd.DataFrame({"Nom": ["Dupont", None, "  ", "Martin"], "Prénom": ["Léa", None, None, None]})
    assert extract_students(df, "Prénom", "Nom") == [("Léa", "Dupont"), ("", "Martin")]


def test_read_real_excel(tmp_path):
    path = tmp_path / "liste.xlsx"
    pd.DataFrame({"NOM": ["Durand"], "Prénom": ["Élise"], "Numéro": [12345]}).to_excel(path, index=False)
    df = read_table(path)
    first, last = detect_columns(list(df.columns))
    assert extract_students(df, first, last) == [("Élise", "Durand")]


def test_text_helpers():
    assert strip_accents("Émilie Çà ï") == "Emilie Ca i"
    assert normalize(" Prénom(s) ") == "prenoms"
    assert sorted(["Eric", "Émilie", "anne"], key=sort_key) == ["anne", "Émilie", "Eric"]

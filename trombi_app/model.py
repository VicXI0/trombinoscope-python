"""Modèle de données du trombinoscope (aucune dépendance à l'interface).

Organisation sur le disque ::

    trombi/<nom>/projet.pkl        le projet sérialisé (pickle)
    trombi/<nom>/originaux/...     photos d'origine, jamais modifiées
    trombi/<nom>/photos/...        photos recadrées et compressées
"""

from __future__ import annotations

import pickle
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from . import paths
from .text import sort_key

PROJECT_FILE = "projet.pkl"
ORIGINALS_DIR = "originaux"
PHOTOS_DIR = "photos"

# Formats de photo disponibles : libellé -> ratio largeur / hauteur
PHOTO_FORMATS: dict[str, float] = {
    "Portrait 3:4": 3 / 4,
    "Identité 35×45 mm": 35 / 45,
    "Carré 1:1": 1.0,
}
DEFAULT_RATIO = 3 / 4

Box = tuple[int, int, int, int]  # (x, y, largeur, hauteur) en pixels


@dataclass
class Student:
    first_name: str
    last_name: str
    id: str = field(default_factory=lambda: uuid.uuid4().hex)

    @property
    def display_name(self) -> str:
        """« Prénom NOM »."""
        return f"{self.first_name} {self.last_name.upper()}".strip()

    @property
    def sort_key(self) -> tuple[str, str]:
        return (sort_key(self.last_name), sort_key(self.first_name))


@dataclass
class Photo:
    """Une photo importée.

    ``crop`` et ``face`` sont exprimés dans les coordonnées de l'image
    originale *après* redressement EXIF.
    """

    filename: str            # nom du fichier recadré dans photos/
    original_filename: str   # nom du fichier dans originaux/
    crop: Box
    face: Box | None = None  # visage détecté (None si aucun)
    faces_found: int = 0


class TrombiProject:
    # Valeurs par défaut des attributs : utilisées aussi par __setstate__
    # pour compléter un ancien fichier pickle auquel il manque un attribut.
    _DEFAULTS = {
        "students": list,
        "photos": list,
        "assignment": dict,
        "ratio": lambda: DEFAULT_RATIO,
        "columns": lambda: 5,
    }

    def __init__(self, name: str, base_dir: Path | None = None):
        self.name = name
        self.base_dir = Path(base_dir) if base_dir else None
        self.students: list[Student] = []
        self.photos: list[Photo] = []
        # id étudiant -> nom de fichier de la photo associée.
        # Un étudiant absent du dictionnaire reçoit automatiquement la
        # prochaine photo libre (ordre alphabétique), cf. sync_assignment().
        self.assignment: dict[str, str] = {}
        self.ratio: float = DEFAULT_RATIO
        self.columns: int = 5

    # ------------------------------------------------------------ chemins
    @property
    def folder(self) -> Path:
        return (self.base_dir or paths.data_dir()) / self.name

    @property
    def originals_dir(self) -> Path:
        return self.folder / ORIGINALS_DIR

    @property
    def photos_dir(self) -> Path:
        return self.folder / PHOTOS_DIR

    def photo_path(self, photo: Photo) -> Path:
        return self.photos_dir / photo.filename

    def original_path(self, photo: Photo) -> Path:
        return self.originals_dir / photo.original_filename

    # ------------------------------------------------------- sauvegarde
    def save(self) -> Path:
        self.folder.mkdir(parents=True, exist_ok=True)
        target = self.folder / PROJECT_FILE
        tmp = target.with_suffix(".tmp")
        with open(tmp, "wb") as f:
            pickle.dump(self, f)
        tmp.replace(target)  # écriture atomique : pas de fichier à moitié écrit
        return target

    @classmethod
    def load(cls, name: str, base_dir: Path | None = None) -> "TrombiProject":
        folder = (Path(base_dir) if base_dir else paths.data_dir()) / name
        with open(folder / PROJECT_FILE, "rb") as f:
            project = pickle.load(f)
        if not isinstance(project, cls):
            raise TypeError(f"{folder / PROJECT_FILE} ne contient pas un trombinoscope")
        # Le dossier a pu être renommé ou déplacé : on fait confiance au disque.
        project.name = name
        project.base_dir = Path(base_dir) if base_dir else None
        return project

    def __getstate__(self):
        state = self.__dict__.copy()
        state.pop("base_dir", None)  # chemin propre à la machine : non sauvegardé
        return state

    def __setstate__(self, state):
        for attr, factory in self._DEFAULTS.items():
            state.setdefault(attr, factory())
        state.setdefault("base_dir", None)
        self.__dict__.update(state)

    # --------------------------------------------------------- étudiants
    def add_student(self, first_name: str, last_name: str) -> Student:
        student = Student(first_name.strip(), last_name.strip())
        self.students.append(student)
        return student

    def remove_student(self, student: Student) -> None:
        self.students.remove(student)
        self.assignment.pop(student.id, None)

    def sorted_students(self) -> list[Student]:
        return sorted(self.students, key=lambda s: s.sort_key)

    # ------------------------------------------------------------ photos
    def photo_by_filename(self, filename: str) -> Photo | None:
        return next((p for p in self.photos if p.filename == filename), None)

    def remove_photo(self, photo: Photo, delete_files: bool = True) -> None:
        self.photos.remove(photo)
        for sid, fname in list(self.assignment.items()):
            if fname == photo.filename:
                del self.assignment[sid]
        if delete_files:
            for p in (self.photo_path(photo), self.original_path(photo)):
                p.unlink(missing_ok=True)

    # ------------------------------------------------------ association
    def sync_assignment(self) -> None:
        """Nettoie l'association et attribue les photos libres.

        - supprime les entrées vers des étudiants ou photos qui n'existent plus ;
        - chaque étudiant sans photo (dans l'ordre alphabétique) reçoit la
          prochaine photo non utilisée (dans l'ordre alphabétique des fichiers).
        """
        student_ids = {s.id for s in self.students}
        filenames = {p.filename for p in self.photos}
        self.assignment = {
            sid: f for sid, f in self.assignment.items()
            if sid in student_ids and f in filenames
        }
        used = set(self.assignment.values())
        free = sorted((f for f in filenames if f not in used), key=sort_key)
        for student in self.sorted_students():
            if not free:
                break
            if student.id not in self.assignment:
                self.assignment[student.id] = free.pop(0)

    def unassigned_photos(self) -> list[Photo]:
        used = set(self.assignment.values())
        return sorted(
            (p for p in self.photos if p.filename not in used),
            key=lambda p: sort_key(p.filename),
        )

    def slots(self) -> list[tuple[Student | None, Photo | None]]:
        """Cases du trombinoscope, dans l'ordre d'affichage : un étudiant par
        case (avec sa photo ou None), puis les photos non attribuées."""
        self.sync_assignment()
        result: list[tuple[Student | None, Photo | None]] = [
            (s, self.photo_by_filename(self.assignment.get(s.id, "")))
            for s in self.sorted_students()
        ]
        result += [(None, p) for p in self.unassigned_photos()]
        return result

    def swap_slots(self, a: int, b: int) -> None:
        """Échange les photos des cases ``a`` et ``b`` (indices de slots())."""
        slots = self.slots()
        (sa, pa), (sb, pb) = slots[a], slots[b]
        if sa is None and sb is None:
            return  # deux photos libres : rien à échanger
        for student, photo in ((sa, pb), (sb, pa)):
            if student is None:
                continue
            if photo is None:
                self.assignment.pop(student.id, None)
            else:
                self.assignment[student.id] = photo.filename

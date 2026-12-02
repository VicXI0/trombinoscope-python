import pickle

import pytest

from trombi_app.model import PROJECT_FILE, Photo, TrombiProject


@pytest.fixture
def project(tmp_path):
    p = TrombiProject("L3 Info", base_dir=tmp_path)
    p.add_student("Émilie", "Zola")
    p.add_student("Eric", "Abel")
    p.add_student("Zoé", "Martin")
    p.photos = [
        Photo("b.jpg", "b.jpg", (0, 0, 30, 40)),
        Photo("a.jpg", "a.jpg", (0, 0, 30, 40), face=(5, 5, 10, 10), faces_found=1),
    ]
    return p


def test_save_load_roundtrip(project, tmp_path):
    path = project.save()
    assert path == tmp_path / "L3 Info" / PROJECT_FILE
    assert path.exists()

    loaded = TrombiProject.load("L3 Info", base_dir=tmp_path)
    assert loaded.name == project.name
    assert loaded.students == project.students
    assert loaded.photos == project.photos
    assert loaded.ratio == project.ratio


def test_old_pickle_without_new_attribute(project, tmp_path):
    """Un fichier créé avant l'ajout de `columns` se recharge avec la valeur par défaut."""
    state = project.__getstate__()
    del state["columns"]
    obj = TrombiProject.__new__(TrombiProject)
    obj.__dict__.update(state)  # simule un ancien objet
    project.folder.mkdir(parents=True)
    with open(project.folder / PROJECT_FILE, "wb") as f:
        # on écrit l'état sans `columns`, en contournant __getstate__
        pickle.dump(obj, f)
    loaded = TrombiProject.load("L3 Info", base_dir=tmp_path)
    assert loaded.columns == 5


def test_default_assignment_is_alphabetical(project):
    slots = project.slots()
    names = [s.display_name for s, _ in slots if s]
    assert names == ["Eric ABEL", "Zoé MARTIN", "Émilie ZOLA"]
    # Abel reçoit a.jpg, Martin b.jpg, Zola aucune photo
    assert [p.filename if p else None for _, p in slots] == ["a.jpg", "b.jpg", None]


def test_swap_with_empty_slot(project):
    project.swap_slots(0, 2)  # Abel <-> Zola (vide)
    slots = project.slots()
    assert slots[0][1] is None
    assert slots[2][1].filename == "a.jpg"


def test_remove_photo_and_student_cleans_assignment(project):
    project.sync_assignment()
    abel = project.sorted_students()[0]
    project.remove_photo(project.photo_by_filename("a.jpg"), delete_files=False)
    assert abel.id not in project.assignment or project.assignment[abel.id] != "a.jpg"
    project.remove_student(abel)
    assert abel.id not in project.assignment

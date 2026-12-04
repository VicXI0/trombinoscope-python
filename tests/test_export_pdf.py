import re

from PIL import Image

from trombi_app.export_pdf import export_pdf
from trombi_app.model import Photo, TrombiProject


def count_pages(path):
    return len(re.findall(rb"/Type\s*/Page\b", path.read_bytes()))


def make_project(tmp_path, n_students, n_photos):
    project = TrombiProject("Test", base_dir=tmp_path)
    project.photos_dir.mkdir(parents=True)
    for i in range(n_photos):
        name = f"p{i:02}.jpg"
        Image.new("RGB", (300, 400), "gray").save(project.photos_dir / name)
        project.photos.append(Photo(name, name, (0, 0, 300, 400)))
    for i in range(n_students):
        project.add_student(f"Prénom{i}", f"Nom{i:02}")
    return project


def test_export_pdf_one_page(tmp_path):
    project = make_project(tmp_path, 3, 2)
    out = export_pdf(project, tmp_path / "t.pdf", "L3 Info", columns=3)
    assert out.read_bytes().startswith(b"%PDF")
    assert count_pages(out) == 1


def test_export_pdf_several_pages(tmp_path):
    # 5 colonnes en 3:4 : 4 lignes sur la 1re page (titre) donc 40 étudiants = 2 pages
    project = make_project(tmp_path, 40, 10)
    out = export_pdf(project, tmp_path / "t.pdf", "L3 Info", columns=5)
    assert count_pages(out) == 2


def test_export_pdf_one_column_fits(tmp_path):
    # avec 1 colonne la photo est au maximum : elle doit tenir sous le titre
    project = make_project(tmp_path, 2, 2)
    out = export_pdf(project, tmp_path / "t.pdf", "Test", columns=1)
    assert count_pages(out) == 2


def test_export_pdf_no_student(tmp_path):
    project = make_project(tmp_path, 0, 0)
    out = export_pdf(project, tmp_path / "t.pdf", "Vide")
    assert count_pages(out) == 1

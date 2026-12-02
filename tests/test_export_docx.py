import pytest
from docx import Document
from PIL import Image

from trombi_app.export_docx import MARGIN, PAGE_H, PAGE_W, TITLE_HEIGHT, export_docx, photo_size
from trombi_app.model import Photo, TrombiProject


@pytest.mark.parametrize("columns", range(1, 11))
@pytest.mark.parametrize("ratio", [3 / 4, 35 / 45, 1.0])
def test_photo_size_fits_page(columns, ratio):
    w, h = photo_size(columns, ratio)
    assert w * columns <= PAGE_W - 2 * MARGIN
    assert h <= PAGE_H - 2 * MARGIN - TITLE_HEIGHT
    assert w / h == pytest.approx(ratio)


def test_export_docx(tmp_path):
    project = TrombiProject("Test", base_dir=tmp_path)
    project.photos_dir.mkdir(parents=True)
    for name in ("a.jpg", "b.jpg"):
        Image.new("RGB", (300, 400), "gray").save(project.photos_dir / name)
        project.photos.append(Photo(name, name, (0, 0, 300, 400)))
    for first, last in [("Léa", "Durand"), ("Hugo", "Bernard"), ("Inès", "Petit")]:
        project.add_student(first, last)

    out = export_docx(project, tmp_path / "trombi.docx", "L3 Info", columns=2)
    doc = Document(out)
    assert doc.paragraphs[0].text == "L3 Info"
    table = doc.tables[0]
    assert len(table.rows) == 2 and len(table.columns) == 2
    texts = [c.text for row in table.rows for c in row.cells]
    assert "Hugo BERNARD" in texts[0]           # ordre alphabétique
    assert "(pas de photo)" in texts[2]         # 3 étudiants, 2 photos
    assert len(doc.inline_shapes) == 2

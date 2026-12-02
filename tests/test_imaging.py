import numpy as np
import pytest
from PIL import Image

from trombi_app.imaging import (
    MAX_BYTES,
    crop_around_face,
    default_crop,
    import_photo,
    load_oriented,
)


def inside(box, w, h):
    x, y, bw, bh = box
    return x >= 0 and y >= 0 and x + bw <= w and y + bh <= h


@pytest.mark.parametrize("ratio", [3 / 4, 35 / 45, 1.0])
@pytest.mark.parametrize(
    "img, face",
    [
        ((4000, 3000), (1800, 1000, 400, 400)),   # visage au centre
        ((4000, 3000), (0, 0, 500, 500)),         # visage collé en haut à gauche
        ((4000, 3000), (3500, 2500, 500, 500)),   # visage collé en bas à droite
        ((600, 800), (50, 50, 500, 500)),         # gros plan : le cadre doit rétrécir
    ],
)
def test_crop_around_face(img, face, ratio):
    w, h = img
    box = crop_around_face(face, w, h, ratio)
    assert inside(box, w, h)
    assert box[2] / box[3] == pytest.approx(ratio, abs=0.01)
    # le centre du visage est dans le cadre
    cx, cy = face[0] + face[2] / 2, face[1] + face[3] / 2
    assert box[0] <= cx <= box[0] + box[2] and box[1] <= cy <= box[1] + box[3]


@pytest.mark.parametrize("size", [(4000, 3000), (3000, 4000), (500, 500)])
def test_default_crop(size):
    box = default_crop(*size, 3 / 4)
    assert inside(box, *size)
    assert box[2] / box[3] == pytest.approx(3 / 4, abs=0.01)


def test_import_photo_exif_and_size(tmp_path):
    # image de bruit (incompressible) 4000×3000 avec EXIF orientation = 6 (90°)
    rng = np.random.default_rng(0)
    img = Image.fromarray(rng.integers(0, 255, (3000, 4000, 3), dtype=np.uint8))
    exif = Image.Exif()
    exif[0x0112] = 6
    src = tmp_path / "IMG_0001.JPG"
    img.save(src, exif=exif, quality=95)

    oriented = load_oriented(src)
    assert oriented.size == (3000, 4000)  # redressée en portrait

    photo = import_photo(src, tmp_path / "orig", tmp_path / "photos", 3 / 4)
    assert (tmp_path / "orig" / "IMG_0001.jpg").exists()
    out = tmp_path / "photos" / photo.filename
    assert out.stat().st_size <= MAX_BYTES
    assert photo.faces_found == 0  # du bruit : pas de visage

    # un second import du même fichier ne l'écrase pas
    photo2 = import_photo(src, tmp_path / "orig", tmp_path / "photos", 3 / 4)
    assert photo2.filename != photo.filename

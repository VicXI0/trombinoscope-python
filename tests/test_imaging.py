from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageOps

from trombi_app.imaging import (
    MAX_BYTES,
    crop_around_face,
    default_crop,
    detect_faces,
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
        ((4000, 3000), (1800, 1000, 400, 400)),  # visage au centre
        ((4000, 3000), (0, 0, 500, 500)),  # visage collé en haut à gauche
        ((4000, 3000), (3500, 2500, 500, 500)),  # visage collé en bas à droite
        ((600, 800), (50, 50, 500, 500)),  # gros plan : le cadre doit rétrécir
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
    # image de bruit (incompressible) 4000x3000 avec EXIF orientation = 6 (90°)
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


# vraies photos de la promo, dans photos_test/ (hors git à cause du RGPD)
# si le dossier n'est pas là, les tests de détection sont ignorés
PHOTOS = sorted((Path(__file__).parent.parent / "photos_test").glob("*.jpg"))


@pytest.fixture(scope="module")
def face():
    if not PHOTOS:
        pytest.skip("pas de photos dans photos_test/")
    with Image.open(PHOTOS[0]) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
    x, y, w, h = detect_faces(im)[0]
    # carré autour du visage avec un peu de marge (comme l'ancienne photo 512x512)
    side = int(max(w, h) * 1.6)
    cx, cy = x + w // 2, y + h // 2
    return im.crop((cx - side // 2, cy - side // 2, cx + side // 2, cy + side // 2)).resize((512, 512))


def phone_like(face, bg, scale, offset, size=(1500, 2000)):
    # visage plus petit au milieu d'une grande photo, comme une photo prise de loin
    canvas = Image.new("RGB", size, bg)
    canvas.paste(face.resize((round(512 * scale), round(512 * scale))), offset)
    return canvas


def test_detect_small_face_on_plain_background(face):
    # bug trouvé : avec equalizeHist dès le début et minSize = 1/8, 0 visage ici
    assert len(detect_faces(phone_like(face, (70, 70, 70), 1.8, (300, 600)))) == 1


def test_detect_dark_photo(face):
    dark = Image.eval(phone_like(face, (40, 60, 90), 2.2, (190, 300)), lambda v: v // 5)
    assert len(detect_faces(dark)) == 1


def test_detect_two_faces_biggest_first(face):
    img = Image.new("RGB", (2400, 1600), (90, 90, 110))
    img.paste(face.resize((1000, 1000)), (100, 300))
    img.paste(face.resize((700, 700)), (1500, 500))
    faces = detect_faces(img)
    assert len(faces) == 2
    assert faces[0][0] < 1200  # le plus grand (à gauche) en premier

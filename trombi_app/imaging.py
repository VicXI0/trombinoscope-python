import io
import shutil
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from . import paths
from .model import Photo

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
MAX_BYTES = 400_000
MAX_HEIGHT = 1200
DETECTION_SIZE = 800

# réglages du cadre (trouvés en testant)
FACE_HEIGHT_FACTOR = 2.4
FACE_WIDTH_FACTOR = 1.8
FACE_CENTER_Y = 0.42  # visage à 42% du haut


def is_image(path):
    return path.suffix.lower() in IMAGE_EXTENSIONS


def load_oriented(path):
    # exif_transpose sinon les photos de téléphone sont couchées
    with Image.open(path) as img:
        img = ImageOps.exif_transpose(img)
        return img.convert("RGB")


@lru_cache(maxsize=1)
def _classifier():
    classifier = cv2.CascadeClassifier(str(paths.haarcascade_path()))
    if classifier.empty():
        raise RuntimeError(f"Classifieur introuvable : {paths.haarcascade_path()}")
    return classifier


def detect_faces(img):
    scale = min(1.0, DETECTION_SIZE / max(img.size))
    small = img if scale == 1.0 else img.resize(
        (round(img.width * scale), round(img.height * scale)), Image.Resampling.BILINEAR
    )
    gray = cv2.cvtColor(np.asarray(small), cv2.COLOR_RGB2GRAY)
    # visage d'au moins 1/12 de l'image (avec 1/8 on ratait les photos prises de loin)
    min_side = max(30, min(gray.shape) // 12)
    faces = _classifier().detectMultiScale(
        gray, scaleFactor=1.1, minNeighbors=5, minSize=(min_side, min_side)
    )
    if len(faces) == 0:
        # 2e essai avec le contraste égalisé (photos sombres). Pas dès le début :
        # sur un fond uni, equalizeHist faisait rater des visages bien visibles.
        # minNeighbors plus grand car cette passe donne plus de faux visages.
        faces = _classifier().detectMultiScale(
            cv2.equalizeHist(gray), scaleFactor=1.1, minNeighbors=7, minSize=(min_side, min_side)
        )
    boxes = [
        (round(x / scale), round(y / scale), round(w / scale), round(h / scale))
        for (x, y, w, h) in faces
    ]
    return sorted(boxes, key=lambda b: b[2] * b[3], reverse=True)


def _place(cx, cy_top, w, h, img_w, img_h, ratio):
    # réduit le cadre s'il est plus grand que l'image puis le recale dedans
    shrink = min(1.0, img_w / w, img_h / h)
    h = h * shrink
    w = h * ratio
    h_i = min(img_h, round(h))
    w_i = min(img_w, round(h_i * ratio))
    x = round(cx - w_i / 2)
    y = round(cy_top)
    x = max(0, min(x, img_w - w_i))
    y = max(0, min(y, img_h - h_i))
    return (x, y, w_i, h_i)


def crop_around_face(face, img_w, img_h, ratio):
    fx, fy, fw, fh = face
    h = fh * FACE_HEIGHT_FACTOR
    w = h * ratio
    if w < fw * FACE_WIDTH_FACTOR:
        w = fw * FACE_WIDTH_FACTOR
        h = w / ratio
    cx = fx + fw / 2
    cy = fy + fh / 2
    shrink = min(1.0, img_w / w, img_h / h)
    return _place(cx, cy - h * shrink * FACE_CENTER_Y, w, h, img_w, img_h, ratio)


def default_crop(img_w, img_h, ratio):
    # pas de visage : le plus grand cadre possible, un peu vers le haut
    h = min(img_h, img_w / ratio)
    w = h * ratio
    return _place(img_w / 2, (img_h - h) * 0.3, w, h, img_w, img_h, ratio)


def auto_crop(img, ratio):
    # si plusieurs visages on prend le plus grand
    faces = detect_faces(img)
    if faces:
        return crop_around_face(faces[0], img.width, img.height, ratio), faces[0], len(faces)
    return default_crop(img.width, img.height, ratio), None, 0


def recrop_for_ratio(photo, img_w, img_h, ratio):
    if photo.face:
        return crop_around_face(photo.face, img_w, img_h, ratio)
    x, y, w, h = photo.crop
    return _place(x + w / 2, y, h * ratio, h, img_w, img_h, ratio)


def encode_jpeg(img, max_bytes=MAX_BYTES):
    # on baisse la qualité, et si ça suffit pas on réduit l'image
    if img.height > MAX_HEIGHT:
        img = img.resize(
            (round(img.width * MAX_HEIGHT / img.height), MAX_HEIGHT), Image.Resampling.LANCZOS
        )
    while True:
        for quality in range(90, 49, -5):
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=quality, optimize=True, progressive=True)
            if buf.tell() <= max_bytes:
                return buf.getvalue()
        img = img.resize(
            (max(1, round(img.width * 0.8)), max(1, round(img.height * 0.8))),
            Image.Resampling.LANCZOS,
        )


def render_crop(original, crop, out_path):
    x, y, w, h = crop
    data = encode_jpeg(original.crop((x, y, x + w, y + h)))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data)


def _unique_stem(stem, ext, originals_dir, photos_dir):
    candidate, i = stem, 1
    while (originals_dir / f"{candidate}{ext}").exists() or (photos_dir / f"{candidate}.jpg").exists():
        candidate = f"{stem}_{i}"
        i += 1
    return candidate


def import_photo(src, originals_dir, photos_dir, ratio):
    src = Path(src)
    original = load_oriented(src)
    ext = src.suffix.lower()
    stem = _unique_stem(src.stem, ext, originals_dir, photos_dir)
    originals_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, originals_dir / f"{stem}{ext}")

    crop, face, count = auto_crop(original, ratio)
    render_crop(original, crop, photos_dir / f"{stem}.jpg")
    return Photo(
        filename=f"{stem}.jpg",
        original_filename=f"{stem}{ext}",
        crop=crop,
        face=face,
        faces_found=count,
    )

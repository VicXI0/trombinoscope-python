"""Traitement des photos : redressement EXIF, détection de visage, recadrage,
compression. Aucune dépendance à Qt : tout est testable avec pytest."""

from __future__ import annotations

import io
import shutil
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps

from . import paths
from .model import Box, Photo

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
MAX_BYTES = 400_000      # taille cible maximale des photos recadrées
MAX_HEIGHT = 1200        # hauteur max en pixels (largement assez pour un Word)
DETECTION_SIZE = 800     # l'image est réduite à ce côté max pour la détection

# Proportions du cadre par rapport au visage détecté
FACE_HEIGHT_FACTOR = 2.4  # hauteur du cadre = 2,4 × hauteur du visage
FACE_WIDTH_FACTOR = 1.8   # largeur minimale = 1,8 × largeur du visage
FACE_CENTER_Y = 0.42      # le centre du visage est à 42 % du haut du cadre


def is_image(path: Path) -> bool:
    return path.suffix.lower() in IMAGE_EXTENSIONS


def load_oriented(path: str | Path) -> Image.Image:
    """Ouvre une image et applique l'orientation EXIF (photos de téléphone)."""
    with Image.open(path) as img:
        img = ImageOps.exif_transpose(img)
        return img.convert("RGB")


@lru_cache(maxsize=1)
def _classifier() -> cv2.CascadeClassifier:
    classifier = cv2.CascadeClassifier(str(paths.haarcascade_path()))
    if classifier.empty():
        raise RuntimeError(f"Classifieur introuvable : {paths.haarcascade_path()}")
    return classifier


def detect_faces(img: Image.Image) -> list[Box]:
    """Visages détectés, du plus grand au plus petit, en coordonnées de ``img``."""
    scale = min(1.0, DETECTION_SIZE / max(img.size))
    small = img if scale == 1.0 else img.resize(
        (round(img.width * scale), round(img.height * scale)), Image.Resampling.BILINEAR
    )
    gray = cv2.cvtColor(np.asarray(small), cv2.COLOR_RGB2GRAY)
    gray = cv2.equalizeHist(gray)  # améliore la détection sur les photos sombres
    min_side = max(30, min(gray.shape) // 8)
    faces = _classifier().detectMultiScale(
        gray, scaleFactor=1.1, minNeighbors=5, minSize=(min_side, min_side)
    )
    boxes = [
        (round(x / scale), round(y / scale), round(w / scale), round(h / scale))
        for (x, y, w, h) in faces
    ]
    return sorted(boxes, key=lambda b: b[2] * b[3], reverse=True)


def _place(cx: float, cy_top: float, w: float, h: float, img_w: int, img_h: int,
           ratio: float) -> Box:
    """Réduit (w, h) pour tenir dans l'image en gardant le ratio, puis place le
    cadre (cx = centre horizontal, cy_top = bord haut souhaité) sans dépasser."""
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


def crop_around_face(face: Box, img_w: int, img_h: int, ratio: float) -> Box:
    """Cadre au bon ratio (largeur/hauteur) englobant le visage avec une marge."""
    fx, fy, fw, fh = face
    h = fh * FACE_HEIGHT_FACTOR
    w = h * ratio
    if w < fw * FACE_WIDTH_FACTOR:  # format très « large » : on part de la largeur
        w = fw * FACE_WIDTH_FACTOR
        h = w / ratio
    cx = fx + fw / 2
    cy = fy + fh / 2
    shrink = min(1.0, img_w / w, img_h / h)
    return _place(cx, cy - h * shrink * FACE_CENTER_Y, w, h, img_w, img_h, ratio)


def default_crop(img_w: int, img_h: int, ratio: float) -> Box:
    """Sans visage : le plus grand cadre au bon ratio, centré horizontalement
    et plutôt vers le haut (là où se trouve généralement la tête)."""
    h = min(img_h, img_w / ratio)
    w = h * ratio
    return _place(img_w / 2, (img_h - h) * 0.3, w, h, img_w, img_h, ratio)


def auto_crop(img: Image.Image, ratio: float) -> tuple[Box, Box | None, int]:
    """Renvoie (cadre, visage retenu ou None, nombre de visages détectés).
    S'il y a plusieurs visages, on garde le plus grand (le plus proche)."""
    faces = detect_faces(img)
    if faces:
        return crop_around_face(faces[0], img.width, img.height, ratio), faces[0], len(faces)
    return default_crop(img.width, img.height, ratio), None, 0


def recrop_for_ratio(photo: Photo, img_w: int, img_h: int, ratio: float) -> Box:
    """Nouveau cadre quand on change le format du trombinoscope."""
    if photo.face:
        return crop_around_face(photo.face, img_w, img_h, ratio)
    x, y, w, h = photo.crop  # on garde le centre et la hauteur
    return _place(x + w / 2, y, h * ratio, h, img_w, img_h, ratio)


def encode_jpeg(img: Image.Image, max_bytes: int = MAX_BYTES) -> bytes:
    """Encode en JPEG sous ``max_bytes`` : on baisse d'abord la qualité, puis
    on réduit la taille de l'image si cela ne suffit pas."""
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


def render_crop(original: Image.Image, crop: Box, out_path: Path) -> None:
    """Découpe ``crop`` dans l'original et l'écrit, compressé, dans ``out_path``."""
    x, y, w, h = crop
    data = encode_jpeg(original.crop((x, y, x + w, y + h)))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(data)


def _unique_stem(stem: str, ext: str, originals_dir: Path, photos_dir: Path) -> str:
    candidate, i = stem, 1
    while (originals_dir / f"{candidate}{ext}").exists() or (photos_dir / f"{candidate}.jpg").exists():
        candidate = f"{stem}_{i}"
        i += 1
    return candidate


def import_photo(src: Path, originals_dir: Path, photos_dir: Path, ratio: float) -> Photo:
    """Importe une photo : copie de l'original, recadrage auto, compression."""
    src = Path(src)
    original = load_oriented(src)  # lève une exception si ce n'est pas une image
    ext = src.suffix.lower()
    stem = _unique_stem(src.stem, ext, originals_dir, photos_dir)
    originals_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, originals_dir / f"{stem}{ext}")  # original intact (EXIF compris)

    crop, face, count = auto_crop(original, ratio)
    render_crop(original, crop, photos_dir / f"{stem}.jpg")
    return Photo(
        filename=f"{stem}.jpg",
        original_filename=f"{stem}{ext}",
        crop=crop,
        face=face,
        faces_found=count,
    )

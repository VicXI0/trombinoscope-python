# Bonus : export PDF.
# On dessine chaque page A4 comme une image avec Pillow, puis Pillow sait enregistrer
# plusieurs images dans un seul PDF. Pas de nouvelle dépendance, et pas besoin de Qt.
# Inconvénient : le texte est une image (on ne peut pas le sélectionner dans le PDF).
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .export_docx import MARGIN, NAME_HEIGHT, PAGE_H, PAGE_W, TITLE_HEIGHT, photo_size

DPI = 150  # suffisant pour imprimer des petites photos


def px(value_cm):
    return round(value_cm / 2.54 * DPI)


def _font(size, bold=False):
    # arial sous Windows / Mac, DejaVu sous Linux, sinon la police de Pillow
    names = ["arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf"] if bold else \
        ["arial.ttf", "Arial.ttf", "DejaVuSans.ttf"]
    for name in names:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


def _centered(draw, cx, y, parts):
    # parts = [(texte, police), ...] écrits à la suite, centrés sur cx
    total = sum(draw.textlength(text, font=font) for text, font in parts)
    x = cx - total / 2
    for text, font in parts:
        draw.text((x, y), text, font=font, fill="black")
        x += draw.textlength(text, font=font)


def export_pdf(project, path, title, columns=None, include_date=True):
    columns = columns or project.columns
    path = Path(path)
    slots = [(s, p) for s, p in project.slots() if s is not None]

    img_w, img_h = photo_size(columns, project.ratio)
    col_w = (PAGE_W - 2 * MARGIN) / columns
    row_h = img_h + NAME_HEIGHT  # même calcul que pour le Word
    name_size = px(0.35 if columns <= 5 else 0.3 if columns <= 7 else 0.25)
    regular, bold = _font(name_size), _font(name_size, bold=True)

    pages = []
    draw = None
    y = 0.0

    def new_page():
        page = Image.new("RGB", (px(PAGE_W), px(PAGE_H)), "white")
        pages.append(page)
        return ImageDraw.Draw(page), MARGIN

    for i, (student, photo) in enumerate(slots):
        col = i % columns
        if col == 0:
            # nouvelle ligne : on change de page si elle ne rentre pas
            if draw is None or y + row_h > PAGE_H - MARGIN + 1e-6:
                draw, y = new_page()
                if len(pages) == 1:
                    y = _draw_title(draw, title, len(slots), include_date)
            row_y = y
            y += row_h

        cx = MARGIN + col * col_w + col_w / 2
        box = (px(cx - img_w / 2), px(row_y), px(cx + img_w / 2), px(row_y + img_h))
        if photo is not None and project.photo_path(photo).exists():
            with Image.open(project.photo_path(photo)) as im:
                im = im.convert("RGB").resize((box[2] - box[0], box[3] - box[1]), Image.Resampling.LANCZOS)
                pages[-1].paste(im, box[:2])
        else:
            draw.rectangle(box, fill="#eeeeee", outline="#cccccc")
            _centered(draw, px(cx), (box[1] + box[3]) / 2 - name_size / 2, [("(pas de photo)", regular)])

        # nom sous la photo, sur 2 lignes si trop large pour la colonne
        first, last = student.first_name, student.last_name.upper()
        name_y = box[3] + px(0.15)
        width = draw.textlength(f"{first} ", font=regular) + draw.textlength(last, font=bold)
        if width <= px(col_w) - px(0.2):
            _centered(draw, px(cx), name_y, [(f"{first} ", regular), (last, bold)])
        else:
            _centered(draw, px(cx), name_y, [(first, regular)])
            _centered(draw, px(cx), name_y + name_size * 1.15, [(last, bold)])

    if not pages:  # aucun étudiant : juste le titre
        draw, _ = new_page()
        _draw_title(draw, title, 0, include_date)

    path.parent.mkdir(parents=True, exist_ok=True)
    pages[0].save(path, "PDF", resolution=DPI, save_all=True, append_images=pages[1:])
    return path


def _draw_title(draw, title, count, include_date):
    # renvoie la position y (en cm) où commence le tableau
    title_font = _font(px(0.6), bold=True)
    _centered(draw, px(PAGE_W / 2), px(MARGIN), [(title, title_font)])
    if include_date:
        sub = f"{count} étudiants - {date.today():%d/%m/%Y}"
        sub_font = _font(px(0.32))
        w = draw.textlength(sub, font=sub_font)
        draw.text((px(PAGE_W / 2) - w / 2, px(MARGIN + 1.0)), sub, font=sub_font, fill="#777777")
    return MARGIN + TITLE_HEIGHT

"""Export du trombinoscope en document Word (.docx) avec python-docx."""

from __future__ import annotations

from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from .model import TrombiProject

PAGE_W, PAGE_H = 21.0, 29.7     # A4 portrait, en cm
MARGIN = 1.5                    # marges de la page, en cm
CELL_PADDING = 0.25             # marge intérieure gauche + droite d'une case, en cm
TITLE_HEIGHT = 2.5              # place réservée au titre sur la 1re page, en cm
NAME_HEIGHT = 1.0               # place réservée au nom sous la photo, en cm


def photo_size(columns: int, ratio: float) -> tuple[float, float]:
    """Taille (largeur, hauteur) des photos en cm.

    Largeur utile = page − 2 marges ; chaque colonne en reçoit 1/N ; la photo
    occupe la colonne moins la marge intérieure. La hauteur découle du ratio.
    Si une ligne ne tient pas sur une page (peu de colonnes), on limite la
    hauteur et on recalcule la largeur.
    """
    usable_w = PAGE_W - 2 * MARGIN
    usable_h = PAGE_H - 2 * MARGIN - TITLE_HEIGHT
    width = usable_w / columns - CELL_PADDING
    height = width / ratio
    max_height = usable_h - NAME_HEIGHT
    if height > max_height:
        height = max_height
        width = height * ratio
    return width, height


def _keep_row_together(row) -> None:
    """Empêche Word de couper une ligne du tableau entre deux pages.
    python-docx n'expose pas cette option : on ajoute <w:cantSplit/> au XML."""
    tr_pr = row._tr.get_or_add_trPr()
    cant_split = OxmlElement("w:cantSplit")
    tr_pr.append(cant_split)


def _set_cell_margins(table, left_right_cm: float) -> None:
    """Marges intérieures des cases (pas d'API python-docx non plus)."""
    tbl_pr = table._tbl.tblPr
    margins = OxmlElement("w:tblCellMar")
    for side in ("left", "right"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:w"), str(round(left_right_cm / 2 * 567)))  # 1 cm = 567 twips
        el.set(qn("w:type"), "dxa")
        margins.append(el)
    tbl_pr.append(margins)


def export_docx(project: TrombiProject, path: str | Path, title: str,
                columns: int | None = None, include_date: bool = True) -> Path:
    columns = columns or project.columns
    path = Path(path)
    doc = Document()

    section = doc.sections[0]
    section.orientation = WD_ORIENT.PORTRAIT
    section.page_width, section.page_height = Cm(PAGE_W), Cm(PAGE_H)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(section, side, Cm(MARGIN))

    heading = doc.add_heading(title, level=1)
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if include_date:
        sub = doc.add_paragraph(f"{len(project.students)} étudiants — {date.today():%d/%m/%Y}")
        sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
        sub.runs[0].font.size = Pt(9)
        sub.runs[0].font.color.rgb = RGBColor(0x77, 0x77, 0x77)

    # seules les cases avec un étudiant sont exportées
    slots = [(s, p) for s, p in project.slots() if s is not None]
    rows = max(1, -(-len(slots) // columns))  # division arrondie au supérieur
    table = doc.add_table(rows=rows, cols=columns)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    _set_cell_margins(table, CELL_PADDING)

    col_width = Cm((PAGE_W - 2 * MARGIN) / columns)
    img_w, img_h = photo_size(columns, project.ratio)
    name_size = Pt(10 if columns <= 5 else 8 if columns <= 7 else 7)

    for row in table.rows:
        _keep_row_together(row)
    for col in table.columns:
        col.width = col_width
    for i, (student, photo) in enumerate(slots):
        cell = table.cell(i // columns, i % columns)
        cell.width = col_width  # Word lit la largeur sur chaque case, pas sur la colonne
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.TOP
        pic_par = cell.paragraphs[0]
        pic_par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pic_par.paragraph_format.space_after = Pt(2)
        if photo is not None and project.photo_path(photo).exists():
            pic_par.add_run().add_picture(
                str(project.photo_path(photo)), width=Cm(img_w), height=Cm(img_h)
            )
        else:
            run = pic_par.add_run("(pas de photo)")
            run.font.size = Pt(8)
            run.font.color.rgb = RGBColor(0x99, 0x99, 0x99)
        name_par = cell.add_paragraph()
        name_par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        name_par.paragraph_format.space_after = Pt(8)
        first = name_par.add_run(student.first_name + " ")
        last = name_par.add_run(student.last_name.upper())
        last.bold = True
        for run in (first, last):
            run.font.size = name_size
    # cases restantes de la dernière ligne : largeur fixée aussi
    for j in range(len(slots), rows * columns):
        table.cell(j // columns, j % columns).width = col_width

    path.parent.mkdir(parents=True, exist_ok=True)
    doc.save(path)
    return path

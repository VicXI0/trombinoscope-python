"""Génère l'icône de l'application (trombi_app/assets/icon.png et icon.ico).

À lancer une fois : `uv run build/make_icon.py`. Les fichiers produits sont
commités, ce script n'est pas nécessaire à la compilation.
"""

from pathlib import Path

from PIL import Image, ImageDraw

ASSETS = Path(__file__).resolve().parent.parent / "trombi_app" / "assets"
SIZE = 256
COLORS = ["#e76f51", "#2a9d8f", "#e9c46a", "#457b9d"]


def draw() -> Image.Image:
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((8, 8, SIZE - 8, SIZE - 8), radius=40, fill="#264653")
    # grille 2×2 de « portraits » : tête + épaules
    cell, pad = 104, 16
    for i, color in enumerate(COLORS):
        x0 = 24 + (i % 2) * (cell + pad)
        y0 = 24 + (i // 2) * (cell + pad)
        d.rounded_rectangle((x0, y0, x0 + cell, y0 + cell), radius=14, fill=color)
        cx = x0 + cell / 2
        d.ellipse((cx - 20, y0 + 18, cx + 20, y0 + 58), fill="#fdf0d5")
        d.pieslice((cx - 38, y0 + 64, cx + 38, y0 + 140), 180, 360, fill="#fdf0d5")
    return img


if __name__ == "__main__":
    ASSETS.mkdir(parents=True, exist_ok=True)
    icon = draw()
    icon.save(ASSETS / "icon.png")
    icon.save(ASSETS / "icon.ico", sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("Icône écrite dans", ASSETS)

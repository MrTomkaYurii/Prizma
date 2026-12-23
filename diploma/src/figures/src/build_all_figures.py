"""Генерує обидва комплекти рисунків записки (600 dpi):
- diploma/src/figures/acad_color/ — академічні кольорові (для репозиторію / кольорового друку)
- diploma/src/figures/acad_gray/  — ідеальні сірі (для чорно-білого друку)
Також синхронізує acad_color/ → acad/ і обробляє скріншоти інтерфейсу.

Запуск: C:\\prizma\\.venv\\Scripts\\python.exe diploma/src/figures/src/build_all_figures.py
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageEnhance

SRC = Path(__file__).resolve().parent
FIGS = SRC.parent
SCHEMES = SRC / "base" / "acad" / "schemes.py"
MAIN = SRC / "figs.py"


def run_theme(theme: str, out_dir: str):
    env = os.environ.copy()
    env["PRIZMA_FIG_THEME"] = theme
    env["PRIZMA_FIG_OUT"] = out_dir
    for script in (SCHEMES, MAIN):
        subprocess.run([sys.executable, str(script)], env=env, check=True)


def main():
    run_theme("color", "acad_color")
    run_theme("gray", "acad_gray")

    for name in ("3_screen_news.png", "3_screen_sources.png"):
        src = FIGS / "acad" / name
        if src.exists():
            shutil.copy2(src, FIGS / "acad_color" / name)
            img = Image.open(src).convert("L")
            img = ImageEnhance.Contrast(img).enhance(1.12)
            img.save(FIGS / "acad_gray" / name, dpi=(300, 300))

    for f in (FIGS / "acad_color").glob("*.png"):
        shutil.copy2(f, FIGS / "acad" / f.name)

    print("OK: acad_color, acad_gray, acad оновлено.")


if __name__ == "__main__":
    main()

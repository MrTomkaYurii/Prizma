"""Повне збирання версій записки з Word-файлу автора — одна команда.

Вихідний файл — завжди Word автора (`ДИПЛОМ/1_Записка_SQI-L_<дата>.docx`): усі ручні правки автора в ньому
зберігаються, скрипти лише додають перелічене нижче. Тому повторна генерація не стирає ручних правок —
достатньо, щоб автор правив саме цей файл.

Кроки:
  1. accept_all.py   — прийняти всі правки рецензування;
  2. fix_text.py     — перелік джерел («N.», власні публікації, порядок за першою згадкою), «де …» одним абзацом,
                       дрібні правки за зразком кафедри (ідемпотентно);
  3. figswap.py gray — рисунки для чорно-білого друку;
  4. floats.py       — текст заповнює порожнє місце над рисунком чи таблицею, що переїхали на нову сторінку;
     tables_split.py —таблиці без порожніх місць, «Продовження таблиці …» (за макетом PDF);
     потім ще раз floats.py --keep-splits і tables_split.py (порожнечі, що з'являються після розбиття таблиць);
  5. figswap.py color — електронна версія з тим самим макетом;
  6. PDF (LibreOffice) → counts.py (обсяг в анотаціях і вступі) → tocfix.py (сторінки змісту) → PDF;
  7. робочий файл автора: кроки 1–2 і обсяг з кроку 6 (без розрізання таблиць — його далі правлять у Word).

    python make_versions.py ДИПЛОМ/1_Записка_SQI-L_2026-12-07.docx ДИПЛОМ [--pptx ДИПЛОМ/3_Презентація….pptx]

Виходи в теці (друга змінна): `<назва>_друк_сірі.docx/.pdf`, `<назва>_електронна_кольорові.docx/.pdf` і
оновлений робочий `<назва>.docx` (копію «до» скрипт кладе в `_history/`).
"""
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable
SOFFICE = r"C:\Program Files\LibreOffice\program\soffice.exe"


def run(*args):
    print("»", " ".join(str(a) for a in args[1:3]))
    r = subprocess.run([PY, *map(str, args)], cwd=HERE, capture_output=True, text=True, encoding="utf-8")
    print(r.stdout.strip())
    if r.returncode:
        print(r.stderr)
        raise SystemExit(f"помилка на кроці {args[0]}")
    return r.stdout


def pdf(docx_path, outdir):
    subprocess.run([SOFFICE, "--headless", "--convert-to", "pdf", "--outdir", str(outdir), str(docx_path)],
                   check=True, capture_output=True, timeout=900)
    return Path(outdir) / (Path(docx_path).stem + ".pdf")


def main(src, outdir, pptx=None):
    src, outdir = Path(src), Path(outdir)
    stem = src.stem
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        run("accept_all.py", src, t / "acc.docx")
        run("fix_text.py", t / "acc.docx", t / "fixed.docx", "--repo")
        run("figswap.py", t / "fixed.docx", t / "gray0.docx", "gray")
        run("floats.py", t / "gray0.docx", t / "gray1.docx")
        run("tables_split.py", t / "gray1.docx", t / "gray2.docx")
        run("floats.py", t / "gray2.docx", t / "gray3.docx", "--keep-splits")   # порожнечі після розбиття таблиць
        run("tables_split.py", t / "gray3.docx", t / "gray.docx")
        run("fix_text.py", t / "gray.docx", t / "gray.docx", "--repo")           # контроль: має нічого не змінити
        run("figswap.py", t / "gray.docx", t / "color.docx", "color")
        p = pdf(t / "gray.docx", t)
        args = [t / "gray.docx", p] + ([pptx] if pptx else [])
        run("counts.py", *args, "--write", t / "gray.docx")
        run("counts.py", *args, "--write", t / "color.docx")
        run("counts.py", *args, "--write", t / "fixed.docx")
        for name in ("gray", "color"):
            p = pdf(t / f"{name}.docx", t)
            run("tocfix.py", t / f"{name}.docx", p, "write")
            pdf(t / f"{name}.docx", t)
        # копія «до» і виходи
        vers = outdir / "_history"
        vers.mkdir(exist_ok=True)
        stamp = datetime.now().strftime("%Y-%m-%d_%H%M")
        if (outdir / src.name).exists():
            shutil.copy2(outdir / src.name, vers / f"{stamp}_{stem}_до_make_versions.docx")
        shutil.copy2(t / "fixed.docx", outdir / src.name)
        for name, suffix in (("gray", "друк_сірі"), ("color", "електронна_кольорові")):
            for ext in (".docx", ".pdf"):
                shutil.copy2(t / f"{name}{ext}", outdir / f"{stem}_{suffix}{ext}")
    print("готово:", outdir)


if __name__ == "__main__":
    a = sys.argv[1:]
    pptx = a[a.index("--pptx") + 1] if "--pptx" in a else None
    main(a[0], a[1], pptx)

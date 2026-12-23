"""Повне збирання версій записки з Word-файлу автора — одна команда.

Вихідний файл — завжди Word автора (`diploma/final/1_Записка_SQI-L_<дата>.docx`): усі ручні правки автора в ньому
зберігаються, скрипти лише додають перелічене нижче. Тому повторна генерація не стирає ручних правок —
достатньо, щоб автор правив саме цей файл.

Кроки:
  1. accept_all.py   — прийняти всі правки рецензування;
  2. fix_text.py     — перелік джерел («N.», власні публікації, порядок за першою згадкою), «де …» одним абзацом,
                       дрібні правки за зразком кафедри (ідемпотентно);
  3. figswap.py gray — рисунки для чорно-білого друку;
  4. макет не змінюється: floats.py і tables_split.py вимкнено 08.12.2026 — абзаци біля рисунків
     і розрізи таблиць автор робить у Word сам;
  5. figswap.py color — електронна версія з тим самим макетом;
  6. PDF (LibreOffice) → counts.py (обсяг в анотаціях і вступі) → tocfix.py (сторінки змісту) → PDF → pdf_outline.py (закладки);
  7. Word автора НЕ змінюється й не перезаписується (лише читається) — перевіряється наприкінці.

    python make_versions.py diploma/final/1_Записка_SQI-L_2026-12-07.docx diploma/final [--pptx diploma/final/3_Презентація….pptx]

Виходи в теці (друга змінна): `<назва>_друк_сірі.docx/.pdf`, `<назва>_електронна_кольорові.docx/.pdf`.
Сам `<назва>.docx` автора не змінюється.
"""
import os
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
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    r = subprocess.run([PY, *map(str, args)], cwd=HERE, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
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
    before = src.stat().st_mtime_ns, src.stat().st_size
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        run("accept_all.py", src, t / "acc.docx")
        run("fix_text.py", t / "acc.docx", t / "fixed.docx", "--repo")
        run("figswap.py", t / "fixed.docx", t / "gray0.docx", "gray")
        # floats.py і tables_split.py НЕ запускаються (рішення автора 08.12.2026): абзаци біля рисунків
        # і розрізи таблиць автор робить у Word сам, скрипт макет не змінює.
        shutil.copy2(t / "gray0.docx", t / "gray.docx")
        run("fix_text.py", t / "gray.docx", t / "gray.docx", "--repo")           # контроль: має нічого не змінити
        run("figswap.py", t / "gray.docx", t / "color.docx", "color")
        p = pdf(t / "gray.docx", t)
        args = [t / "gray.docx", p] + ([pptx] if pptx else [])
        run("counts.py", *args, "--write", t / "gray.docx")
        run("counts.py", *args, "--write", t / "color.docx")
        for name in ("gray", "color"):
            p = pdf(t / f"{name}.docx", t)
            run("tocfix.py", t / f"{name}.docx", p, "write")
            pdf(t / f"{name}.docx", t)
            run("pdf_outline.py", t / f"{name}.pdf")      # закладки PDF: структурні заголовки й додатки
        # Word автора НЕ перезаписується (рішення 08.12.2026): лише нові файли-виходи поруч
        for name, suffix in (("gray", "друк_сірі"), ("color", "електронна_кольорові")):
            for ext in (".docx", ".pdf"):
                shutil.copy2(t / f"{name}{ext}", outdir / f"{stem}_{suffix}{ext}")
    assert (src.stat().st_mtime_ns, src.stat().st_size) == before, "Word автора змінився — так не має бути"
    print("готово:", outdir, "(Word автора не змінено)")


if __name__ == "__main__":
    a = sys.argv[1:]
    pptx = a[a.index("--pptx") + 1] if "--pptx" in a else None
    main(a[0], a[1], pptx)

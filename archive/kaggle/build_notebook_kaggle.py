"""Створює notebooks/kaggle_train_xlmr.ipynb — ноутбук для навчання XLM-R на безкоштовному GPU Kaggle."""
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s: cells.append(nbf.v4.new_code_cell(s.strip()))

md(r"""
# Навчання XLM-RoBERTa-large на GPU Kaggle (модуль 1)

Цей ноутбук запускається **на Kaggle**, а не на локальному комп'ютері. Покрокова інструкція — `docs/guides/10_kaggle_training.md`.

Перед запуском (панель праворуч, *Session options*):
* **Accelerator → GPU T4 x2**;
* **Internet → On** (потрібен для завантаження моделі й набору UNLP 2025);
* **Input → Add Input →** ваш набір даних з архівом коду `prizma_code`.

Єдине, що змінюється між запусками, — список фолдів `FOLDS` у клітинці 2.
""")

md("## 1. Перевірка відеокарти")
code(r"""
import torch
assert torch.cuda.is_available(), "GPU не увімкнено: Session options → Accelerator → GPU T4 x2"
print(torch.cuda.get_device_name(0), "| обчислювальна здатність", torch.cuda.get_device_capability(0),
      "| пам'ять", round(torch.cuda.get_device_properties(0).total_memory / 2**30, 1), "ГБ")
""")

md(r"""
## 2. Які фолди навчати в цьому запуску

Усього 5 фолдів (0–4). Сесія Kaggle триває не більше 12 годин, тому навчайте частинами, наприклад:
`"0,1"` → `"2,3"` → `"4"`. Скільки фолдів вміщається в один запуск, видно з часу першої епохи в журналі.
""")
code(r"""
FOLDS = "0,1"           # ← змінюйте між запусками
RUN = "xlmr_large_v1"   # назва запуску (однакова для всіх частин)
""")

md("## 3. Код проєкту і бібліотеки")
code(r"""
import glob, os, shutil, subprocess, sys
found = glob.glob("/kaggle/input/**/scripts/train_text_techniques.py", recursive=True)
assert found, "Не знайдено код: додайте набір даних з prizma_code.zip (Add Input)"
SRC = os.path.dirname(os.path.dirname(found[0]))
CODE = "/tmp/prizma_code"                     # робоча копія (папка /kaggle/input лише для читання)
shutil.copytree(SRC, CODE, dirs_exist_ok=True)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "iterative-stratification", "python-dotenv"], check=True)
print("Код:", SRC)
""")

md(r"""
## 4. Навчання

Журнал виводиться по ходу: `Пристрій: cuda (Tesla T4); точність обчислень: float16`, далі для кожного фолду —
рядки `епоха N: val macro-F1 = …; час … с`. Великі файли (модель, кеш) пишуться в `/tmp`, щоб не займати
вихідну папку.
""")
code(r"""
env = {**os.environ, "PRIZMA_HOME": "/tmp/prizma_home", "PYTHONUNBUFFERED": "1"}
part = f"{RUN}_part_{FOLDS.replace(',', '-')}"
p = subprocess.Popen([sys.executable, "scripts/train_text_techniques.py", "--model", "xlm-roberta-large",
                      "--run", part, "--folds", FOLDS, "--precision", "auto", "--no-save-model"],
                     cwd=CODE, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
for line in p.stdout:
    if "warn" not in line.lower():
        print(line, end="")
assert p.wait() == 0, "Навчання завершилося з помилкою — див. журнал вище"
""")

md(r"""
## 5. Результат для завантаження

Файли `logits.npz` і `run.json` копіюються у вихідну папку `/kaggle/working/<назва частини>/`.
Після завершення запуску їх можна завантажити на сторінці ноутбука, вкладка **Output**.
""")
code(r"""
dst = f"/kaggle/working/{part}"
shutil.copytree(f"{CODE}/reports/m1_text/{part}", dst, dirs_exist_ok=True)
print("Готово:", dst, os.listdir(dst))
""")

nb = nbf.v4.new_notebook(); nb["cells"] = cells
nb["metadata"] = {"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                  "language_info": {"name": "python"}}
out = ROOT / "notebooks" / "kaggle_train_xlmr.ipynb"; nbf.write(nb, out); print("Створено", out)

"""Спільне для генераторів ноутбуків: клітинки, преамбула з читанням звітів і запис / виконання.

Числа в ноутбуках беруться з reports/ (і, де треба, лише на читання з баз у PRIZMA_HOME), а не вписуються руками.
"""
from pathlib import Path

import nbformat as nbf

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "pyproject.toml").exists())
KERNEL = {"name": "prizma", "display_name": "Python (prizma)", "language": "python"}
TAG = "final"


def md(text: str):
    return nbf.v4.new_markdown_cell(text.strip(), metadata={"tags": [TAG]})


def code(text: str):
    return nbf.v4.new_code_cell(text.strip(), metadata={"tags": [TAG]})


PRELUDE = r'''
import json, os, sqlite3
from pathlib import Path
import numpy as np, pandas as pd, matplotlib.pyplot as plt
from IPython.display import display, Markdown
ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "pyproject.toml").exists())
REP = ROOT / "reports"
HOME = Path(os.environ.get("PRIZMA_HOME", r"C:\prizma"))
plt.rcParams.update({"font.size": 12, "text.color": "black", "axes.labelcolor": "black",
                     "xtick.color": "black", "ytick.color": "black", "figure.dpi": 90})
GRP = {"imi_white": "білий список ІМІ", "official_list": "переліки СБУ/РНБО", "sanctioned": "санкційні", "unlabeled": "без мітки"}
COL = {"imi_white": "#2e7d32", "official_list": "#c62828", "sanctioned": "#c62828", "unlabeled": "#757575"}

def load(path):
    return json.loads((REP / path).read_text(encoding="utf-8-sig"))

def table(path):
    return pd.read_csv(REP / path, encoding="utf-8-sig")

def ci(x, c, d=3):
    return f"{x:+.{d}f} [{c[0]:+.{d}f}; {c[1]:+.{d}f}]"

def db(name):
    f = HOME / "data" / name
    if not f.exists():
        display(Markdown(f"*Бази `{name}` на цьому комп'ютері немає — розділ пропущено.*"))
        return None
    return sqlite3.connect(f"file:{f.as_posix()}?mode=ro", uri=True)
'''


def save(cells, name: str) -> Path:
    nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": KERNEL, "language_info": {"name": "python"}})
    out = ROOT / "notebooks" / name
    nbf.write(nb, out)
    return out


def execute(nb):
    """Виконує ноутбук у пам'яті (робоча тека — notebooks/)."""
    from nbclient import NotebookClient

    NotebookClient(nb, kernel_name="prizma", timeout=900, resources={"metadata": {"path": str(ROOT / "notebooks")}}).execute()
    return nb

"""Стиль рисунків записки v2: палітра й функції v1 (_style_v1.py) + кегль 14 пт (МВ ТНТУ:
написи на рисунку ≈ кегль тексту) і збереження в diploma/src/figures/<chN>/."""
import importlib.util
import sys
from pathlib import Path

_v1 = Path(__file__).resolve().parent / "_style_v1.py"
_spec = importlib.util.spec_from_file_location("_style_v1", _v1)
_m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_m)
globals().update({k: v for k, v in vars(_m).items() if not k.startswith("__")})

plt.rcParams.update({"font.size": 14, "axes.titlesize": 14, "axes.labelsize": 14, "xtick.labelsize": 13,
                     "ytick.labelsize": 13, "legend.fontsize": 13})
FIGURES = Path(__file__).resolve().parents[2]


def save(fig, name):  # noqa: F811
    out = FIGURES / Path(sys.argv[0]).resolve().parent.name
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / f"{name}.png")
    fig.savefig(out / f"{name}.svg")
    plt.close(fig)
    print("ok", out / name)

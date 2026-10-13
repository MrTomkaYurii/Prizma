"""Об'єднує результати XLM-R, навчені частинами (різні фолди в різних сесіях Kaggle/Colab), в один запуск.

    python scripts/merge_xlmr_parts.py --run xlmr_large_v1 --parts C:\\prizma\\kaggle\\parts

У папці --parts — підпапки, кожна з файлами logits.npz і run.json однієї частини (як їх завантажено з Kaggle).
Результат: reports/m1_text/<run>/logits.npz і run.json — їх автоматично підхопить ноутбук 01 (розділ 9).
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from prizma.config import REPORTS_DIR  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--run", default="xlmr_large_v1", help="назва об'єднаного запуску")
ap.add_argument("--parts", required=True, help="папка з підпапками частин (у кожній logits.npz і run.json)")
a = ap.parse_args()

parts = sorted(p.parent for p in Path(a.parts).rglob("logits.npz"))
if not parts:
    sys.exit(f"У {a.parts} не знайдено жодного logits.npz")

oof = test_sum = folds = None
n_total, histories, meta0, done = 0, {}, None, []
for p in parts:
    z = np.load(p / "logits.npz"); meta = json.loads((p / "run.json").read_text(encoding="utf-8"))
    fd = [int(k) for k in z["folds_done"]]
    if folds is None:
        folds, oof = z["folds"], np.full(z["oof"].shape, np.nan, dtype=np.float32)
        test_sum, meta0 = np.zeros(z["test"].shape, dtype=np.float64), meta
    elif not np.array_equal(folds, z["folds"]):
        sys.exit(f"{p}: інший поділ на фолди — частини не можна об'єднати")
    if set(fd) & set(done):
        sys.exit(f"{p}: фолди {sorted(set(fd) & set(done))} уже є в іншій частині")
    for k in fd:
        m = folds == k
        oof[m] = z["oof"][m]
    test_sum += z["test"].astype(np.float64) * len(fd)  # у частині test — середнє по її фолдах
    n_total += len(fd); done += fd
    histories.update(meta["histories"])
    print(f"  {p.name}: фолди {fd}, пристрій {meta.get('device')}")

missing = sorted(set(np.unique(folds).tolist()) - set(done))
out = REPORTS_DIR / "m1_text" / a.run
out.mkdir(parents=True, exist_ok=True)
np.savez_compressed(out / "logits.npz", oof=oof, test=(test_sum / n_total).astype(np.float32),
                    folds=folds, folds_done=np.array(sorted(done)))
meta0.update({"folds_run": sorted(done), "histories": histories, "merged_from": [p.name for p in parts]})
(out / "run.json").write_text(json.dumps(meta0, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"Об'єднано фолди {sorted(done)} → {out}")
if missing:
    print(f"Увага: бракує фолдів {missing}. Ноутбук 01 працюватиме з наявними, але для фінальних результатів навчіть і їх.")

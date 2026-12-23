"""Завантажує мітки розмітника «claude» для пілотної вибірки в таблицю annotations."""
import importlib.util

import pandas as pd

from prizma.annotate import core
from prizma.collect import store
from prizma.config import REPO_ROOT, REPORTS_DIR

spec = importlib.util.spec_from_file_location("lab", REPO_ROOT / "configs" / "labels" / "labels_claude_pilot_v1.py")
lab = importlib.util.module_from_spec(spec); spec.loader.exec_module(lab)

ids = pd.read_csv(REPORTS_DIR / "m5_narratives" / "sample_ids.csv")
# idx — зафіксований порядок, у якому пости подавались на розмітку
sample = ids.sort_values("idx").merge(store.load_posts(), on=["channel", "msg_id"], how="left")
chk = {165: 23596, 174: 23563, 230: 103181, 286: 222799}
assert all(int(sample.loc[k, "msg_id"]) == v for k, v in chk.items()), "порядок вибірки змінився"
assert len(sample) == 308
con = core.connect()
print("збережено:", core.save_labels(con, lab.rows(sample), "claude", "claude-opus-5-5"))
con.close()

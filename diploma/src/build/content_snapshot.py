"""Звірка повної й скороченої записки: чи нічого не загубилося під час скорочення.

    python diploma/src/build/content_snapshot.py [повна=diploma/src/text] [скорочена=diploma/src/text_short]

Перевіряє: (1) кожен рисунок і таблиця повної версії є в скороченій (за назвою; номер може змінитися);
(2) жодне джерело не зникло; (3) кожне число з _numbers.yaml повної версії є в тексті скороченої (будь-де, зокрема
в додатках); (4) гіпотези H1–H6, H1′, H2′, H5′ згадуються в основному тексті (розділи 1–3, висновки);
(5) нумерація формул та сама. Друкує зведення й код виходу 1, якщо щось загубилося.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

THESIS = Path(__file__).resolve().parents[1]
PARTS = ["front", "intro", "ch1", "ch2", "ch3", "ch4", "conclusions", "appendices"]
MAIN = ["ch1", "ch2", "ch3", "conclusions"]
CAP = re.compile(r"^(Рисунок|Таблиця) ([0-9А-ЯІЇЄ]+\.\d+) – (.+)$", re.M)
HYP = ["H1", "H2", "H3", "H4", "H5", "H6", "H1′", "H2′", "H5′"]


def load(root: Path):
    texts = {p: "\n\n".join(f.read_text(encoding="utf-8") for f in sorted((root / p).glob("*.md"))) for p in PARTS}
    nums = []
    for p in PARTS:
        y = root / p / "_numbers.yaml"
        if y.exists():
            nums += [str(e["v"]) for e in (yaml.safe_load(y.read_text(encoding="utf-8")) or [])]
    return texts, nums


def norm(s):
    return s.replace(" ", " ").replace(" ", " ").replace("{,}", ",")


def main():
    full = Path(sys.argv[1]) if len(sys.argv) > 1 else THESIS / "text"
    short = Path(sys.argv[2]) if len(sys.argv) > 2 else THESIS / "text_short"
    tf, nf = load(full)
    ts, _ = load(short)
    all_f, all_s = norm("\n".join(tf.values())), norm("\n".join(ts.values()))
    lost = 0
    caps_f = [(k, n, t.strip()) for k, n, t in CAP.findall(all_f)]
    caps_s = {t.strip(): (k, n) for k, n, t in CAP.findall(all_s)}
    moved = [(k, n, caps_s[t][1]) for k, n, t in caps_f if t in caps_s and caps_s[t][1] != n]
    miss = [(k, n, t) for k, n, t in caps_f if t not in caps_s]
    print(f"Рисунків і таблиць: повна {len(caps_f)}, скорочена {len(caps_s)}; перенумеровано {len(moved)}")
    for k, n, t in miss:
        print(f"  ✗ загублено: {k} {n} – {t[:70]}")
    lost += len(miss)
    cit = lambda s: set(k.strip().lstrip("@") for m in re.findall(r"\[(@[^\]]+)\]", s) for k in m.split(";"))
    cf, cs = cit(all_f), cit(all_s)
    print(f"Джерел: повна {len(cf)}, скорочена {len(cs)}")
    for k in sorted(cf - cs):
        print(f"  ✗ зникло джерело: {k}")
    lost += len(cf - cs)
    nmiss = [v for v in dict.fromkeys(nf) if norm(v) not in all_s]
    print(f"Чисел зі звірки: {len(set(nf))}; відсутніх у скороченій: {len(nmiss)}")
    for v in nmiss:
        print(f"  ✗ немає числа: {v}")
    lost += len(nmiss)
    main_s = norm("\n".join(ts[p] for p in MAIN))
    for h in HYP:
        if not re.search(re.escape(h) + (r"(?!′)" if "′" not in h else ""), main_s):
            print(f"  ✗ гіпотеза {h} не згадана в основному тексті")
            lost += 1
    ff = re.findall(r"\$\$ \((\d\.\d+)\)", all_f)
    fs = re.findall(r"\$\$ \((\d\.\d+)\)", all_s)
    print(f"Формул: повна {len(ff)}, скорочена {len(fs)}" + ("" if ff == fs else "  ✗ нумерація відрізняється"))
    lost += ff != fs
    print("ПІДСУМОК:", "нічого не загублено" if not lost else f"загублено {lost}")
    sys.exit(1 if lost else 0)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

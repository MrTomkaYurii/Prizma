"""Перенумеровує рисунки й таблиці розділів 1–3 після переносу частини об'єктів у додатки й оновлює посилання.

    python diploma/src/build/renumber.py diploma/src/text_short [--dry]

Нумерація – підряд у межах розділу за порядком підписів у файлах. Посилання оновлюються в усіх частинах, зокрема
в додатках: «рис. 3.2», «рисунку 3.2», «табл. 3.1 і 3.2», «таблиці 3.7–3.9» тощо. Номери формул і підрозділів
не зачіпаються, бо перед ними немає слова «рисунок» чи «таблиця».
"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
dry = "--dry" in sys.argv
CH = ["ch1", "ch2", "ch3"]
WORD = {"fig": r"(?:Рисунок|рисун\w*|Рис\.|рис\.)", "tab": r"(?:Таблиця|таблиц\w*|Табл\.|табл\.)"}
CAPRE = {"fig": re.compile(r"^Рисунок (\d)\.(\d+) –", re.M), "tab": re.compile(r"^Таблиця (\d)\.(\d+) –", re.M)}

maps = {"fig": {}, "tab": {}}
for ch in CH:
    text = "\n".join(f.read_text(encoding="utf-8") for f in sorted((root / ch).glob("*.md")))
    for kind in ("fig", "tab"):
        for k, m in enumerate(CAPRE[kind].finditer(text), 1):
            old = f"{m.group(1)}.{m.group(2)}"
            new = f"{m.group(1)}.{k}"
            if old != new:
                maps[kind][old] = new
print("перенумерація:", maps)

NUM = r"\d\.\d+"
for f in sorted(root.rglob("*.md")):
    s = f.read_text(encoding="utf-8")
    orig = s
    for kind in ("fig", "tab"):
        mp = maps[kind]
        if not mp:
            continue
        pat = re.compile(WORD[kind] + r"\s+(" + NUM + r"(?:\s*(?:,|і|та|–|-)\s*" + NUM + r")*)")

        def fix(m):
            seq = re.sub(NUM, lambda n: mp.get(n.group(0), n.group(0)), m.group(1))
            return m.group(0)[: m.start(1) - m.start(0)] + seq

        s = pat.sub(fix, s)
    if s != orig:
        print("оновлено:", f.relative_to(root))
        if not dry:
            f.write_text(s, encoding="utf-8")

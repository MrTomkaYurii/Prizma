"""Перевіряє текст записки перед збиранням: джерела, нумерацію, рисунки, заборонені формулювання, числа зі звітів.

Що перевіряється (у кожній частині diploma/src/text/<частина>/*.md):
  1) кожен ключ [@ключ] є в sources.yaml;
  2) рисунки, таблиці, формули пронумеровано підряд у межах розділу (Рисунок 2.1, 2.2 …; Таблиця 2.1 …; (2.1) …),
     і на кожен є посилання в тексті ДО його появи («рис. 2.1», «табл. 2.1», «(2.1)» / «формула 2.1»);
  3) файли рисунків ![](figures/…) існують;
  4) немає «експертів» поруч із розміткою чи вагами (розмітку робили мовні моделі — CLAUDE.md);
  5) числа з _numbers.yaml частини: значення рахується зі звіту reports/…json і має бути в тексті.

Формат _numbers.yaml (лежить поруч із текстом частини):
  - {v: "0,952", rep: reports/core/sqi_e_v3_aug/summary.json, key: auc.sqi_e, nd: 3}
  - {v: "84,5 %", rep: reports/x.json, key: a.b.0.c, nd: 1, mul: 100, suffix: " %"}
  - {v: "28", src: "configs/sources/channels_seed.csv, 28 рядків"}      ← ручна звірка: лише наявність у тексті
Запуск з кореня репозиторію:  C:\\prizma\\.venv\\Scripts\\python.exe diploma/src/build/check_text.py [ch2 …]
Код виходу 1, якщо є помилки (попередження — ні).
"""
import json
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import yaml

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
THESIS = HERE.parent
ROOT = THESIS.parents[1]
sys.path.insert(0, str(HERE))
import build_docx as bd  # noqa: E402

NB = "\u00a0"
CAP = {"fig": r"Рисунок\s+(\d+)\.(\d+)", "tab": r"Таблиця\s+(\d+)\.(\d+)"}
REF = {"fig": r"(?:рис\.|рисун\w*)\s*(\d+)\.(\d+)", "tab": r"(?:табл\.|таблиц\w*)\s*(\d+)\.(\d+)"}
NAMES = {"fig": "Рисунок", "tab": "Таблиця", "eq": "Формула"}


def fmt(v, nd, sign=False):
    q = Decimal(str(v)).quantize(Decimal(1).scaleb(-nd), rounding=ROUND_HALF_UP)
    s = str(abs(q)).replace(".", ",")
    if nd == 0 and abs(q) >= 1000:
        s = f"{int(abs(q)):,}".replace(",", " ")
    return ("−" if q < 0 else "+" if sign else "") + s


def get(obj, key):
    for k in str(key).split("/" if "/" in str(key) else "."):
        obj = obj[int(k)] if isinstance(obj, list) else obj[k]
    return obj


def norm(s):
    return s.replace(NB, " ").replace("\u202f", " ").replace("{,}", ",")


def check_part(part, sources, errors, warns):
    md = bd.read_part(part)
    if not md:
        return None
    plain = norm(md)
    # 1) джерела
    for k in bd.cite_order(md):
        if k not in sources:
            errors.append(f"{part}: невідоме джерело [@{k}] — додати в diploma/src/build/sources.yaml")
    # 2) нумерація й посилання
    caps = {}
    for kind in ("fig", "tab"):
        found = [(m.start(), int(m.group(1)), int(m.group(2))) for m in re.finditer(CAP[kind], plain)]
        caps[kind] = len(found)
        for i, (pos, ch, n) in enumerate(found, 1):
            if part.startswith("ch") and (ch != int(part[2:]) or n != i):
                errors.append(f"{part}: {NAMES[kind]} {ch}.{n} — очікувався номер {part[2:]}.{i}")
            refs = [m.start() for m in re.finditer(REF[kind], plain, flags=re.I)
                    if (int(m.group(1)), int(m.group(2))) == (ch, n) and not re.match(CAP[kind], plain[m.start():])]
            if not refs:
                errors.append(f"{part}: на {NAMES[kind].lower()} {ch}.{n} немає посилання в тексті")
            elif min(refs) > pos:
                warns.append(f"{part}: перше посилання на {NAMES[kind].lower()} {ch}.{n} — після самого об'єкта")
    eqs = re.findall(r"\$\$\s*\((\d+)\.(\d+)\)", plain)
    caps["eq"] = len(eqs)
    for i, (ch, n) in enumerate(eqs, 1):
        if part.startswith("ch") and (int(ch) != int(part[2:]) or int(n) != i):
            errors.append(f"{part}: формула ({ch}.{n}) — очікувався номер ({part[2:]}.{i})")
    # 3) файли рисунків
    for m in re.finditer(r"!\[[^\]]*\]\(([^)\s]+)", md):
        if not (THESIS / m.group(1)).exists():
            errors.append(f"{part}: немає файлу рисунка {m.group(1)}")
    # 4) «експерти»
    for m in re.finditer(r"експерт\w*", plain, flags=re.I):
        ctx = plain[max(0, m.start() - 80): m.end() + 80]
        if re.search(r"розміт|анотат|ваг[аиу]|мітк", ctx, flags=re.I):
            errors.append(f"{part}: «{m.group(0)}» поруч із розміткою/вагами: …{ctx.strip()[:120]}…")
    # 5) числа зі звітів
    nfile = bd.P["text"] / part / "_numbers.yaml"
    nchecked = 0
    if nfile.exists():
        for e in yaml.safe_load(nfile.read_text(encoding="utf-8")) or []:
            v = str(e["v"])
            if "rep" in e:
                try:
                    raw = get(json.load(open(ROOT / e["rep"], encoding="utf-8-sig")), e["key"])
                    calc = fmt(float(raw) * e.get("mul", 1), e.get("nd", 3), e.get("sign", False)) + e.get("suffix", "")
                except Exception as ex:  # noqa: BLE001
                    errors.append(f"{part}: не прочитано {e['rep']} → {e['key']}: {ex}")
                    continue
                if norm(calc) != norm(v):
                    errors.append(f"{part}: у _numbers.yaml {v}, а у звіті {calc} ({e['rep']} → {e['key']})")
            if norm(v) not in plain:
                errors.append(f"{part}: числа {v} немає в тексті")
            nchecked += 1
    elif part.startswith("ch"):
        warns.append(f"{part}: немає _numbers.yaml — числа зі звітами не звірено")
    if bool(bd.P.get("krm")):
        krm_rules(part, md, errors, warns)
    body = re.sub(r"<!--.*?-->|\$\$.*?\$\$", "", md, flags=re.S)
    body = re.sub(r"^:::.*$|^\|[-| ]+\|$|!\[[^\]]*\]\([^)]*\)\S*", "", body, flags=re.M)
    chars = len(re.sub(r"\s+", " ", body))
    return dict(pages=round(chars / 1800), fig=caps["fig"], tab=caps["tab"], eq=caps["eq"],
                src=len(bd.cite_order(md)), nums=nchecked)


# обсяги за МВ ТНТУ (табл. 2.1), с.
KRM_PAGES = {"intro": (2, 4), "ch1": (12, 15), "ch2": (16, 20), "ch3": (17, 20), "ch4": (5, 8), "conclusions": (1, 2)}


def krm_rules(part, md, errors, warns):
    """Правила оформлення v2 (МВ ТНТУ до КРМ, 2024)."""
    text = re.sub(r"<!--.*?-->|\$\$.*?\$\$|\$[^$\n]+\$", "", md, flags=re.S)
    for m in re.finditer(r".{0,40}—.{0,40}", text):
        warns.append(f"{part}: довге тире «—» (збирач замінить на «–»): …{m.group(0).strip()}…")
        break
    for m in re.finditer(r"\*\*[^*\n]+\*\*", text):
        errors.append(f"{part}: жирний у тексті заборонено (МВ 2.2.1): {m.group(0)[:60]}")
    for m in re.finditer(r"(?<![*\w])\*[^*\s][^*\n]*\*(?!\*)", text):
        warns.append(f"{part}: курсив у тексті — лише для цитат: {m.group(0)[:60]}")
    todo = re.findall(r"\[\[(.*?)\]\]", md)
    if todo:
        warns.append(f"{part}: жовтих заглушок [[…]] — {len(todo)}: " + "; ".join(t[:30] for t in todo[:5]))
    for m in re.finditer(r"^де:", text, flags=re.M):
        errors.append(f"{part}: після формули «де» без двокрапки (МВ 2.2.6)")
    for m in re.finditer(r"^(#{2,4}) (\S+)", md, flags=re.M):
        if part.startswith("ch") and not re.fullmatch(rf"{part[2:]}(\.\d+){{{len(m.group(1)) - 1}}}", m.group(2)):
            errors.append(f"{part}: заголовок «{m.group(0)[:50]}» — очікувався номер {part[2:]}.N…")
    if part.startswith("ch") and not re.search(r"^## \d\.\d+ Виснов(ки|ок) до", md, flags=re.M):
        errors.append(f"{part}: немає нумерованого підрозділу «N.M Висновки до … розділу» (МВ 2.2.2)")
    for m in re.finditer(r"^# (.+)$", md, flags=re.M):
        h = m.group(1)
        if part.startswith("ch") and not re.fullmatch(rf"{part[2:]} [^a-zа-яіїєґ]+", h):
            errors.append(f"{part}: заголовок розділу «{h[:60]}» — формат «N НАЗВА ВЕЛИКИМИ» без крапки")
        if h.endswith("."):
            errors.append(f"{part}: крапка в кінці заголовка «{h[:60]}»")


def main():
    if "--v1" in sys.argv:
        sys.argv.remove("--v1")
        bd.use_profile("v1")
    if "--v2" in sys.argv:
        sys.argv.remove("--v2")
        bd.use_profile("v2")
    if "--sqil" in sys.argv:
        sys.argv.remove("--sqil")
        bd.use_profile("sqil")
    if "--short" in sys.argv:
        sys.argv.remove("--short")
        bd.use_profile("short")
    if "--v3" in sys.argv:
        sys.argv.remove("--v3")
        bd.use_profile("v3")
    sources = yaml.safe_load(bd.SOURCES.read_text(encoding="utf-8"))
    parts = sys.argv[1:] or bd.PARTS
    errors, warns, stats = [], [], {}
    for p in parts:
        r = check_part(p, sources, errors, warns)
        if r:
            stats[p] = r
    print("Частина      ≈с.  рис.  табл.  форм.  джерел  чисел звірено")
    for p, r in stats.items():
        lim = KRM_PAGES.get(p) if bool(bd.P.get("krm")) else None
        if lim and not lim[0] * 0.85 <= r["pages"] <= lim[1] * 1.1:
            warns.append(f"{p}: ≈{r['pages']} с., за МВ {lim[0]}–{lim[1]} с.")
        print(f"{p:<12}{r['pages']:>4}{r['fig']:>6}{r['tab']:>7}{r['eq']:>7}{r['src']:>8}{r['nums']:>15}")
    allmd = "\n".join(bd.read_part(p) for p in bd.PARTS)
    order = bd.cite_order(allmd)
    years = [int(y) for k in order if k in sources for y in re.findall(r"\b(20[0-2]\d)\b", sources[k])[:1]]
    if years:
        recent = sum(2022 <= y <= 2026 for y in years) / len(years)
        print(f"\nДжерел у записці: {len(order)}; частка 2022–2026 рр.: {recent:.0%}")
        if bool(bd.P.get("krm")) and not 50 <= len(order) <= 75:
            warns.append(f"джерел {len(order)}, за МВ 50–75")
    for w in warns:
        print("⚠", w)
    for e in errors:
        print("✗", e)
    print(f"\nПомилок: {len(errors)}, попереджень: {len(warns)}")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()

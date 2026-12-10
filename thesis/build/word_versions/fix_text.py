"""Правки тексту записки поверх Word-файлу автора (ідемпотентно: повторний запуск нічого не ламає).

Що робить:
  1. Перелік джерел: нумерація «N» без крапки й дужок (як у переліку джерел зразка кафедри, с. 30), власні публікації автора
     (ПІКТ-2026, ISU 2026) у переліку й посилання на них у вступі («Апробація», «Публікації»),
     за --repo — і посилання на програмний код у репозиторії.
  2. Перенумерація джерел за першою згадкою в тексті (вступ → розділи → висновки → додатки)
     з одночасною заміною всіх посилань [n], [n, m], [n–m] у тексті й таблицях.
  3. Пояснення до формули («де …») — одним абзацом, як автор оформив формули (4.1), (4.3)–(4.5).
  4. Підпис рис. 1.2 — стилем «Підпис рисунка»; дефіс із пробілами в реченні — на тире «–».

Ручні правки автора не зачіпаються: скрипт працює з його Word-файлом і змінює лише перелічене вище.

    python fix_text.py вхід.docx вихід.docx [--repo]
"""
import re
import sys
import copy
import docx
from wv_common import W, ptext, pstyle, regex_sub_in_paragraph, set_paragraph_text

NBSP = "\xa0"
OWN = {
    "pikt": ("Томка Ю. Я. Гібридний нейромережевий конвеєр виявлення маніпулятивних технік та оцінювання "
             "надійності джерел в українському Telegram. Проблеми інформатики та комп’ютерної техніки "
             "(ПІКТ – 2026) : праці XV Міжнар. наук.-практ. конф., м. Чернівці, 12–14 листоп. 2026 р. "
             "Чернівці : Черн. нац. ун-т, 2026. С. 271–273."),
    "isu": ("Tomka Y., Fryz M. Language bias of manipulation-technique detectors and its effect on ratings of "
            "Ukrainian- and Russian-language Telegram channels. Innovative Approaches in Modern Science and "
            "Technology : collection of scientific papers with proceedings of the 5th International Scientific "
            "and Practical Conference, Lisbon, November 18–20, 2026. International Scientific Unity, 2026. "
            "P. 302–307. DOI: 10.70286/ISU-18.11.2026.008."),
}
REPO = ("ПРИЗМА: програмний код системи моніторингу маніпулятивного впливу в новинних джерелах / Ю. Я. Томка. "
        "GitHub, 2026. URL: https://github.com/MrTomkaYurii/Prizma (дата звернення: 07.12.2026).")

CITE = re.compile(r"\[(\d{1,3}(?:(?:, |–)\d{1,3})*)\]")
ENTRY = re.compile(r"^(\d{1,3})\.?[ \xa0\t]+")


def expand(s):
    out = []
    for part in s.split(", "):
        if "–" in part:
            a, b = map(int, part.split("–"))
            out += list(range(a, b + 1))
        else:
            out.append(int(part))
    return out


def compress(nums):
    nums = sorted(set(nums))
    res, i = [], 0
    while i < len(nums):
        j = i
        while j + 1 < len(nums) and nums[j + 1] == nums[j] + 1:
            j += 1
        if j - i >= 2:
            res.append(f"{nums[i]}–{nums[j]}")
        else:
            res += [str(n) for n in nums[i:j + 1]]
        i = j + 1
    return "[" + ", ".join(res) + "]"


def find_heading(ps, text, style="1"):
    for i, p in enumerate(ps):
        if pstyle(p) == style and ptext(p).strip().upper() == text:
            return i
    raise SystemExit(f"не знайдено заголовок {text}")


def fix_task_details(root):
    """Бланк завдання: (1) у переліку розділів п. 4 — «- Додатки.» з дефісом, як решта пунктів;
    (2) календарний план — рядок-продовження назви етапу (без номера, лише текст у «Назва етапів роботи»)
    зливається з рядком етапу, щоб назва не розривалась лінією таблиці. Ідемпотентно; повертає (дефісів, злито)."""
    dash = 0
    inside = False                      # лише в п. 4 завдання («4. Зміст роботи …» — «5. Перелік графічного …»)
    for p in root.iter(W("p")):
        t = ptext(p).strip()
        if t.startswith("4. Зміст роботи"):
            inside = True
        elif t.startswith("5. Перелік графічного"):
            inside = False
        elif inside and t == "Додатки.":
            ts = list(p.iter(W("t")))
            ts[0].text = "- " + ts[0].text.lstrip()
            dash += 1
    merged = 0
    for tbl in root.iter(W("tbl")):
        rows = tbl.findall(W("tr"))
        head = [ptext(tc).strip() for tc in rows[0].findall(W("tc"))] if rows else []
        if not head or head[-1] != "Примітка" or "Назва етапів роботи" not in head:
            continue
        for prev, tr in zip(rows[1:], rows[2:]):
            tcs, ptcs = tr.findall(W("tc")), prev.findall(W("tc"))
            if len(tcs) < 4 or len(ptcs) < 4:
                continue
            txt = ptext(tcs[1]).strip()
            numbered = ptext(tcs[0]).strip() or tcs[0].find(".//" + W("numPr")) is not None
            other = any(ptext(tc).strip() for k, tc in enumerate(tcs) if k != 1)
            pnum = ptext(ptcs[0]).strip() or ptcs[0].find(".//" + W("numPr")) is not None
            if not txt or numbered or other or not pnum or not ptext(ptcs[1]).strip():
                continue
            last = ptcs[1].findall(W("p"))[-1]
            lt = list(last.iter(W("t")))
            lt[-1].text = lt[-1].text.rstrip() + " " + txt
            lt[-1].set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            tbl.remove(tr)
            merged += 1
    return dash, merged


def mark_calendar_done(root):
    """Календарний план завдання: у колонці «Примітка» — «Виконано» курсивом в усіх етапах, крім останнього
    (захист), як у зразку кафедри. Рядки-продовження (без номера) і заповнені клітинки не чіпає. Повертає
    кількість заповнених клітинок."""
    n = 0
    for tbl in root.iter(W("tbl")):
        rows = tbl.findall(W("tr"))
        head = [ptext(tc).strip() for tc in rows[0].findall(W("tc"))] if rows else []
        if not head or head[-1] != "Примітка" or "Назва етапів роботи" not in head:
            continue
        numbered = []
        for k, tr in enumerate(rows[1:], 1):
            tcs = tr.findall(W("tc"))
            if len(tcs) >= 4 and ptext(tcs[1]).strip():
                first = ptext(tcs[0]).strip()
                # номер буває текстом («1.») або автонумерацією списку (тоді текст клітинки порожній)
                if re.fullmatch(r"\d+\.?", first) or (not first and tcs[0].find(".//" + W("numPr")) is not None):
                    numbered.append(tcs)
        for tcs in numbered[:-1]:
            cell = tcs[-1]
            if ptext(cell).strip():
                continue
            p = cell.find(W("p"))
            for r in p.findall(W("r")):
                p.remove(r)
            src_r = next(tcs[2].iter(W("r")), None)            # оформлення як у клітинці з термінами
            r = p.makeelement(W("r"), {})
            src_rpr = src_r.find(W("rPr")) if src_r is not None else None
            rpr = copy.deepcopy(src_rpr) if src_rpr is not None else r.makeelement(W("rPr"), {})
            for tag in ("i", "iCs"):
                if rpr.find(W(tag)) is None:
                    rpr.insert(0, rpr.makeelement(W(tag), {}))
            r.append(rpr)
            t = r.makeelement(W("t"), {})
            t.text = "Виконано"
            r.append(t)
            p.append(r)
            n += 1
    return n


def main(src, dst, with_repo=False):
    d = docx.Document(src)
    body = d.element.body
    log = []

    def paras():
        return [el for el in body.iterchildren() if el.tag == W("p")]

    ps = paras()
    i_bib, i_app = find_heading(ps, "ПЕРЕЛІК ДЖЕРЕЛ"), find_heading(ps, "ДОДАТКИ")
    entries = [p for p in ps[i_bib + 1:i_app] if ENTRY.match(ptext(p))]
    bibtext = " ".join(ptext(p) for p in entries)

    # --- 1. нові джерела -------------------------------------------------------------------------
    def add_entry(key, text):
        nonlocal entries
        if text[:40] in bibtext:
            return None
        n = len(entries) + 1
        p = copy.deepcopy(entries[0])
        ppr = p.find(W("pPr"))
        if ppr is not None and ppr.find(W("sectPr")) is not None:
            ppr.remove(ppr.find(W("sectPr")))
        set_paragraph_text(p, f"{n}{NBSP}{text}")
        entries[-1].addnext(p)
        entries.append(p)
        log.append(f"додано джерело {key} (тимчасово №{n})")
        return n

    n_pikt, n_isu = add_entry("pikt", OWN["pikt"]), add_entry("isu", OWN["isu"])
    intro = next(p for p in ps if ptext(p).startswith("Апробація результатів"))
    if n_pikt:
        regex_sub_in_paragraph(intro, r"\(ПІКТ-2026, Чернівці, 12–14\.11\.2026\)",
                               lambda m: m.group(0) + f" [{n_pikt}]")
    if n_isu:
        regex_sub_in_paragraph(intro, r"\(Лісабон, Португалія, 18–20\.11\.2026\)",
                               lambda m: m.group(0) + f" [{n_isu}]")
    publ = next(p for p in ps if ptext(p).startswith("Публікації. "))
    if n_pikt and n_isu:
        regex_sub_in_paragraph(publ, r"міжнародних конференцій \(див\. додаток А\)",
                               lambda m: f"міжнародних конференцій [{n_pikt}, {n_isu}] (див. додаток А)")
    if with_repo:
        n_repo = add_entry("repo", REPO)
        if n_repo:
            # перший абзац тексту підрозділу 3.9 закінчується посиланням на відкритий код
            h = next(p for p in ps if pstyle(p) == "2" and ptext(p).startswith("3.9 "))
            body_p = h.getnext()
            while body_p is not None and (body_p.tag != W("p") or not ptext(body_p).strip()):
                body_p = body_p.getnext()
            r = body_p.makeelement(W("r"), {})
            t = r.makeelement(W("t"), {})
            t.text = (" Програмний код системи, скрипти експериментів і звіти з метриками (без корпусу публікацій "
                      f"і навчених моделей) відкрито в публічному репозиторії [{n_repo}].")
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            r.append(t)
            body_p.append(r)
            log.append(f"репозиторій: джерело й посилання в 3.9 ({ptext(body_p)[:50]}…)")

    # --- 2. перенумерація за першою згадкою ---------------------------------------------------------
    ps = paras()
    i_intro = find_heading(ps, "ВСТУП")
    i_bib, i_app = find_heading(ps, "ПЕРЕЛІК ДЖЕРЕЛ"), find_heading(ps, "ДОДАТКИ")
    text_blocks = []           # усі абзаци з посиланнями (разом з абзацами в таблицях), у порядку документа
    started = False
    for el in body.iterchildren():
        if el is ps[i_intro]:
            started = True
        if not started:
            continue
        if el is ps[i_bib]:
            started = "bib"
        if el is ps[i_app]:
            started = True
        if started == "bib":
            continue
        text_blocks += [el] if el.tag == W("p") else list(el.iter(W("p")))
    order = []
    for p in text_blocks:
        for m in CITE.finditer(ptext(p)):
            for n in expand(m.group(1)):
                if n not in order:
                    order.append(n)
    total = len(entries)
    bad = [n for n in order if n > total]
    if bad:
        raise SystemExit(f"посилання на неіснуючі джерела: {bad}")
    uncited = [n for n in range(1, total + 1) if n not in order]
    if uncited:
        log.append(f"УВАГА: джерела без посилань у тексті: {uncited}")
    new_of = {old: new for new, old in enumerate(order + uncited, start=1)}
    changed = sum(1 for k, v in new_of.items() if k != v)
    for p in text_blocks:
        regex_sub_in_paragraph(p, CITE, lambda m: compress(new_of[n] for n in expand(m.group(1))))
    # переставити абзаци переліку й записати номери «N» (без крапки, за зразком)
    anchor = entries[0].getprevious()
    by_old = {i + 1: p for i, p in enumerate(entries)}
    sect = None                       # розрив розділу, якщо він сидить в останньому джерелі, лишається в кінці
    for p in entries:
        ppr = p.find(W("pPr"))
        if ppr is not None and ppr.find(W("sectPr")) is not None:
            sect = ppr.find(W("sectPr"))
            ppr.remove(sect)
    for p in entries:
        body.remove(p)
    for new in range(total, 0, -1):
        old = next(k for k, v in new_of.items() if v == new)
        p = by_old[old]
        regex_sub_in_paragraph(p, ENTRY, lambda m, new=new: f"{new}{NBSP}")
        anchor.addnext(p)
    if sect is not None:
        last = next(k for k, v in new_of.items() if v == total)
        by_old[last].find(W("pPr")).append(sect)
    log.append(f"перелік: {total} джерел, нумерація «N», перенумеровано {changed}")

    # --- 3. пояснення до формули одним абзацом -------------------------------------------------------
    merged = 0
    for p in paras():
        prev = p.getprevious()
        if (pstyle(p) == "afd" and prev is not None and prev.tag == W("p") and pstyle(prev) == "afd"
                and not ptext(p).lstrip().startswith("де")):
            r = prev.makeelement(W("r"), {})
            t = r.makeelement(W("t"), {})
            t.text = " "
            t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            r.append(t)
            prev.append(r)
            for ch in list(p):
                if ch.tag != W("pPr"):
                    prev.append(ch)
            body.remove(p)
            merged += 1
    if merged:
        log.append(f"пояснення до формул: злито {merged} рядків в абзаци «де …»")

    # --- 4. дрібне --------------------------------------------------------------------------------
    for p in paras():
        t = ptext(p)
        if t.startswith("Рисунок 1.2 –") and pstyle(p) != "af5":
            ppr = p.find(W("pPr"))
            ppr.find(W("pStyle")).set(W("val"), "af5")
            jc = ppr.find(W("jc"))
            if jc is not None:
                ppr.remove(jc)
            nxt = p.getnext()
            if nxt is not None and nxt.tag == W("p") and not ptext(nxt).strip() and nxt.find(".//" + W("drawing")) is None:
                body.remove(nxt)
            log.append("підпис рис. 1.2: стиль «Підпис рисунка» (відступ після нього дає сам стиль)")
    # висновки: за зразком кафедри підсумок розділу 4 йде після розділу 3, перед загальним підсумком
    ps = paras()
    goal = next((p for p in ps if ptext(p).startswith("Поставлену мету дослідження досягнуто")), None)
    ch4 = next((p for p in ps if ptext(p).startswith("У четвертому розділі")), None)
    if goal is not None and ch4 is not None and ps.index(ch4) > ps.index(goal):
        goal.addprevious(ch4)
        log.append("висновки: абзац про розділ 4 перенесено перед загальним підсумком")
    dash = 0
    for p in text_blocks:
        dash += regex_sub_in_paragraph(p, r"(?<=\S) - (?=\S)", lambda m: " – ")
    if dash:
        log.append(f"дефіс із пробілами в реченні замінено на тире: {dash}")

    # бланк завдання: у режимі сумісності Word 2013+ календарний план не вміщався на аркуш —
    # порожні абзаци-відступи між блоками зворотного боку завдання робимо дрібними (8 пт)
    ps = paras()
    try:
        a = next(i for i, p in enumerate(ps) if ptext(p).startswith("6. Консультанти розділів"))
        b = next(i for i, p in enumerate(ps) if pstyle(p) == "af1")
    except StopIteration:
        a = b = 0
    small = 0
    for p in ps[a:b]:
        if ptext(p).strip() or p.find(".//" + W("br")) is not None or p.find(".//" + W("sectPr")) is not None:
            continue
        ppr = p.find(W("pPr"))
        if ppr is None:
            ppr = p.makeelement(W("pPr"), {}); p.insert(0, ppr)
        if ppr.find(W("spacing")) is not None and ppr.find(W("spacing")).get(W("line")) == "160":
            continue
        for tag in ("spacing", "rPr"):
            if ppr.find(W(tag)) is not None:
                ppr.remove(ppr.find(W(tag)))
        sp = ppr.makeelement(W("spacing"), {W("before"): "0", W("after"): "0", W("line"): "160", W("lineRule"): "exact"})
        ppr.insert(1 if ppr.find(W("pStyle")) is not None else 0, sp)
        small += 1
    if small:
        log.append(f"бланк завдання: {small} порожніх абзаців-відступів зменшено")
    # аркуш «ДОДАТКИ» — як у зразку кафедри: слово посередині аркуша (≈ 86 мм від верху). LibreOffice, зберігаючи
    # записку автора, скинув відступ перед заголовком до 0, а відступ перед абзацом на початку сторінки він не
    # відтворює, тому висоту дає порожній абзац-розпірка точної висоти перед заголовком.
    app = ps[find_heading(ps, "ДОДАТКИ")]
    ppr = app.find(W("pPr"))
    prev = app.getprevious()
    is_spacer = (prev is not None and prev.tag == W("p") and not ptext(prev).strip()
                 and prev.find(W("pPr")) is not None and prev.find(W("pPr")).find(W("spacing")) is not None
                 and prev.find(W("pPr")).find(W("spacing")).get(W("line")) == "3660")
    if not is_spacer:
        pbb = ppr.find(W("pageBreakBefore"))
        if pbb is None:
            pbb = ppr.makeelement(W("pageBreakBefore"), {}); ppr.insert(1, pbb)
        pbb.set(W("val"), "false")          # новий аркуш дає розрив розділу й сторінки в попередньому абзаці
        sp = ppr.find(W("spacing"))
        if sp is None:
            sp = ppr.makeelement(W("spacing"), {}); ppr.insert(2, sp)
        sp.set(W("before"), "0"); sp.set(W("after"), "0")
        spacer = app.makeelement(W("p"), {})
        sppr = spacer.makeelement(W("pPr"), {})
        sppr.append(sppr.makeelement(W("spacing"), {W("before"): "0", W("after"): "0", W("line"): "3660", W("lineRule"): "exact"}))
        spacer.append(sppr)
        app.addprevious(spacer)
        log.append("аркуш ДОДАТКИ: заголовок посередині аркуша, як у зразку")
    dash_n, merged = fix_task_details(body)
    if dash_n or merged:
        log.append(f"бланк завдання: «- Додатки.» ({dash_n}), злито рядків-продовжень календарного плану: {merged}")
    done = mark_calendar_done(body)
    if done:
        log.append(f"календарний план: «Виконано» курсивом у {done} рядках (усі, крім захисту)")

    # поля основного тексту — як у зразку кафедри: верхній колонтитул 709, нижній 0. З нижнім колонтитулом
    # 720 (12,7 мм) порожній колонтитул піднімав низ тексту до ≈ 20 мм замість поля 10 мм.
    pm = 0
    for sp in body.iter(W("sectPr")):
        m = sp.find(W("pgMar"))
        if m is None or (m.get(W("top")), m.get(W("left")), m.get(W("right"))) != ("567", "1701", "567"):
            continue
        if m.get(W("footer")) == "720":   # лише основний текст; завдання (footer 176) лишається як у бланку
            m.set(W("header"), "709")
            m.set(W("footer"), "0")
            pm += 1
    if pm:
        log.append(f"поля основного тексту: колонтитули як у зразку (header 709, footer 0) у {pm} розділах")

    # порожній абзац між таблицею і заголовком з нової сторінки: коли таблиця займає сторінку до низу, він
    # переходить на наступну і дає порожню сторінку (було перед «Додаток З»)
    def breaks_before(p):
        if p is None or p.tag != W("p"):
            return False
        if p.find(f"{W('pPr')}/{W('pageBreakBefore')}") is not None:
            return True
        sid = pstyle(p)
        st = next((s for s in d.styles if s.style_id == sid), None)
        while st is not None:
            if st.element.find(f"{W('pPr')}/{W('pageBreakBefore')}") is not None:
                return True
            st = st.base_style
        return False

    gaps = 0
    for p in list(body.iterchildren(W("p"))):
        prev = p.getprevious()
        if prev is None or prev.tag != W("tbl") or ptext(p).strip() \
                or any(p.iter(W("drawing"), W("sectPr"), W("br"))) or not breaks_before(p.getnext()):
            continue
        body.remove(p)
        gaps += 1
    if gaps:
        log.append(f"прибрано порожніх абзаців між таблицею і заголовком з нової сторінки: {gaps}")

    d.save(dst)
    print("\n".join(log))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], "--repo" in sys.argv)

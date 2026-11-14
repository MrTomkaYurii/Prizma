"""Презентація до захисту «ПРИЗМА»: генератор 30 слайдів 1920×1080 з однієї сітки.

Вимоги автора (09.11.2026): біло-чорні тони, кольорові лише рисунки, суворо структуровано; показати весь потік
«проблема → задум → дані → моделі → індекс → результати (що досягнуто, що ні й чому) → система → висновки», а не
розділи записки; на кожному слайді — преамбула (що тут і яке питання вирішуємо), тіло, «Результат:» (2–3 речення),
джерела за ДСТУ 8302:2015 (з thesis/build/sources.yaml), «N / 30», нотатки доповідача; математика — декларативно.
Числа — з записки v2 (звірені зі звітами). Запуск: python build_deck.py → slides/*.html; далі render_check.py,
export_pptx.py, export_html.py.
"""
import json
import re
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FIG = ROOT / "thesis" / "figures" / "v2" / "slides"
IMGD = HERE / "img"
OUT = HERE / "slides"
SRC = yaml.safe_load((ROOT / "thesis" / "build" / "sources.yaml").read_text(encoding="utf-8"))

INK, INK2, MUTE, LINE, SOFT = "#111111", "#3f3f3f", "#767676", "#cfcfcf", "#f2f2f2"
HL = "#e9eef6"
SERIF = "Georgia, 'Times New Roman', serif"
SANS = "Calibri, Arial, sans-serif"
STEPS = ["Проблема", "Задум", "Дані", "Перевірка", "Індекс", "Застосунок", "Висновки"]
M = {"M1": "#2a78d6", "M2": "#6250d6", "M3": "#1a9e6e", "M4": "#e0662e", "M5": "#c8364a"}
X0, XW = 112, 1696
K = 1.18                               # масштаб кегля тіла слайда
BT, BH = 290, 478                      # верх і висота тіла слайда
RT = 784                               # верх блока «Результат:»
RH = 172                               # висота блока «Результат:»


# ---------------------------------------------------------------- компоненти
def nav(step):
    cells = []
    for k, name in enumerate(STEPS):
        if k == step:
            st = f"background:{INK};color:#ffffff;font-weight:700"
        elif k < step:
            st = f"background:#e4e4e4;color:{INK2}"
        else:
            st = f"background:#ffffff;color:{MUTE};border:1px solid {LINE}"
        cells.append(f'<p style="flex:1;font-size:20px;line-height:34px;height:36px;text-align:center;{st}">{name}</p>')
    return (f'<div style="position:absolute;left:{X0}px;top:28px;width:{XW}px;height:36px;display:flex;gap:6px">'
            + "".join(cells) + "</div>")


def header(topic, title, pre):
    return (f'<p style="position:absolute;left:{X0}px;top:84px;width:{XW}px;font-size:21px;letter-spacing:2px;'
            f'text-transform:uppercase;color:{MUTE};font-weight:700">{topic}</p>'
            f'<h2 style="position:absolute;left:{X0}px;top:112px;width:{XW}px;font-family:{SERIF};font-size:48px;'
            f'font-weight:700;line-height:58px;color:{INK};white-space:nowrap">{title}</h2>'
            f'<div style="position:absolute;left:{X0}px;top:178px;width:{XW}px;height:2px;background:{INK}"></div>'
            f'<p style="position:absolute;left:{X0}px;top:192px;width:{XW}px;font-size:31px;line-height:39px;'
            f'color:{INK2}">{pre}</p>')


def result(text, top=RT):
    return (f'<div style="position:absolute;left:{X0}px;top:{top}px;width:{XW}px;height:{RH}px;background:{SOFT};'
            f'border-left:8px solid {INK};display:flex;align-items:center">'
            f'<p style="font-size:31px;line-height:40px;color:{INK};padding:0 30px"><b>Результат:</b> {text}</p></div>')


def footer(n, total, keys=(), top=966, fn=""):
    lines = (footnote(fn) if fn else "") + "".join(f'<p style="font-size:14px;line-height:18px;color:{MUTE}">{i}.&nbsp;{SRC[k].strip()}</p>'
                    for i, k in enumerate(keys, 1))
    return (f'<div style="position:absolute;left:{X0}px;top:{top}px;width:1540px">{lines}</div>'
            f'<p style="position:absolute;left:{X0 + XW - 120}px;top:1036px;width:120px;text-align:right;font-size:20px;'
            f'color:{MUTE}">{n} / {total}</p>')


def footnote(lines):
    """Пояснення термінів (зноски) — між «Результат:» і літературою, жовте підсвічення; рядок на термін."""
    lines = [lines] if isinstance(lines, str) else lines
    return (f'<div style="width:{XW}px;background:#fff8cc;border-left:6px solid #FFD400;padding:5px 14px;margin-bottom:6px">'
            + "".join(f'<p style="font-size:21px;line-height:28px;color:{INK}">{t}</p>' for t in lines) + "</div>")


def body(html, top=BT):
    return f'<div style="position:absolute;left:{X0}px;top:{top}px;width:{XW}px;height:{BH}px">{html}</div>'


def box(html, left, top, width, extra=""):
    return f'<div style="position:absolute;left:{left}px;top:{top}px;width:{width}px;{extra}">{html}</div>'


def img(path, w, h, left=0, top=0):
    h = min(h, BH - top)                # рисунок не заходить на «Результат:»
    return (f'<img src="{Path(path).as_uri()}" style="position:absolute;left:{left}px;top:{top}px;width:{w}px;'
            f'height:{h}px;object-fit:contain">')


def para(text, size=24, color=INK, extra=""):
    size = round(size * K)
    return f'<p style="font-size:{size}px;line-height:{round(size * 1.3)}px;color:{color};{extra}">{text}</p>'


def bullets(items, size=24, gap=12):
    size = round(size * K)
    return (f'<div style="display:flex;flex-direction:column;gap:{gap}px">'
            + "".join(f'<p style="font-size:{size}px;line-height:{round(size * 1.3)}px;color:{INK};padding-left:26px;'
                      f'text-indent:-26px">–&nbsp;&nbsp;{t}</p>' for t in items) + "</div>")


def table(head, rows, widths, size=21, hl=()):
    size = round(size * K)
    hl = hl if isinstance(hl, (list, tuple, set)) else [hl]
    th = "".join(f'<th style="width:{w}%;font-size:{size}px;line-height:{round(size * 1.25)}px;padding:10px 14px;'
                 f'text-align:left;background:{INK};color:#ffffff;font-weight:700">{h}</th>' for h, w in zip(head, widths))
    trs = []
    for k, r in enumerate(rows):
        bg = HL if k in hl else (SOFT if k % 2 else "#ffffff")
        tds = "".join(f'<td style="font-size:{size}px;line-height:{round(size * 1.25)}px;padding:9px 14px;'
                      f'border-bottom:1px solid {LINE};background:{bg};color:{INK}">{c}</td>' for c in r)
        trs.append(f"<tr>{tds}</tr>")
    return f'<table style="width:100%;border-collapse:collapse"><tr>{th}</tr>{"".join(trs)}</table>'


def card(value, label, w, h=176, left=0, top=0):
    return (f'<div style="position:absolute;left:{left}px;top:{top}px;width:{w}px;height:{h}px;border:2px solid {INK};'
            f'padding:16px 22px;display:flex;flex-direction:column;justify-content:center;gap:6px">'
            f'<p style="font-family:{SERIF};font-size:52px;line-height:58px;font-weight:700;color:{INK}">{value}</p>'
            f'<p style="font-size:{round(21 * K)}px;line-height:{round(27 * K)}px;color:{INK2}">{label}</p></div>')


def chain(active):
    parts = [f'<p style="font-size:21px;line-height:32px;color:{MUTE}">Публікація&nbsp;→</p>']
    names = {"M1": "техніки", "M2": "фрагменти", "M3": "події", "M4": "політичний шар", "M5": "спростування"}
    for k, n in names.items():
        st = (f"background:{M[k]};color:#ffffff;font-weight:700" if k == active
              else f"border:1px solid {LINE};color:{MUTE}")
        parts.append(f'<p style="font-size:21px;line-height:32px;padding:0 12px;{st}">{k} · {n}</p>')
    parts.append(f'<p style="font-size:21px;line-height:32px;color:{MUTE}">→&nbsp;SQI-E</p>')
    return (f'<div style="position:absolute;left:0;top:0;width:{XW}px;height:34px;display:flex;gap:10px;'
            f'align-items:center">' + "".join(parts) + "</div>")


def note(text, size=19):
    size = round(size * K)
    return (f'<p style="font-size:{size}px;line-height:{round(size * 1.35)}px;color:{INK2};background:{SOFT};'
            f'padding:9px 16px">{text}</p>')


def sq(k):
    return f'<span style="color:{M[k]};font-weight:700">■</span> {k}'


def slide(sid, step, topic, title, pre, inner, res, n, total, keys=(), notes="", rt=RT, fn="", bt=BT):
    return "\n".join([
        f'<section id="{sid}" style="background:#FFFFFF;color:{INK};font-family:{SANS};position:relative;'
        f'width:1920px;height:1080px;overflow:hidden">',
        nav(step), header(topic, title, pre), body(inner, bt), result(res, rt),
        footer(n, total, keys, rt + RH + 10 if (rt != RT or fn) else 966, fn),
        f"<aside>{notes}</aside></section>"])


def plain(sid, inner, n, total, notes):
    return (f'<section id="{sid}" style="background:#FFFFFF;color:{INK};font-family:{SANS};position:relative;'
            f'width:1920px;height:1080px;overflow:hidden">{inner}'
            f'<p style="position:absolute;left:{X0 + XW - 120}px;top:1036px;width:120px;text-align:right;font-size:20px;'
            f'color:{MUTE}">{n} / {total}</p><aside>{notes}</aside></section>')



# короткі формулювання гіпотез — у дужках після кожної згадки H1…H6 (вимога автора 09.11.2026)
HYP = {"1": "тема «псує» рейтинг", "2": "порівняння на одній події точніше", "3": "мова «псує» оцінку детектора",
       "4": "переклади прибирають мовне зміщення", "5": "рейтинг відрізняє групи, а не мови", "6": "замовчування — ознака ненадійності"}
_PROTECT = re.compile(r'(<h2.*?</h2>|<p[^>]*text-transform:uppercase[^>]*>.*?</p>|<aside>.*?</aside>)', re.S)
_H = re.compile(r'(?<![\w>])H([1-6])(?![\w])(?!</b>)(?!\s*—)(?!\s*\()')


def expand_hyp(html):
    parts = _PROTECT.split(html)
    out = []
    for k, part in enumerate(parts):
        if k % 2 == 1:          # захищені фрагменти: заголовок, тема слайда, нотатки, теги
            out.append(part)
            continue
        out.append(_H.sub(lambda m: f"H{m.group(1)} ({HYP[m.group(1)]})", part))
    return "".join(out)

# ================================================================== слайди
def build():
    L = []

    def cover(n, t):
        return plain("cover", f'''
<p style="position:absolute;left:{X0}px;top:70px;width:{XW}px;text-align:center;font-size:24px;line-height:32px;color:{INK2}">Міністерство освіти і науки України<br>Тернопільський національний технічний університет імені Івана Пулюя<br>Факультет комп'ютерно-інформаційних систем і програмної інженерії · Кафедра комп'ютерних наук</p>
<div style="position:absolute;left:{X0}px;top:214px;width:{XW}px;height:2px;background:{INK}"></div>
<p style="position:absolute;left:{X0}px;top:262px;width:{XW}px;text-align:center;font-size:24px;letter-spacing:3px;text-transform:uppercase;color:{MUTE};font-weight:700">Кваліфікаційна робота магістра · 122 Комп'ютерні науки</p>
<h1 style="position:absolute;left:220px;top:320px;width:1480px;text-align:center;font-family:{SERIF};font-size:54px;line-height:68px;font-weight:700;color:{INK}">Розроблення гібридного нейромережевого конвеєра для оцінювання надійності новинних джерел за ознаками політичних маніпуляцій</h1>
<p style="position:absolute;left:{X0}px;top:556px;width:{XW}px;text-align:center;font-size:30px;line-height:40px;color:{INK2}">Система «ПРИЗМА» · індекс SQI-E — оцінка надійності джерела з поправкою на подію та мову</p>
<div style="position:absolute;left:{X0}px;top:660px;width:{XW}px;height:1px;background:{LINE}"></div>
<p style="position:absolute;left:520px;top:712px;width:420px;font-size:26px;line-height:34px;color:{MUTE}">Виконав: студент групи <span style="background:#fff59d">СНнм-6_</span></p>
<p style="position:absolute;left:960px;top:712px;width:440px;font-size:26px;line-height:34px;color:{INK};font-weight:700">Томка Юрій Ярославович</p>
<p style="position:absolute;left:1400px;top:740px;width:300px;font-size:26px;color:{INK}">______________</p>
<p style="position:absolute;left:520px;top:800px;width:420px;font-size:26px;line-height:34px;color:{MUTE}">Керівник: к.т.н., доцент</p>
<p style="position:absolute;left:960px;top:800px;width:440px;font-size:26px;line-height:34px;color:{INK};font-weight:700">Фриз Михайло Євгенович</p>
<p style="position:absolute;left:1400px;top:828px;width:300px;font-size:26px;color:{INK}">______________</p>
<p style="position:absolute;left:{X0}px;top:960px;width:{XW}px;text-align:center;font-size:24px;color:{MUTE}">Тернопіль — 2026</p>''', n, t,
            "Шановні члени комісії! Тема роботи — гібридний нейромережевий конвеєр для оцінювання надійності новинних джерел за ознаками маніпуляцій. Система має назву «ПРИЗМА», головний результат — індекс SQI-E: оцінка надійності джерела з поправкою на подію та мову.")
    L.append(("cover", cover))

    # ---------------- ПРОБЛЕМА
    def s2(n, t):
        cw = (XW - 3 * 32) // 4
        cards = [("505", "інцидентів іноземного маніпулювання інформацією (FIMI*) у 2024 р. [1]"),
                 ("52 %", "опитаних регулярно читають новинні канали Telegram [2]"),
                 ("72 %", "мешканців великих міст отримують новини з Telegram [3]"),
                 ("0,494", "найвища macro-F1 виявлення 10 технік маніпуляції на змаганні UNLP 2025** [4]")]
        inner = "".join(
            f'<div style="position:absolute;left:{k * (cw + 32)}px;top:0;width:{cw}px;height:184px;border:2px solid {INK};'
            f'padding:12px 24px;display:flex;flex-direction:column;justify-content:flex-start;gap:2px">'
            f'<p style="font-family:{SERIF};font-size:60px;line-height:64px;font-weight:700;color:{INK}">{v}</p>'
            f'<p style="font-size:26px;line-height:31px;color:{INK2}">{lab}</p></div>' for k, (v, lab) in enumerate(cards))
        inner += box(bullets([
            "ручний моніторинг дає глибокий вердикт щодо окремого матеріалу, проте не покриває потоку публікацій [5];",
            "автоматичні детектори маніпулятивних технік на рівні окремого тексту вже мають прийнятну якість [4];",
            "оцінку <b>джерела</b> отримують зовнішніми мітками видань [6] або простим усередненням оцінок його публікацій."],
            23.5, 10), 0, 206, XW)
        return slide("problem", 0, "Проблема · масштаб", "Потік маніпуляцій більший, ніж може перевірити людина",
                     "<b>Актуальність:</b> Telegram став основним джерелом новин в Україні й водночас каналом інформаційних операцій [1–3].<br>"
                     "<b>Питання:</b> чому потрібна автоматична оцінка надійності саме джерел, а не лише окремих текстів?", inner,
                     "встановлено, що ручна перевірка слабко піддається масштабуванню [5], тоді як автоматичні детектори технік "
                     "на рівні окремого тексту вже досягли достатньої якості [4]. Проте бракує обґрунтованих методів переходу від оцінок "
                     "окремих текстів до оцінки джерела [6]; саме цей перехід є предметом роботи.",
                     n, t, ["eeas2025", "rating2025", "internews2025", "kyslyi2025", "nakov2021", "baly2018"],
                     "Актуальність: Telegram — основне джерело новин в Україні і водночас канал інформаційних операцій. "
                     "Цифри: у звіті EEAS за 2024 рік зафіксовано 505 інцидентів іноземного маніпулювання інформацією, у них задіяно близько 38 тисяч каналів. "
                     "52 % опитаних регулярно читають новини в Telegram, у великих містах — 72 %. "
                     "Водночас найкращий детектор технік маніпуляції на змаганні UNLP 2025 має macro-F1 0,494 — тобто детектори окремих текстів уже працюють. "
                     "Ручна перевірка фактчекерів глибока, але не масштабується; а оцінку джерела досі отримують зовнішніми мітками або простим усередненням. "
                     "Перехід від оцінок текстів до оцінки джерела — предмет роботи.",
                     rt=648, fn=["<b>* FIMI</b> (Foreign Information Manipulation and Interference) — скоординовані дії іноземних акторів "
                                "з маніпулювання інформацією; термін ЄС [1].",
                                "<b>** UNLP 2025</b> — відкрите змагання з виявлення маніпуляцій в українських Telegram-постах "
                                "(пости українською й російською, розмітка Texty.org.ua) [4]."])
    L.append(("problem", s2))

    def s2b(n, t):
        dims = [("Фактична точність", "чи публікує неправдиві твердження, чи виправляє помилки",
                 "NewsGuard, MBFC (factual reporting); частка матеріалів, спростованих фактчекерами [1; 2]", False),
                ("Редакційні стандарти", "відокремлення новин і думок, прозорість власника, посилання на джерела",
                 "білий список ІМІ [3]", False),
                ("Ознаки маніпуляцій — ця робота", "чи тисне подача емоціями, чи підмінює аргументи (10 технік)",
                 "оцінка поста, рейтинг джерела 0–100", True)]
        w = (XW - 2 * 24) // 3
        top = ""
        for k, (h, c, m, ours) in enumerate(dims):
            top += (f'<div style="position:absolute;left:{k * (w + 24)}px;top:0;width:{w}px;height:150px;border:{3 if ours else 1}px solid {INK};'
                    f'background:{HL if ours else "#ffffff"};padding:10px 16px">'
                    f'<p style="font-size:24px;line-height:29px;font-weight:700">{h}</p>'
                    f'<p style="font-size:21px;line-height:26px;color:{INK2}"><b style="color:{INK}">Критерії:</b> {c}</p>'
                    f'<p style="font-size:21px;line-height:26px;color:{INK2}"><b style="color:{INK}">Метрики:</b> {m}</p></div>')
        groups = [("Емоційний тиск", [("#FF3B30", "апеляція до страху"), ("#FF6A2B", "страх, невизначеність, сумнів"), ("#FF9F1C", "навантажена лексика")]),
                  ("Штучний позитив", [("#FFD400", "ейфорія"), ("#C6E33A", "блискучі узагальнення")]),
                  ("Соціальний тиск і штампи", [("#3DDC84", "«усі так роблять»"), ("#2EC4B6", "кліше")]),
                  ("Спотворення аргументації", [("#3A9BFF", "вибірковість фактів"), ("#6B73FF", "«а у вас…»"), ("#A76BFF", "солом'яне опудало")])]
        fs = 21
        cols = ["", ""]
        for k, (g, items) in enumerate(groups):
            html = f'<p style="font-size:{fs}px;line-height:26px;font-weight:700;margin-top:4px">{g}</p>'
            html += "".join(f'<p style="font-size:{fs}px;line-height:26px;color:{INK2}"><span style="display:inline-block;width:15px;height:15px;'
                            f'background:{c};margin-right:9px;vertical-align:-1px"></span>{nm}</p>' for c, nm in items)
            cols[k % 2] += html
        tech = (f'<p style="font-size:22px;line-height:28px;font-weight:700">Критерії: 10 технік таксономії UNLP 2025 [4]</p>'
                f'<div style="display:flex;gap:24px"><div style="flex:1">{cols[0]}</div><div style="flex:1">{cols[1]}</div></div>')
        metrics = [("оцінка поста", "найсильніша техніка в пості (зважений максимум ймовірностей), 0–1"),
                   ("рейтинг джерела", "середнє оцінок усіх постів каналу — агрегація «публікація → джерело», як у [5; 6]"),
                   ("шкала", "SQI = 100 × (1 − середнє): 0 — найменш, 100 — найбільш надійне")]
        met = (f'<p style="font-size:22px;line-height:28px;font-weight:700">Метрики</p>'
               + "".join(f'<p style="font-size:21px;line-height:27px;color:{INK2};margin-top:6px"><b style="color:{INK}">{h}</b> — {d}</p>' for h, d in metrics))
        inner = top + box(tech, 0, 172, 820) + box(met, 870, 172, 826)
        return slide("rating", 0, "Проблема · що вимірюємо", "Надійність джерела за ознаками маніпуляцій",
                     "<b>Питання:</b> з яких вимірів складається надійність джерела і як виміряти її за маніпулятивними техніками?", inner,
                     "надійність джерела має кілька вимірів [1–3]; робота вимірює один — надійність за ознаками маніпуляцій: від 10 технік у пості [4] "
                     "до оцінки джерела 0–100. Фактичну точність система показує через збіги зі спростуваннями, але в цю оцінку вона не входить.",
                     n, t, ["lin2023", "baly2018", "imi2026white", "kyslyi2025", "zhou2021", "bianchi2024"],
                     "Надійність джерела — це кілька вимірів: фактична точність, як у NewsGuard чи MBFC; редакційні стандарти, як у білому списку ІМІ; "
                     "і маніпулятивність подачі. Ми вимірюємо саме третій — надійність за ознаками маніпуляцій. Критерії — 10 технік таксономії UNLP у чотирьох групах. "
                     "Метрики: оцінка поста — найсильніша техніка; рейтинг джерела — середнє оцінок постів; шкала 0–100. "
                     "Фактичну точність система теж показує — через збіги зі спростуваннями фактчекерів, — але в цю оцінку не змішує.",
                     bt=250, rt=724)
    L.append(("rating", s2b))

    def s3(n, t):
        ST = "#1f5fa8"   # колір статусу твердження: факт / припущення
        items = [("Обсяг — шум", "якщо в каналу лише кілька постів, одна випадкова оцінка сильно зсуває середнє; "
                                 "засіб — згладжування до загального середнього",
                  "встановлений факт [1]"),
                 ("Мова — зміщення детектора", "детектор оцінює ті самі техніки по-різному залежно від мови: нейромережа вчиться на «ярликах», "
                                               "а в навчальних даних UNLP маніпулятивні 61,9 % українських і 75,5 % російських постів",
                  "механізм відомий [2]; для детекторів маніпуляцій uk/ru не перевірено — наше припущення, підкріплене даними [3]"),
                 ("Подія — техніки, типові для теми", "про обстріли всі джерела пишуть зі страхом і навантаженою лексикою; власна маніпуляція "
                                                      "джерела — лише те, що понад рівень інших джерел на тій самій події",
                  "прямих досліджень для рейтингу джерел немає; порівняння на одній історії — для партійних медіа [4]; наше припущення")]
        sz = round(18.5 * K)
        blocks = "".join(f'<p style="font-size:{sz}px;line-height:{round(sz * 1.28)}px;color:{INK};border-left:5px solid {INK};'
                         f'padding:2px 0 2px 16px;margin-bottom:14px"><b>{h}:</b> {t} '
                         f'<span style="color:{ST};font-style:italic">({st})</span></p>' for h, t, st in items)
        inner = (img(FIG / "1_rating_mixture.png", 780, 330, left=0, top=0)
                 + box(note("Техніки прив’язані до подій і по-різному оцінюються різними мовами. <b>Шум</b> (обсяг) зменшується з даними, "
                            "<b>зміщення</b> (мова, подія) — ні, тому потребує окремої поправки."), 0, 350, 780)
                 + box(blocks, 820, 0, 876))
        return slide("bias", 0, "Проблема · що спотворює рейтинг", "Що спотворює рейтинг: шум обсягу, мова і подія",
                     "<b>Питання:</b> як відокремити маніпулятивні техніки самого джерела від впливу мови, події й обсягу даних у рейтингу надійності?", inner,
                     "щоб рейтинг надійності відображав маніпуляції самого джерела, треба відокремити три сторонні впливи. Шум обсягу усуває відоме згладжування [1]; "
                     "мовне зміщення детектора [2; 3] і техніки, типові для події [4], — систематичні й у корпусі збігаються з групою джерел, тому потребують окремих поправок.",
                     n, t, ["casella1985", "geirhos2020", "kyslyi2025", "morlan2025"],
                     "Отже, рейтинг за ознаками маніпуляцій — середнє оцінок постів. Але в це середнє, крім технік самого джерела, потрапляє ще дещо: випадковий шум і систематичні зміщення. Різниця важлива: шум зникає, коли даних більше, зміщення — ні. "
                     "Шум обсягу — встановлений факт з відомим засобом. Мова — механізм ярликів відомий, але для детекторів маніпуляцій українською й російською ніхто не перевіряв; "
                     "у навчальних даних російські пости частіше маніпулятивні — це наше припущення, підкріплене даними. "
                     "Подія — наше припущення: прямих досліджень немає. Чому саме мова й подія: це систематичні чинники, які в нашому корпусі збігаються з групою джерел — "
                     "канали з переліків майже всі російськомовні. Тому оцінку треба будувати з поправкою саме на них. "
                     "Інші чинники — жанр і довжина тексту, цитування при спростуванні, час — віднесено до обмежень.")
    L.append(("bias", s3))

    def s4(n, t):
        sz = round(20 * K)
        top = (para("<b>Мета</b> — розробити гібридний нейромережевий конвеєр, який виявляє маніпулятивні техніки в окремих публікаціях "
                    "і на цій основі оцінює надійність новинного джерела так, щоб оцінка відображала поведінку джерела, а не склад подій чи мову публікацій.", 22.5)
               + f'<div style="display:flex;gap:40px;margin:12px 0 12px">'
               f'<p style="flex:1;font-size:{sz}px;line-height:{round(sz * 1.3)}px;color:{INK2}"><b style="color:{INK}">Об’єкт</b> — процес '
               f'автоматизованого виявлення маніпулятивного впливу в новинах і оцінювання надійності їх джерел.</p>'
               f'<p style="flex:1;font-size:{sz}px;line-height:{round(sz * 1.3)}px;color:{INK2}"><b style="color:{INK}">Предмет</b> — нейромережеві '
               f'моделі виявлення маніпулятивних технік і методи агрегації їх оцінок до рівня джерела.</p></div>')
        rows = [["1", "Проаналізувати проблему й наявні методи, визначити чинники, що спотворюють оцінку джерела, і сформулювати гіпотези"],
                ["2", "Зібрати корпус україно- й російськомовних Telegram-каналів і онлайн-видань, підготувати розмічені навчальні дані"],
                ["3", "Обрати й навчити нейромережеві моделі виявлення маніпулятивних технік і пояснення результату"],
                ["4", "Розробити метод оцінювання надійності джерела з поправкою на подію та мову"],
                ["5", "Експериментально перевірити якість моделей і висунуті гіпотези"],
                ["6", "Реалізувати програмну систему з обробкою нових публікацій у реальному часі"]]
        inner = top + table(["№", "Задачі"], rows, [5, 95], 18)
        return slide("goal", 0, "Мета і задачі", "Мета: виявлення технік і неупереджена оцінка джерела",
                     "<b>Питання:</b> що саме має бути отримано і через які кроки до цього дійти?", inner,
                     "мета охоплює два рівні: публікацію (які маніпулятивні техніки є в тексті й де саме) і джерело (оцінка надійності без впливу "
                     "подій і мови). Шість задач ведуть від аналізу й гіпотез через дані й моделі до методу оцінки, перевірки й робочої системи.",
                     n, t, [], "Мета має два рівні. Перший — публікація: система показує, які маніпулятивні техніки є в тексті і де саме. "
                     "Другий — джерело: на основі оцінок публікацій система оцінює надійність джерела, і ця оцінка не має залежати від того, про які події і якою мовою воно пише. "
                     "Шість задач — від аналізу проблеми до робочої системи.")
    L.append(("goal", s4))

    def s5(n, t):
        def idea(title, rows):
            return (f'<p style="font-size:{round(21 * K)}px;line-height:{round(28 * K)}px;font-weight:700;background:{INK};color:#ffffff;'
                    f'padding:8px 14px">{title}</p>'
                    + table(["Питання", "Гіпотеза", "Підтверджено, якщо…"], rows, [22, 40, 38], 18))
        a_rows = [["1. Чи є проблема?", "<b>H1</b> — тема «псує» рейтинг",
                   "пости про війну оцінено значуще* гірше"],
                  ["2. Чи виправляється?", "<b>H2</b> — порівняння на одній події [1] робить рейтинг точнішим",
                   "рейтинг краще відрізняє білий список ІМІ від переліків СБУ/РНБО"],
                  ["3. Чи кращий рейтинг?", "<b>H6</b> — замовчування подій — ознака ненадійності",
                   "рейтинг з цим сигналом краще відрізняє групи джерел"]]
        b_rows = [["1. Чи є проблема?", "<b>H3</b> — мова «псує» оцінку детектора",
                   "переклад на російську значуще* підвищує оцінку, на українську — знижує"],
                  ["2. Чи виправляється?", "<b>H4</b> — донавчання на перекладах [2] прибирає мовне зміщення",
                   "зміщення меншає, а якість падає не більше ніж на 0,01** [3]"],
                  ["3. Чи кращий рейтинг?", "<b>H5</b> — після поправок рейтинг відрізняє групи, а не мови",
                   "різниця мов незначуща*, різниця груп — значуща*"]]
        sz = round(20 * K)
        inner = (f'<p style="font-size:{sz}px;line-height:{round(sz * 1.3)}px;color:{INK2};margin-bottom:14px">Кожну ідею перевіряємо трьома питаннями: '
                 f'<b style="color:{INK}">чи справді є спотворення → чи можна його виправити → чи стає рейтинг джерела точнішим</b>. '
                 f'Якщо спотворення немає, ідею спростовано.</p>'
                 + '<div style="display:flex;gap:36px">'
                 + f'<div style="flex:1">{idea("Ідея А: подія спотворює рейтинг", a_rows)}</div>'
                 + f'<div style="flex:1">{idea("Ідея Б: мова спотворює рейтинг", b_rows)}</div></div>'
                 )
        return slide("hyp", 0, "Гіпотези", "Від двох ідей — до гіпотез, що їх підтвердять або спростують",
                     "", inner,
                     "з двох ідей виведено шість гіпотез — по три для події й мови. Ідею вважаємо підтвердженою, якщо підтверджено її ланцюжок; "
                     "критерії записано до експериментів (13.10.2026), що виключає підгонку висновків під отримані числа.",
                     n, t, ["morlan2025", "kaushik2020", "piaggio2012"],
                     "Зі слайда 3 маємо дві ідеї: подія і мова можуть спотворювати рейтинг. Кожну перевіряємо питаннями: чи є проблема, чи виправляється, чи кращий рейтинг. "
                     "Для події це H1, H2 і H6 — чи покращує рейтинг врахування того, про які події джерело мовчить; для мови — H3, H4 і H5. "
                     "Критерії записано до експериментів. Допуск 0,01 на якість означає: виправлення не має погіршити детектор більше, ніж різниця між 2-м і 3-м місцями змагання UNLP.",
                     bt=212, rt=730, fn=["<b>* значуще</b> — 90 % інтервал різниці (бутстреп) не містить нуля, тобто ефект не пояснюється випадковістю вибірки.",
                                 "<b>** 0,01</b> — менше за різницю між 2-м і 3-м місцями змагання UNLP 2025 (0,014): виправлення не має робити детектор помітно гіршим."])
    L.append(("hyp", s5))

    def s6(n, t):
        Y, N = "✓", "—"
        rows = [["Виявлення технік у тексті: UNLP 2025 [1]", "знаходить техніки маніпуляції в окремому тексті", "текст", N, N],
                ["Профілювання медіа [2]; рейтинги доменів LLM [3]", "оцінює видання за зовнішніми мітками або мовною моделлю", "джерело", N, N],
                ["Тест перекладу для токсичності [4]", "той самий твіт німецькою на 8,5 % «токсичніший», ніж англійською", "текст", N, "✓ (токсичність, de/en)"],
                ["Контрфактичні пари [5]", "навчання на парах «той самий зміст — інша ознака» прибирає хибні ознаки", "текст", N, "✓ (не для uk/ru)"],
                ["Порівняння на одній історії [6]", "порівнює медіа на тих самих новинах", "джерело", "✓ (партійні медіа)", N],
                ["<b>Ця робота</b>", "<b>техніки в тексті → оцінка джерела з поправками й інтервалом</b>", "<b>текст + джерело</b>", "<b>✓</b>", "<b>✓ тест перекладу uk/ru</b>"]]
        inner = table(["Підхід", "Що робить", "Рівень", "Техніки в контексті події*", "Техніки й мова**"], rows, [25, 37, 12, 13, 13], 16.5, hl=5)
        return slide("gap", 0, "Аналіз підходів", "Наявні підходи не контролюють подію й мову на рівні джерела",
                     "<b>Питання:</b> що вже вміють наявні підходи і чого їм бракує для чесної оцінки джерела?", inner,
                     "мовне зміщення класифікаторів показано в суміжній задачі [4], засоби контролю [5; 6] — в інших задачах; оцінки джерел не контролюють ні подію, ні мову. "
                     "У переглянутих роботах (ACL Anthology, arXiv, станом на 09.11.2026) їх поєднання для оцінки джерела за маніпулятивними техніками не виявлено.",
                     n, t, ["kyslyi2025", "baly2018", "yang2025", "nogara2025", "kaushik2020", "morlan2025"],
                     "Порівняння наявних підходів. Детектори технік працюють з окремим текстом. Оцінки джерел — профілювання медіа і рейтинги доменів мовними моделями — не контролюють ні подію, ні мову. "
                     "Засоби контролю існують, але в інших задачах: контрфактичні пари — для класифікаторів тексту, порівняння на одній історії — для партійних медіа. "
                     "У розглянутих роботах їх не поєднано для оцінки джерела маніпуляцій — це і робить ця робота.",
                     bt=246, rt=652, fn=["<b>* техніки в контексті події</b> — частота технік залежить від події (обстріли → страх, навантажена лексика), "
                                 "тому техніки джерела порівнюють з іншими джерелами на тій самій події.",
                                 "<b>** техніки й мова</b> — чи змінюється оцінка технік лише від мови тексту (той самий зміст українською й російською)."])
    L.append(("gap", s6))

    # ---------------- ЗАДУМ
    def s7(n, t):
        inner = (img(FIG / "2_post_path.png", 1080, 520, left=0, top=0)
                 + box(bullets(["<b>M1</b> визначає 10 технік маніпуляції;",
                                "<b>M3</b> знаходить подію й інші джерела на ній;",
                                "поправка на подію й агрегація дають <b>SQI-E</b>;",
                                "<b>M2, M4, M5</b> і модуль фото пояснюють, <i>чому</i> пост маніпулятивний."], 22, 12), 1130, 0, 566))
        return slide("path", 5, "Застосунок · конвеєр", "Кожна публікація проходить п'ять нейромереж",
                     "<b>Питання:</b> як навчені моделі й метод SQI-E складаються в єдиний конвеєр і які з них впливають на оцінку джерела?", inner,
                     "в оцінку джерела входять лише M1 і M3, тож метод можна перевірити незалежно від моделей пояснень. "
                     "Решта моделей показує користувачу фрагменти, мішені й спростування на сторінці новини.",
                     n, t, [], "Шлях однієї публікації. Ліворуч те, що впливає на оцінку джерела, праворуч — пояснення для користувача.")
    L.append(("path", s7))

    def s7b(n, t):
        formula = (f'<div style="border:2px solid {INK};background:{SOFT};padding:8px 20px">'
                   f'<p style="font-family:{SERIF};font-size:28px;line-height:36px;text-align:center">'
                   f'SQI = 100 · (1 − згладжене середнє<sub>ω</sub> [ max<sub>j</sub> p<sub>j</sub><sup>мова</sup>(пост) − рівень події ])</p>'
                   f'<p style="font-size:19px;line-height:24px;text-align:center;color:{INK2}">p<sub>j</sub> — ймовірність техніки j; '
                   f'«мова» — детектор з мовною корекцією; рівень події — середнє інших джерел на тій самій події; ω — вага давності</p></div>')
        A, B = "<b>Ідея А</b>", "<b>Ідея Б</b>"
        rows = [["<b>10 маніпулятивних технік</b>", "основа: сигнал поста — найсильніша техніка; ваги рівні, ймовірності калібровані [1; 2]", "1 детектор", "—"],
                ["Мовна корекція", "оцінка технік не залежить від мови тексту", "2 корекція мови", f"{B}: H3, H4"],
                ["Поправка на подію", "техніки, типові для події в усіх джерел, віднімаються", "3–4 події, поправки", f"{A}: H1, H2"],
                ["Замовчування подій", "пропущені джерелом події як ознака ненадійності", "4 поправки", f"{A}: H6"],
                ["Давність, згладжування, інтервал", "свіжі пости важать більше (30 діб); мале джерело наближається до середнього; 90 % інтервал [3]", "5 агрегація", "відомий засіб; давність — проєктне рішення"],
                ["Підсумковий рейтинг", "розрізняє групи джерел, а не мови", "5 агрегація", f"{B}: H5"]]
        inner = (formula + '<div style="height:10px"></div>'
                 + table(["Складова індексу", "Роль", "Блок", "Покращення через гіпотезу"], rows, [17, 35, 10, 38], 15.5, hl=0))
        return slide("idx", 1, "Задум · архітектура індексу", "Інтегральний індекс: техніки, поправки, агрегація",
                     "<b>Питання:</b> з яких складових складається індекс надійності і які з них можна покращити через перевірку гіпотез?", inner,
                     "індекс інтегральний: основа — 10 технік, далі поправки й агрегація; складові задають блоки конвеєра, а ідеї А і Б — "
                     "де можливе покращення. Підсвітка місця техніки в тексті, мішені, спростування й фото пояснюють оцінку, але на число індексу не впливають.",
                     n, t, ["kyslyi2025", "platt1999", "casella1985"],
                     "Індекс інтегральний. Основа — 10 маніпулятивних технік: сигнал поста — найсильніша техніка, ваги рівні, ймовірності калібровані. "
                     "Далі складові, кожна з яких відповідає блоку конвеєра: мовна корекція, поправка на подію, замовчування, давність, згладжування з інтервалом. "
                     "Частину з них можна покращити через гіпотези: мовну корекцію й підсумок — ідея Б, поправку на подію й замовчування — ідея А. "
                     "Поправки не прибирають маніпуляції: знімається лише те, що додає детектор через мову, і те, що типове для події. "
                     "Фрагменти, мішені, спростування й фото — пояснення для користувача, в індекс не входять; політичний шар ми перевіряли — до індексу він не додає.",
                     bt=250, rt=760)
    L.append(("idx", s7b))

    def s8(n, t):
        steps = [("1", "Детектор технік", "оцінює 10 технік у кожному пості", "Gemma 2-2B + LoRA",
                  ["<b>H3</b> — мова «псує» оцінку детектора"]),
                 ("2", "Корекція мови", "той самий детектор, донавчений на парах перекладів uk↔ru", "Gemma 2-2B + LoRA",
                  ["<b>H4</b> — донавчання на перекладах прибирає мовне зміщення"]),
                 ("3", "Події", "групує пости різних каналів про ту саму новину", "multilingual-e5-base",
                  ["<b>H1</b> — тема «псує» рейтинг"]),
                 ("4", "Поправки на подію", "порівняння поста з іншими джерелами на події; облік замовчуваних подій", "— (розрахунок)",
                  ["<b>H2</b> — порівняння на одній події робить рейтинг точнішим", "<b>H6</b> — замовчування подій — ознака ненадійності"]),
                 ("5", "Агрегація → індекс", "згладжене середнє надлишкової маніпулятивності, 90 % інтервал", "— (розрахунок)",
                  ["<b>H5</b> — після поправок рейтинг відрізняє групи, а не мови"]),
                 ("6", "Пояснення", "де саме в тексті техніка (підсвітка), мішені й тон, збіги зі спростуваннями; на число індексу не впливають", "XLM-R-large",
                  ["мета рівня публікації: які техніки й де"])]
        w = (XW - 2 * 24) // 3
        hh = 232
        cards = ""
        for k, (num, a_, b_, net, hyps) in enumerate(steps):
            x, y = (k % 3) * (w + 24), (k // 3) * (hh + 14)
            hy = "".join(f'<p style="font-size:19px;line-height:24px">{h}</p>' for h in hyps)
            cards += (f'<div style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{hh}px;border:{3 if k < 5 else 1}px solid {INK};'
                      f'padding:10px 16px;background:{"#ffffff" if k % 2 else SOFT}">'
                      f'<p style="font-size:24px;line-height:30px;font-weight:700"><span style="font-family:{SERIF};font-size:30px">{num}</span>&nbsp; {a_}</p>'
                      f'<p style="font-size:19px;line-height:24px;color:{INK2};margin-top:2px">{b_}</p>'
                      f'<p style="font-size:19px;line-height:24px;margin-top:2px"><b>Нейромережа:</b> {net}</p>'
                      f'<div style="position:absolute;left:16px;right:16px;bottom:10px;background:{HL};padding:4px 8px">'
                      f'<p style="font-size:17px;line-height:21px;color:{MUTE}">Перевіряє:</p>{hy}</div></div>')
            if k % 3 < 2:
                cards += f'<p style="position:absolute;left:{x + w}px;top:{y + 96}px;width:24px;text-align:center;font-size:28px">›</p>'
        return slide("stages", 1, "Задум · конвеєр-кандидат", "Конвеєр-кандидат: де перевіряється кожна гіпотеза",
                     "<b>Питання:</b> як рахувати індекс — з яких блоків складається конвеєр і на якому блоці перевіряється кожна гіпотеза?", cards,
                     "рух по конвеєру блок за блоком перевіряє гіпотези: H3, H4 — на детекторі, H1 — на подіях, H2, H6 — на поправках, "
                     "H5 — на підсумковому рейтингу. Блок, гіпотеза якого не підтвердиться, з конвеєра прибирається.",
                     n, t, [], "Щоб порахувати індекс, задумуємо конвеєр із блоків. Детектор технік — тут перевіряємо H3; корекція мови — H4; події — H1; "
                     "поправки на подію й замовчування — H2 і H6; агрегація в індекс — H5. Окремо — пояснення для користувача, вони в індекс не входять. "
                     "Далі йдемо по цих блоках по черзі.", bt=250)
    L.append(("stages", s8))

    def s9(n, t):
        rows = [[sq("M1") + " техніки (етапи 2, 4)", "Gemma 2-2B + LoRA [1]", "класифікатор, 2,6 млрд", "TF-IDF, XLM-R-large, Gemma 2-27B", "клас лідерів UNLP; 27B не вміщується в 12 ГБ"],
                [sq("M2") + " фрагменти (етап 6)", "XLM-R-large [2]", "токенний, 550 млн", "генеративна LLM", "розмітка послідовності, поріг за даними"],
                [sq("M3") + " події (етап 3)", "multilingual-e5-base [3]", "бі-енкодер, 278 млн", "HDBSCAN, BERTopic", "спільний простір мов, потік"],
                [sq("M4") + " політ. шар (етап 6)", "XLM-R-large", "багатозадачний", "окремі моделі, LLM", "спільне подання полів"],
                [sq("M5") + " спростування (етап 6)", "e5 + XLM-R-large", "бі- + крос-енкодер", "схожість, правило", "швидкий пошук + точна перевірка"]]
        inner = (table(["Задача (етап)", "Нейромережа", "Тип, розмір", "Порівнювали з", "Чому обрано"], rows, [19, 19, 16, 20, 26], 18)
                 + '<div style="height:14px"></div>'
                 + note("<b>Класифікатор</b> — ймовірності класів для всього тексту; <b>токенний</b> — для кожного слова; <b>бі-енкодер</b> — текст → вектор для швидкого пошуку; "
                        "<b>крос-енкодер</b> — читає пару текстів разом; <b>LoRA</b> — донавчання малими адаптерами.", 17.5))
        return slide("choice", 1, "Задум · вибір моделей", "Під кожну підзадачу — свій тип нейромережі",
                     "<b>Питання:</b> чому обрано саме ці нейромережі і з якими альтернативами їх порівнювали?", inner,
                     "моделі обрано за типом задачі, порівнянням з альтернативами й обмеженням однієї відеокарти на 12 ГБ. "
                     "Великі мовні моделі (LLM) використано лише для розмітки навчальних даних — у робочому конвеєрі лише власні навчені моделі.",
                     n, t, ["gemma2", "conneau2020", "wang2024e5"],
                     "Під кожну задачу свій тип мережі. Для технік — Gemma 2-2B з LoRA: це клас переможців змагання, а модель-переможець на 27 млрд параметрів не вміщується у відеокарту.")
    L.append(("choice", s9))

    # ---------------- ДАНІ
    def s10(n, t):
        cw = (XW - 3 * 32) // 4
        inner = (card("28", "каналів Telegram, 02–10.2026", cw)
                 + card("≈ 95 тис.", "постів (76 008 — для індексу) і 51 897 фото", cw, left=cw + 32)
                 + card("84 456", "статей 22 онлайн-видань", cw, left=2 * (cw + 32))
                 + card("13 251", "матеріалів фактчекерів і 8 887 мовних версій", cw, left=3 * (cw + 32))
                 + box(table(["Група каналів (еталон)", "Каналів", "Роль у роботі"],
                             [["білий список ІМІ", "15", "еталон «висока якість»"], ["переліки СБУ/РНБО", "6", "еталон «низька якість»"],
                              ["без еталонної мітки", "7", "лише оцінювання"]], [46, 16, 38], 19), 0, 214, 820)
                 + box(bullets(["еталони <b>не входять</b> ні в навчання, ні в побудову індексу — лише в перевірку;",
                                "<b>загроза дизайну:</b> канали з переліків майже повністю російськомовні — ефекти групи й мови треба розділяти окремо."], 21, 10),
                       880, 214, 816))
        return slide("corpus", 2, "Дані · корпус", "Корпус охоплює Telegram, сайти й архів фактчекерів",
                     "<b>Питання:</b> на яких даних навчали моделі й перевіряли індекс і чим ці дані обмежені?", inner,
                     "зібрано три власні корпуси, а незалежні еталони якості джерел використано лише для перевірки. "
                     "Головне обмеження — збіг мови з групою каналів — враховано в плані аналізу.",
                     n, t, [], "Корпус: 28 каналів, майже 95 тисяч постів, 84 тисячі статей, архів фактчекерів. Еталони — лише для перевірки.")
    L.append(("corpus", s10))

    def s11(n, t):
        rows = [["UNLP 2025 [1]", "9 557 постів (навчальних 3 822; тест 3 824)", "техніки, фрагменти (Texty.org.ua)", "M1, M2"],
                ["Переклади UNLP", "навчальні пости іншою мовою", "мітки оригіналу (NLLB-200)", "M1, M2, M4"],
                ["Політичні пости", "1 136", "Claude; α з автором 0,91 / 0,72 / 0,78", "M4"],
                ["Абзаци статей", "1 000 + 200", "Claude; κ з автором 0,52 → 1,0", "M1′"],
                ["Спростування", "1 661 пара (92 збіги)", "Claude; α з автором 0,72", "M5"]]
        inner = (table(["Датасет", "Обсяг", "Мітки", "Модель"], rows, [19, 31, 36, 14], 19.5)
                 + '<div style="height:14px"></div>'
                 + bullets(["людей-розмітників не було: мітки ставила мовна модель Claude за кодовою книгою, автор <b>сліпо перевіряв</b> вибірку (поріг α ≥ 0,667 [2]);",
                            "локальна Qwen3-14B як розмітник відкинута: згода з автором α 0,38 / 0,55 / −0,62."], 20, 8)
                 + '<div style="height:8px"></div>'
                 + note("<b>α Кріппендорфа</b>, <b>κ Коена</b> — згода двох розмітників з поправкою на випадковість (1 — повна згода).", 17))
        return slide("datasets", 2, "Дані · датасети й розмітка", "Мітки — від мовної моделі під сліпою перевіркою автора",
                     "<b>Питання:</b> звідки взялися правильні відповіді для навчання, якщо людей-розмітників не було?", inner,
                     "для технік використано зовнішній еталон UNLP 2025, для нових задач мітки створила мовна модель під сліпою перевіркою автора. "
                     "Згода Claude з автором 0,72–0,91 — вище порогу придатності, тому мітки прийнято; Qwen3 — нижче, тому відкинуто.",
                     n, t, ["kyslyi2025", "krippendorff2004"],
                     "Еталон технік — UNLP 2025. Для нових задач мітки ставила мовна модель Claude, я сліпо перевіряв вибірку.")
    L.append(("datasets", s11))

    # ---------------- МОДЕЛІ
    def s12(n, t):
        inner = (chain("M1")
                 + box(para("<b>Навчання:</b> Gemma 2-2B + LoRA (ранг 16) [1], 3 822 пости, 5 фолдів × 3 епохи, ≈ 40 хв на фолд; "
                            "пороги й калібрування Платта — за прогнозами поза фолдом.", 21)
                       + '<div style="height:12px"></div>'
                       + table(["Модель", "macro-F1"], [["TF-IDF + LR (база)", "0,402"], ["XLM-R-large", "0,439"],
                                                        ["Gemma 2-2B + LoRA", "<b>0,468</b>"], ["+ переклади (основна)", "0,464"]], [70, 30], 20, hl=2),
                       0, 50, 640)
                 + img(FIG / "4_leaderboard_ours.png", 1010, 470, left=686, top=50))
        return slide("m1", 3, "Перевірка · блок 1: детектор технік", "M1 — рівень 3-го місця змагання на одній відеокарті",
                     "<b>Питання:</b> чи можна на доступному обладнанні отримати детектор технік рівня найкращих учасників UNLP 2025?", inner,
                     "так: Gemma 2-2B з LoRA досягає macro-F1 0,468 [0,455; 0,481] — між 2-м і 3-м місцем — і випереджає обидві базові лінії. "
                     "Переможцю змагання знадобилася модель у 13 разів більша; ансамбль додає лише 0,007, тому в системі одна модель.",
                     n, t, ["hu2022", "kyslyi2025"], "Детектор технік M1: кожен крок складності окупився, ансамбль — ні.")
    L.append(("m1", s12))

    def s13(n, t):
        frag = (f'<p style="font-size:{round(21 * K)}px;line-height:{round(31 * K)}px;color:{INK};border:1px solid {LINE};padding:14px 18px">'
                f'…<span style="background:#ddd8f7">Вот такой "слон" – послал Трампа, эскалация должна продолжаться</span>… '
                f'<span style="background:#ddd8f7">Плюс сегодня Зе опять переобулся…</span></p>')
        inner = (chain("M2")
                 + box(para("<b>Навчання:</b> XLM-R-large, мітка «маніпулятивний / ні» для кожного токена; 5 фолдів × 3 епохи; поріг 0,35 — поза фолдом.", 21)
                       + '<div style="height:12px"></div>'
                       + table(["Показник", "Значення"], [["char-F1 на тесті", "<b>0,624</b>"], ["2-ге / 1-ше місце UNLP 2025", "0,605 / 0,641"],
                                                          ["мовний розрив, природні пари", "+0,032 → +0,0065"], ["char-F1 після корекції", "0,619"]],
                               [64, 36], 20, hl=0), 0, 50, 820)
                 + box(para("Приклад: фрагменти, які M2 підсвітила в реальному пості", 20, INK2, "margin-bottom:10px") + frag
                       + '<div style="height:12px"></div>'
                       + note("<b>char-F1</b> — збіг підсвічених моделлю символів з еталонною розміткою (0–1).", 18), 880, 50, 816))
        return slide("m2", 5, "Застосунок · M2 фрагменти", "M2 показує, де саме в тексті маніпуляція",
                     "<b>Питання:</b> чи може модель не лише оцінити пост, а й точно вказати маніпулятивні фрагменти?", inner,
                     "може: char-F1 0,624 — вище за 2-ге місце UNLP 2025 (0,605). Модель мала те саме мовне зміщення, що й M1, "
                     "і донавчання на перекладах зменшило його в 5 разів майже без втрати якості.",
                     n, t, ["kyslyi2025"], "Модель фрагментів M2 позначає конкретні слова з технікою. Якість вища за друге місце змагання.")
    L.append(("m2", s13))

    def s14(n, t):
        inner = (chain("M3")
                 + box(para("<b>Як працює:</b> multilingual-e5-base переводить пост у вектор у спільному для мов просторі; пост приєднується до події, "
                            "якщо схожість ≥ 0,92 у вікні 48 год. Навчання не потрібне.", 21)
                       + '<div style="height:12px"></div>'
                       + table(["Результат", "Значення"], [["подій", "37 560"], ["багатоджерельних подій", "7 542"],
                                                           ["постів у багатоджерельних подіях", "57,6 %"]], [64, 36], 20), 0, 50, 820)
                 + box(para("<b>Приклад події:</b> 30 постів 16 каналів", 21, extra="margin-bottom:10px")
                       + table(["Інші джерела події", "Постів", "Середня оцінка"], [["російською", "16", "0,261"], ["українською", "11", "0,085"],
                                                                                 ["база з рівною вагою мов", "—", "<b>0,173</b>"]], [50, 18, 32], 20, hl=2)
                       + '<div style="height:10px"></div>'
                       + para("Без балансування база порівняння була б «російськомовною» і занижувала надлишок поста.", 19, INK2), 880, 50, 816))
        return slide("m3", 3, "Перевірка · блок 3: події", "M3 групує пости різних каналів у події",
                     "<b>Питання:</b> як знайти, з чим порівнювати пост, щоб відокремити поведінку джерела від тематики новини?", inner,
                     "подія дає базу порівняння: пост оцінюється відносно інших джерел на тій самій новині. "
                     "Приклад показує, чому мови в базі мають рівну вагу: інакше «російськомовна» більшість спотворила б поправку.",
                     n, t, ["wang2024e5"], "Модель подій M3 об'єднує пости різних каналів про ту саму новину.")
    L.append(("m3", s14))

    def s15(n, t):
        inner = (chain("M4")
                 + box(para("<b>Навчання:</b> XLM-R-large з багатозадачною головою, 1 136 постів з мітками Claude + переклади, 5 фолдів, ансамбль; ≈ 40 хв.", 21)
                       + '<div style="height:12px"></div>'
                       + table(["Поле", "α M4 з автором", "α Claude з автором"], [["політичність", "0,812", "0,91"], ["наратив", "0,640", "0,78"],
                                                                               ["мішень і тон", "0,590", "0,72"]], [40, 30, 30], 20), 0, 50, 820)
                 + box(bullets(["визначає, чи пост політичний (поріг 0,7; AUC 0,943), про кого він і з яким тоном, які наративи;",
                                "<b>не класифікує політичну орієнтацію</b> — лише спостережувані ознаки тексту;",
                                "мовне зміщення (у російській версії — негативніше до Президента) прибрано: +0,019 → 0,000."], 21, 10), 880, 50, 816))
        return slide("m4", 5, "Застосунок · M4 політичний шар", "M4 визначає мішень, тон і наратив політичних постів",
                     "<b>Питання:</b> чи можна автоматично визначати, кого стосується політичний пост і в якому тоні, без оцінки орієнтації?", inner,
                     "можна з помірною точністю: згода моделі з автором 0,59–0,81 — трохи нижче, ніж у розмітника, на якому вона вчилася. "
                     "Тому політичний шар використано для пояснень, а не в оцінці джерела.",
                     n, t, [], "Політичний шар M4 — надбудова для пояснень. Згода з автором 0,59–0,81.")
    L.append(("m4", s15))

    def s16(n, t):
        inner = (chain("M5")
                 + box(para("<b>Навчання:</b> e5 відбирає 10 кандидатів серед спростувань, крос-енкодер XLM-R-large перевіряє пару; 1 661 пара, 5 фолдів × 4 епохи, 162,9 хв.", 21)
                       + '<div style="height:12px"></div>'
                       + table(["Метод", "Точність", "Повнота"], [["правило «лексика + e5»", "0,611", "0,12"], ["<b>M5</b>", "<b>0,821</b>", "<b>0,25</b>"],
                                                                 ["M5, сліпа перевірка автора", "0,957", "0,759"]], [52, 24, 24], 20, hl=1), 0, 50, 820)
                 + box(bullets(["векторна схожість знаходить тему, а не те саме твердження: PR-AUC e5 — 0,042, M5 — 0,369;",
                                "у корпусі знайдено 234 збіги публікацій зі спростуваннями фактчекерів."], 21, 10)
                       + '<div style="height:12px"></div>'
                       + note("<b>Точність</b> — частка правильних серед знайдених; <b>повнота</b> — частка знайдених серед правильних; <b>PR-AUC</b> — площа під кривою «точність – повнота».", 17.5),
                       880, 50, 816))
        return slide("m5", 5, "Застосунок · M5 спростування", "M5 удвічі підвищує повноту пошуку спростувань",
                     "<b>Питання:</b> як знайти серед тисяч спростувань саме те, що спростовує твердження поста?", inner,
                     "крос-енкодер знаходить удвічі більше збігів, ніж правило, і з вищою точністю (0,821 проти 0,611). "
                     "Повнота лишається низькою (0,25) — частину збігів модель пропускає, тому позначка «збігів немає» не є доказом правдивості.",
                     n, t, [], "Модель збігів зі спростуваннями: швидкий пошук кандидатів і точна перевірка пари.")
    L.append(("m5", s16))

    def s17(n, t):
        rows = [[sq("M1"), "3 822 пости + переклади", "5 × 3 епохи, LoRA, Платт", "≈ 40 хв/фолд", "macro-F1 0,464", "TF-IDF 0,402"],
                ["M1′", "1 000 абзаців статей", "5 × 3 епохи", "[[—]]", "FPR статей 3,3 %", "M1: 26,6 %"],
                [sq("M2"), "розмітка UNLP + переклади", "5 × 3 епохи, поріг 0,35", "[[—]]", "char-F1 0,619", "2-ге місце 0,605"],
                [sq("M3"), "76 020 постів", "без навчання", "—", "7 542 багатоджерельні події", "—"],
                [sq("M4"), "1 136 постів + переклади", "5 фолдів, ансамбль", "40 хв", "α 0,59–0,81", "Qwen3 α 0,38"],
                [sq("M5"), "1 661 пара", "5 × 4 епохи", "162,9 хв", "точність 0,821", "правило 0,611"]]
        inner = (table(["Модель", "Дані", "Навчання", "Час", "Результат", "Базова лінія"], rows, [10, 23, 22, 12, 18, 15], 19)
                 + '<div style="height:14px"></div>'
                 + note("<b>Протокол для всіх моделей:</b> 5 фолдів; пороги, калібрування й кількість епох — лише за прогнозами поза фолдом; закритий тест — один раз; "
                        "кожен запуск має назву, зерно 2026 і звіт метрик; GPU — RTX 5070, 12 ГБ.", 18))
        inner = inner.replace("[[—]]", "н/д")
        return slide("training", 5, "Застосунок · навчання моделей", "Кожна модель перевершила свою базову лінію",
                     "<b>Питання:</b> як навчали всі моделі і з чим порівнювали результат?", inner,
                     "усі шість моделей навчено на одній відеокарті за єдиним протоколом, що виключає підгонку під тест. "
                     "Кожна перевершила свою базову лінію; для моделі статей M1′ і M2 час навчання не зафіксовано у звітах.",
                     n, t, [], "Зведена таблиця навчання: дані, налаштування, час і результат проти базової лінії.")
    L.append(("training", s17))

    # ---------------- ІНДЕКС
    def s18(n, t):
        steps = [("1", "Поправка на подію", "оцінка поста мінус середнє інших джерел на тій самій події; мови в базі — з рівною вагою"),
                 ("2", "Корекція мовного зміщення", "детектор донавчено на перекладах кожного навчального тексту — мова перестає бути ознакою"),
                 ("3", "Агрегація", "зважене середнє з урахуванням давності (30 діб) і обсягу; 90 % інтервал невизначеності")]
        w = (XW - 2 * 40) // 3
        cards = ""
        for k, (num, a, b) in enumerate(steps):
            cards += (f'<div style="position:absolute;left:{k * (w + 40)}px;top:0;width:{w}px;height:310px;border:2px solid {INK};padding:22px">'
                      f'<p style="font-family:{SERIF};font-size:54px;line-height:60px;font-weight:700">{num}</p>'
                      f'<p style="font-size:29px;line-height:35px;font-weight:700;margin-top:8px">{a}</p>'
                      f'<p style="font-size:25px;line-height:33px;color:{INK2};margin-top:10px">{b}</p></div>')
        cards += (f'<div style="position:absolute;left:0;top:340px;width:{XW}px;border:2px solid {INK};background:{SOFT};padding:20px 28px">'
                  f'<p style="font-family:{SERIF};font-size:34px;line-height:44px;text-align:center">SQI-E = 100 × (1 − згладжений середній '
                  f'<i>надлишковий</i> сигнал джерела)</p>'
                  f'<p style="font-size:23px;line-height:30px;text-align:center;color:{INK2};margin-top:6px">'
                  f'0 — найменш надійне, 100 — найбільш надійне; інтервал показує, наскільки оцінці можна довіряти</p></div>')
        return slide("sqie", 4, "Індекс SQI-E", "З перевірених рішень — індекс SQI-E",
                     "<b>Питання:</b> який індекс надійності випливає з результатів перевірки гіпотез?", cards,
                     "кожен крок усуває одне джерело зміщення: подію — порівняння на тій самій новині, мову — корекція детектора, шум — згладжування з інтервалом. "
                     "Ці складові відомі окремо; нове — їх поєднання на рівні джерела.",
                     n, t, [], "За результатами перевірки до індексу увійшли три кроки: поправка на подію — вона вирівнює мовний склад подій; корекція мови — H4 підтверджено; агрегація з інтервалом. Сигнал замовчування не включено — H6 спростовано.")
    L.append(("sqie", s18))

    # ---------------- РЕЗУЛЬТАТИ
    def s19(n, t):
        inner = (img(FIG / "4_h3_translation_test.png", 960, 520, left=0, top=0)
                 + box(bullets(["переклад на російську <b>підвищує</b> оцінку (+0,096 NLLB, +0,090 M2M-100), на українську — <b>знижує</b>;",
                                "нейтральні тексти помилково «маніпулятивні»: <b>45,0 %</b> російських проти <b>20,6 %</b> українських;",
                                "та сама новина двома мовами (природні пари): +0,083;",
                                "зміщення мають усі три архітектури: TF-IDF, XLM-R, Gemma."], 21, 10)
                       + '<div style="height:10px"></div>'
                       + note("<b>Δk₁</b> — зміна оцінки детектора після перекладу; протилежні знаки виключають шум перекладача.", 17.5), 1010, 0, 686))
        return slide("h3", 3, "Перевірка · H3 мовне зміщення", "H3 підтверджено: детектор упереджений щодо мови",
                     "<b>Питання:</b> чи змінюється оцінка детектора лише від того, якою мовою написано той самий зміст?", inner,
                     "так: російська версія того самого тексту стабільно отримує вищу оцінку маніпулятивності. "
                     "Ефект відтворено двома перекладачами й на природних парах, тож це властивість детектора, а не перекладу.",
                     n, t, [], "Перевірка H3: російська версія того самого тексту завжди «маніпулятивніша».")
    L.append(("h3", s19))

    def s20(n, t):
        inner = (img(FIG / "4_fpr_by_language.png", 760, 520, left=0, top=0)
                 + box(para("<b>Корекція:</b> кожен навчальний пост перекладено іншою мовою з тією самою міткою (3 822 переклади), модель донавчено.", 21)
                       + '<div style="height:12px"></div>'
                       + table(["Показник", "До", "Після"], [["розрив хибних спрацювань ru − uk", "24,4 в. п.", "<b>7,4 в. п.</b>"],
                                                            ["природні пари", "+0,083", "<b>+0,030</b>"],
                                                            ["зсув під іншим перекладачем", "0,068", "<b>0,034</b>"],
                                                            ["macro-F1 на тесті", "0,468", "0,464"]], [54, 23, 23], 20)
                       + '<div style="height:10px"></div>'
                       + para("Зміна якості −0,004 [−0,017; 0,008] статистично не значуща.", 19, INK2), 810, 0, 886))
        return slide("h4", 3, "Перевірка · H4 корекція", "H4 підтверджено: зміщення прибрано без втрати якості",
                     "<b>Питання:</b> чи можна прибрати мовне зміщення, не зіпсувавши якість детектора?", inner,
                     "так: розрив хибних спрацювань між мовами зменшився втричі, а перевірка перекладачем, якого модель не бачила, підтверджує, що вона перестала використовувати мову як ознаку. "
                     "Якість на тесті не змінилася статистично значуще.",
                     n, t, [], "Перевірка H4: розрив хибних спрацювань упав з 24 до 7 відсоткових пунктів.")
    L.append(("h4", s20))

    def s21(n, t):
        inner = (img(FIG / "4_index_effects.png", 1060, 470, left=0, top=0)
                 + box(table(["Індекс", "AUC"], [["без поправок", "0,929"], ["лише поправка на подію", "0,917"], ["<b>подія + корекція мови</b>", "<b>0,952</b>"]], [70, 30], 20, hl=2)
                       + '<div style="height:12px"></div>'
                       + bullets(["ефект мови 0,131 → 0,048;", "ефект групи 0,215 → 0,238;", "у двомовних каналах мовна частка 0,047 → 0,005."], 20, 8)
                       + '<div style="height:10px"></div>'
                       + note("На рисунку: SQI — без поправки на подію, SQI-E — з поправкою; «з перекладами» — з корекцією мови.", 16.5),
                       1110, 0, 586))
        return slide("h25", 3, "Перевірка · H2 і H5", "Обидві поправки разом: AUC 0,952, мова майже зникає",
                     "<b>Питання:</b> який варіант рейтингу найкраще розрізняє групи джерел і що саме дало покращення?", inner,
                     "рейтинг з обома поправками розрізняє білий список ІМІ та переліки СБУ/РНБО краще за рейтинг без поправок (0,929 → 0,952), а ефект мови впав майже втричі. "
                     "Покращення дала корекція детектора; сама поправка на подію AUC не підвищила.",
                     n, t, [], "Обидві поправки разом підвищують розрізнення груп і зменшують ефект мови; головний внесок — корекція детектора.")
    L.append(("h25", s21))

    def s22(n, t):
        rows = [["<b>H3</b>", "мова «псує» оцінку детектора", "✓ підтверджено", "відтворено двома перекладачами й природними парами"],
                ["<b>H4</b>", "переклади прибирають мовне зміщення", "✓ підтверджено", "розрив 24,4 → 7,4 в. п., якість та сама"],
                ["<b>H5</b>", "рейтинг відрізняє групи, а не мови", "◐ частково", "у двомовних каналах — так (0,005); між каналами 0,048 > 0, бо мова збігається з групою"],
                ["<b>H1</b>", "тема «псує» рейтинг", "✗ не підтверджено", "воєнні пости навіть трохи «чистіші» (−0,014); попередня кореляція −0,79 — артефакт міри"],
                ["<b>H2</b>", "порівняння на одній події точніше", "✗ не підтверджено", "тематичного зміщення мало; поправка лише вирівнює мовний склад подій"],
                ["<b>H6</b>", "замовчування — ознака ненадійності", "✗ не підтверджено", "«пропуски» подій — артефакт мовного зміщення кластеризації (AUC 0,631)"]]
        inner = table(["", "Гіпотеза", "Вердикт", "Чому"], rows, [6, 24, 17, 53], 19.5, hl=[0, 1])
        return slide("verdicts", 3, "Перевірка · що досягнуто і що ні", "Головне зміщення — мова, а не тематика",
                     "<b>Питання:</b> які гіпотези підтвердилися, які ні — і чому саме так?", inner,
                     "підтвердилася головна лінія роботи: мовне зміщення існує й усувається. Тематичні гіпотези не підтвердились, і це теж знахідка: "
                     "зміщення може ховатися в самій мірі конфаундера (H1) і навіть у допоміжній моделі подій (H6).",
                     n, t, [], "Підсумок: H3 і H4 підтверджено, H5 частково, H1, H2, H6 — ні, з поясненням причин.")
    L.append(("verdicts", s22))

    def s23(n, t):
        rows = [["Qwen3-14B як розмітник", "згода з автором α 0,38 / 0,55 / −0,62", "мітки ставила Claude під перевіркою автора"],
                ["Ансамбль трьох детекторів", "+0,007 macro-F1, не значуще", "у системі одна модель Gemma"],
                ["Gemma 2-27B (1-ше місце UNLP)", "не вміщується в 12 ГБ відеопам'яті", "Gemma 2-2B + LoRA, рівень 3-го місця"],
                ["Модель статей M1′ для постів", "погіршила пости на 0,062 (> допуску 0,05)", "M1′ лише для статей"],
                ["8-бітове стиснення для сервера", "збіг рішень лише 36,5 %", "формат bf16 на CPU: збіг 99,3 %"],
                ["Індекс вибірковості в SQI-E", "після контролю мови AUC 0,631", "не включено в індекс"]]
        inner = table(["Що пробували", "Чому відкинуто", "Що натомість"], rows, [30, 36, 34], 20)
        return slide("rejected", 3, "Перевірка · відкинуті рішення", "Що не спрацювало — і що обрано натомість",
                     "<b>Питання:</b> які рішення не пройшли перевірку і за якими правилами їх відкинуто?", inner,
                     "шість рішень відкинуто за правилами, зафіксованими до вимірювань, а не «на око». "
                     "Кожне відкидання дало обґрунтовану альтернативу, яка й працює в системі.",
                     n, t, [], "Не все спрацювало: шість рішень відкинуто за заздалегідь заданими правилами.")
    L.append(("rejected", s23))

    # ---------------- ЗАСТОСУНОК
    def s_final(n, t):
        ST_OK, ST_NO = "#1a7f4b", "#b3261e"
        items = [(True, "Корекція мови", "H3, H4 підтверджено: розрив хибних спрацювань 24,4 → 7,4 в. п."),
                 (True, "Поправка на подію", "H2 не підтверджено (AUC не росте), але поправка вирівнює мовний склад подій і зменшує ефект мови"),
                 (False, "Сигнал замовчування", "H6 спростовано: після контролю мови AUC 0,631 — артефакт кластеризації"),
                 (True, "Згладжування й інтервал", "відомий засіб проти шуму обсягу"),
                 (True, "Підсумок, H5 частково", "AUC 0,929 → 0,952; ефект мови 0,131 → 0,048, у двомовних каналах 0,047 → 0,005")]
        lst = "".join(f'<p style="font-size:22px;line-height:28px;margin-bottom:10px;padding-left:34px;text-indent:-34px">'
                      f'<b style="color:{ST_OK if ok else ST_NO};font-size:26px">{"✓" if ok else "✗"}</b>&nbsp; <b>{h}</b> — {d}</p>'
                      for ok, h, d in items)
        inner = (img(FIG / "2_post_path.png", 900, 478, left=0, top=0)
                 + box(lst + note("<b>SQI-E</b> = SQI з поправкою на подію (E — event) і корекцією мови: 100 × (1 − згладжене середнє "
                                  "надлишкової маніпулятивності).", 17.5), 940, 0, 756))
        return slide("final", 4, "Індекс · підсумок перевірки", "Що лишилося після перевірки: індекс SQI-E і конвеєр",
                     "<b>Питання:</b> що із задуманих поправок і блоків конвеєра лишилося після перевірки гіпотез?", inner,
                     "до індексу SQI-E увійшли корекція мови, поправка на подію й згладжування; сигнал замовчування прибрано. Індекс розрізняє групи "
                     "джерел краще за рейтинг без поправок (AUC 0,929 → 0,952), ефект мови впав з 0,131 до 0,048.",
                     n, t, [], "Підсумок перевірки. Корекцію мови лишаємо — H3 і H4 підтверджено. Поправку на подію лишаємо, хоча H2 не підтвердилась: "
                     "вона не підвищує AUC, але вирівнює мовний склад подій. Сигнал замовчування прибираємо — H6 спростовано. "
                     "Так виходить індекс SQI-E і остаточний конвеєр: ліворуч — шлях однієї публікації через нейромережі.")
    L.append(("final", s_final))

    def s24(n, t):
        inner = (img(FIG / "3_offline_online.png", 960, 520, left=0, top=0)
                 + box(table(["Показник", "Значення"], [["обробка поста, GPU", "≈ 0,35 с"], ["сервер на CPU: збіг з GPU", "99,3 %"],
                                                        ["сервер на CPU: час", "1,81 с"]], [62, 38], 20)
                       + '<div style="height:12px"></div>'
                       + bullets(["збір Telegram кожні 5 хв, сайтів і спростувань — 30 хв;", "сервіс моделей — FastAPI; застосунок — .NET 10, Blazor;",
                                  "у конвеєрі лише власні моделі, без LLM."], 20, 8), 1010, 0, 686))
        return slide("system", 5, "Застосунок · архітектура", "Дві частини: офлайн-навчання і живий конвеєр",
                     "<b>Питання:</b> як навчені моделі працюють у реальній системі на нових публікаціях?", inner,
                     "моделі навчаються офлайн, а живий конвеєр застосовує їх до нових постів кожні 5 хвилин. "
                     "Сервер без відеокарти відтворює рішення GPU-версії в 99,3 % випадків, тож систему можна розгорнути дешево.",
                     n, t, [], "Система має дві частини: офлайн-навчання і живий конвеєр.")
    L.append(("system", s24))

    def s25(n, t):
        rows = [[sq("M1"), "оцінка 0,848: навантажена лексика 0,848, FUD 0,302"],
                [sq("M2"), "2 фрагменти з навантаженою лексикою"],
                [sq("M3"), "подія: 30 постів 16 каналів обома мовами"],
                ["Поправка", "база з рівною вагою мов 0,173 → надлишок поста +0,673"],
                [sq("M4"), "мішені з негативним тоном: Президент (0,817), США (0,683)"],
                [sq("M5"), "збігів зі спростуваннями немає"],
                ["Джерело", "SQI-E 43,9 [42,3; 45,5] за 900 постами"]]
        inner = (para("Пост каналу «ЗеРада» (переліки СБУ/РНБО), 23.09.2026, російською: про відмову припинити удари по НПЗ РФ.", 21, INK2, "margin-bottom:12px")
                 + table(["Крок", "Що видає"], rows, [18, 82], 20.5, hl=[3, 6]))
        return slide("example", 5, "Застосунок · наскрізний приклад", "Що бачить кожна модель в одному реальному пості",
                     "<b>Питання:</b> як усі моделі разом працюють на конкретній публікації?", inner,
                     "пост маніпулятивніший за інші джерела на тій самій новині на +0,673 — це і є «надлишкова» маніпулятивність, з якої складається SQI-E. "
                     "Джерело в цілому отримує 43,9 з 100 з вузьким інтервалом, бо даних багато.",
                     n, t, [], "Наскрізний приклад: кожна модель додає свою частину пояснення.")
    L.append(("example", s25))

    def s26(n, t):
        def shot(path, left, cap):
            return (img(path, 820, 432, left=left, top=0)
                    + f'<div style="position:absolute;left:{left}px;top:0;width:820px;height:432px;border:1px solid {LINE}"></div>'
                    + f'<p style="position:absolute;left:{left}px;top:440px;width:820px;text-align:center;font-size:21px;'
                      f'line-height:28px;color:{INK2};font-style:italic">{cap}</p>')
        inner = (shot(IMGD / "scr_news_crop.png", 0, "а) сторінка поста з прикладу: висновок, рівень ознак, підсвітка, мішені")
                 + shot(IMGD / "scr_sources_crop.png", 876, "б) рейтинг джерел: SQI, еталонна група, роль у каскадах"))
        return slide("screens", 5, "Застосунок · інтерфейс", "Застосунок пояснює оцінку, а не лише ставить бал",
                     "<b>Питання:</b> що бачить читач і аналітик у робочому застосунку?", inner,
                     "на сторінці поста видно ті самі виходи моделей, що в прикладі: 3 техніки, 2 підсвічені фрагменти, мішені з тоном. "
                     "Рішення лишається за людиною — застосунок пояснює, а не виносить вердикт «правда / неправда».",
                     n, t, [], "Знімки робочого застосунку: сторінка поста з прикладу і рейтинг джерел.")
    L.append(("screens", s26))

    # ---------------- ВИСНОВКИ
    def s27(n, t):
        rows = [["Вперше", "метод SQI-E: поправка на подію з мовно-збалансованою базою + корекція детектора + агрегація з інтервалом (AUC 0,929 → 0,952)"],
                ["Вперше", "тест мовного зміщення детекторів маніпуляцій: два перекладачі, протилежні знаки, природні пари; пояснення через частки класів за мовами"],
                ["Подальший розвиток", "донавчання на перекладах: зміщення усунено без втрати якості й змінено рейтинг джерел (розрив 24,4 → 7,4 в. п.)"],
                ["Удосконалено", "протокол аудиту автоматичних оцінювачів медіа: зміщення в мірі конфаундера і в допоміжних моделях"]]
        inner = (table(["Новизна", "Результат"], rows, [18, 82], 20)
                 + '<div style="height:16px"></div>'
                 + para("<b>Практичне значення:</b> робоча система «ПРИЗМА» з живим конвеєром і власними моделями для фактчекерів і медіааналітиків; працює на сервері без GPU.", 21))
        return slide("novelty", 6, "Висновки · новизна", "Нове — поєднання поправок і тест мовного зміщення",
                     "<b>Питання:</b> що в роботі нового порівняно з наявними підходами і де це можна застосувати?", inner,
                     "окремі складові відомі; нове — їх поєднання на рівні джерела і доказ, що корекція детектора змінює рейтинг джерел. "
                     "Практично результат доведено до робочої системи.",
                     n, t, [], "Наукова новизна і практичне значення.")
    L.append(("novelty", s27))

    def s28(n, t):
        rows = [["мова майже збігається з групою каналів", "розклад у двомовних каналах", "ефект групи оцінено переважно між мовами"],
                ["переклад NLLB і в навчанні, і в тесті", "перевірка M2M-100 і природними парами", "залишки «перекладацької» мови"],
                ["розмітка мовною моделлю", "сліпа перевірка автора, α за полями", "один перевіряльник"],
                ["21 канал з еталоном, 2 санкційні сайти", "бутстреп, перестановочні тести", "широкі інтервали"],
                ["один корпус, 2026 р.", "перенесення на 22 сайти", "інші мови й платформи не перевірено"]]
        inner = table(["Обмеження", "Що зроблено", "Що лишається"], rows, [36, 32, 32], 20.5)
        return slide("limits", 6, "Висновки · обмеження", "Межі висновків визначають п'ять обмежень",
                     "<b>Питання:</b> де закінчується сила отриманих висновків?", inner,
                     "висновки встановлено для україно-російського Telegram і новинних сайтів 2026 р. "
                     "Для інших мов і платформ вони є передбаченням, яке перевіряється тим самим протоколом без нової розмітки.",
                     n, t, [], "Обмеження: збіг мови з групою, один перекладач у навчанні, розмітка мовною моделлю, малі групи, один період.")
    L.append(("limits", s28))

    def s29(n, t):
        left = table(["Задача", "Результат"], [["1 аналіз", "прогалина П1–П3, критерії H1–H6"], ["2 метод", "SQI-E, датасети й моделі обґрунтовано"],
                                              ["3 тест", "мовне зміщення виміряно й усунено"], ["4 моделі", "M1: macro-F1 0,468 (3-тє місце UNLP)"],
                                              ["5 система", "0,35 с/пост, CPU-сервер 99,3 %"], ["6 перевірка", "H1–H6 перевірено"]], [26, 74], 19.5)
        right = table(["Гіпотеза", "Вердикт"], [["H1 тематика", "✗"], ["H2 поправка на подію", "✗"], ["H3 мовне зміщення", "<b>✓</b>"],
                                               ["H4 корекція перекладами", "<b>✓</b>"], ["H5 ефект мови зникає", "◐"], ["H6 вибірковість", "✗"]], [74, 26], 19.5)
        inner = box(left, 0, 0, 900) + box(right, 960, 0, 736)
        return slide("concl", 6, "Висновки", "Мету досягнуто: SQI-E відокремлює джерело від мови",
                     "<b>Питання:</b> чи досягнуто мету і що з цього випливає?", inner,
                     "так: детектор на рівні 3-го місця UNLP 2025, мовне зміщення виявлено й усунено, розрізнення еталонних груп зросло до AUC 0,952, система працює в живому режимі. "
                     "Не підтвердилось, що головна проблема — тематика: на практиці зміщує рейтинг мова.",
                     n, t, [], "Висновки: усі задачі виконано, гіпотези перевірено, головне зміщення знайдено й прибрано.")
    L.append(("concl", s29))

    def thanks(n, t):
        return plain("thanks", f'''
<h1 style="position:absolute;left:{X0}px;top:400px;width:{XW}px;text-align:center;font-family:{SERIF};font-size:84px;line-height:100px;font-weight:700;color:{INK}">Дякую за увагу</h1>
<div style="position:absolute;left:760px;top:530px;width:400px;height:2px;background:{INK}"></div>
<p style="position:absolute;left:{X0}px;top:570px;width:{XW}px;text-align:center;font-size:30px;line-height:40px;color:{INK2}">Томка Юрій Ярославович · керівник Фриз Михайло Євгенович</p>
<p style="position:absolute;left:{X0}px;top:620px;width:{XW}px;text-align:center;font-size:26px;line-height:36px;color:{MUTE}">Система «ПРИЗМА» · ТНТУ ім. І. Пулюя · 2026</p>''',
                     n, t, "Дякую за увагу. Готовий відповісти на запитання.")
    L.append(("thanks", thanks))

    # конвеєр показуємо після результатів, перед архітектурою системи (рішення автора 09.11.2026)
    path = [x for x in L if x[0] == "path"][0]
    L.remove(path)
    L.insert([x[0] for x in L].index("system"), path)
    # аналіз підходів — перед гіпотезами (рішення автора 09.11.2026)
    gap = [x for x in L if x[0] == "gap"][0]
    L.remove(gap)
    L.insert([x[0] for x in L].index("hyp"), gap)
    # порядок (рішення автора 09.11.2026): перевірка гіпотез → індекс з перевірених рішень → моделі пояснень → конвеєр → система
    ORDER = ["cover", "problem", "rating", "bias", "goal", "gap", "hyp", "idx", "stages", "choice", "corpus", "datasets",
             "m1", "h3", "h4", "m3", "h25", "verdicts", "rejected", "final", "m2", "m4", "m5", "training", "system", "example",
             "screens", "novelty", "limits", "concl", "thanks"]
    L[:] = [x for x in L if x[0] in ORDER]   # «sqie» і «path» замінено підсумковим слайдом «final»
    L.sort(key=lambda x: ORDER.index(x[0]))
    total = len(L)
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.html"):
        f.unlink()
    order = []
    for k, (sid, fn) in enumerate(L, 1):
        html = fn(k, total)
        html = expand_hyp(html)
        # нерозривні пробіли в числах і перед одиницями (поза описами джерел, де вони не шкодять)
        html = re.sub(r"(?<=\d) (?=\d{3}\b)", "&nbsp;", html)
        html = re.sub(r"(?<=\d) (?=(%|хв|в\. п\.|тис\.|млн|млрд|ГБ|постів|статей|каналів))", "&nbsp;", html)
        (OUT / f"{k:02d}_{sid}.html").write_text(html, encoding="utf-8")
        order.append(f"{k:02d}_{sid}")
    (HERE / "deck.json").write_text(json.dumps({"title": "ПРИЗМА — захист кваліфікаційної роботи", "order": order},
                                               ensure_ascii=False, indent=1), encoding="utf-8")
    print("слайдів:", total)


if __name__ == "__main__":
    build()

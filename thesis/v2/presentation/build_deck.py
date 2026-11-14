"""Презентація до захисту «ПРИЗМА»: генератор слайдів 1920×1080 з однієї сітки (31 основний + 5 запасних).

Вимоги автора (09.11.2026): біло-чорні тони, кольорові лише рисунки, суворо структуровано; показати весь потік
«проблема → задум → дані → моделі → індекс → результати (що досягнуто, що ні й чому) → система → висновки», а не
розділи записки; на кожному слайді — преамбула (що тут і яке питання вирішуємо), тіло, «Результат:» (2–3 речення),
джерела за ДСТУ 8302:2015 (з thesis/build/sources.yaml), «N / 30», нотатки доповідача; математика — декларативно.
Числа — зі звітів reports/ (звірка 12.11.2026); зв'язність: «Маємо: … Питання: …» у преамбулі кожного слайда від 9-го,
смуга блоків конвеєра праворуч від теми, картка гіпотези (формулювання · критерій · вердикт) на слайдах перевірки. Запуск: python build_deck.py → slides/*.html; далі render_check.py,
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
STEPS = ["Проблема", "Задум", "Дані й моделі", "Перевірка", "Індекс", "Застосунок", "Висновки"]
BLOCKS = ["Детектор", "Корекція мови", "Події", "Поправки", "Індекс", "Пояснення"]
OKC, NOC, PARTC = "#1a7f4b", "#b3261e", "#9a6700"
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


def blocks(active):
    """Смуга блоків конвеєра праворуч від теми слайда: де ми зараз (active — номер 1…6 або кортеж номерів)."""
    act = active if isinstance(active, (tuple, list)) else (active,)
    cells = [f'<p style="font-size:17px;line-height:26px;color:{MUTE};padding-right:4px">Конвеєр:</p>']
    for k, name in enumerate(BLOCKS, 1):
        if k in act:
            st = f"background:{INK};color:#ffffff;font-weight:700;border:1px solid {INK}"
        elif k < min(act):
            st = f"background:#e4e4e4;color:{INK2};border:1px solid #e4e4e4"
        else:
            st = f"background:#ffffff;color:{MUTE};border:1px solid {LINE}"
        cells.append(f'<p style="font-size:17px;line-height:26px;padding:0 9px;white-space:nowrap;{st}">{k}&nbsp;{name}</p>')
    return (f'<div style="position:absolute;right:{1920 - X0 - XW}px;top:80px;height:28px;display:flex;gap:5px;'
            f'align-items:center">' + "".join(cells) + "</div>")


def hcard(num, text, crit, verdict, size=22):
    """Картка гіпотези: формулювання · критерій (записаний до експерименту) · вердикт."""
    col, sign, word = {"ok": (OKC, "✓", "підтверджено"), "no": (NOC, "✗", "не підтверджено"),
                       "part": (PARTC, "◐", "підтверджено частково")}[verdict]
    return (f'<div style="border:2px solid {INK};border-left:10px solid {col};background:#ffffff;padding:8px 16px;margin-bottom:12px">'
            f'<p style="font-size:{size}px;line-height:{round(size * 1.3)}px;color:{INK}"><b>Гіпотеза H{num}</b> — {text} '
            f'<b>Критерій:</b> {crit} <b>Вердикт:</b> <b style="color:{col}">{sign} {word}</b>.</p></div>')


def _plain_len(t):
    return len(re.sub(r"<[^>]+>", "", t))


def lay(keys=(), fn=(), bt=BT):
    """Верх блока «Результат:» і доступна висота тіла з урахуванням зносок і літератури в підвалі."""
    fn = [fn] if isinstance(fn, str) else list(fn)
    h = (16 + 28 * sum(-(-_plain_len(t) // 150) for t in fn)) if fn else 0
    h += 18 * sum(-(-len(SRC[k].strip()) // 205) for k in keys)
    rt = min(RT, 1070 - RH - 10 - h)
    return rt, rt - bt - 12


def note(text, size=19):
    size = round(size * K)
    return (f'<p style="font-size:{size}px;line-height:{round(size * 1.35)}px;color:{INK2};background:{SOFT};'
            f'padding:9px 16px">{text}</p>')


def sq(k):
    return f'<span style="color:{M[k]};font-weight:700">■</span> {k} ({MOD[k[1:]]})'


def slide(sid, step, topic, title, pre, inner, res, n, total, keys=(), notes="", rt=RT, fn="", bt=BT, blk=None):
    return "\n".join([
        f'<section id="{sid}" style="background:#FFFFFF;color:{INK};font-family:{SANS};position:relative;'
        f'width:1920px;height:1080px;overflow:hidden">',
        nav(step), header(topic, title, pre), blocks(blk) if blk else "", body(inner, bt), result(res, rt),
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
# назви моделей — у дужках після кожної згадки M1…M5 (єдина система позначень, вимога автора 12.11.2026)
MOD = {"1": "детектор технік", "2": "фрагменти", "3": "події", "4": "мішень і тон", "5": "спростування", "1′": "детектор для статей"}
# не розгортаються: заголовок, тема слайда, нотатки, жовті зноски (там термін означується), фрагменти з класом nx
_PROTECT = re.compile(r'(<h2.*?</h2>|<p[^>]*text-transform:uppercase[^>]*>.*?</p>|<aside>.*?</aside>|'
                      r'<div style="width:\d+px;background:#fff8cc.*?</div>|<span class="nx">.*?</span>)', re.S)
_H = re.compile(r'(?<![\w–-])(?:<b>)?H([1-6])(?:</b>)?(?![\w])(?!\*?(?:</b>)?\s*(?:—|\())(?!\s*[–-]\s*H)(?!\*?(?:</b>)?</td>)')
_M = re.compile(r'(?<![\w–-])(?:<b>)?M([1-5]′?)(?:</b>)?(?![\w′])(?!\*{0,2}(?:</b>)?\s*\()(?!\s*[–-]\s*M)')


def expand_hyp(html):
    """Після кожної згадки H1…H6 і M1…M5 у тілі слайда — коротке пояснення в дужках (крім місць, де воно вже є)."""
    parts = _PROTECT.split(html)
    out = []
    for k, part in enumerate(parts):
        if k % 2 == 1:
            out.append(part)
            continue
        part = _H.sub(lambda m: f"{m.group(0)} ({HYP[m.group(1)]})", part)
        out.append(_M.sub(lambda m: f"{m.group(0)} ({MOD[m.group(1)]})", part))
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
            "ручна перевірка фактчекерів дає глибокий вердикт щодо окремого матеріалу, проте не встигає за потоком публікацій [5];",
            "автоматичні детектори маніпулятивних технік уже мають прийнятну якість [4], але оцінюють окремий текст, а не джерело;",
            "оцінку <b>джерела</b> отримують зовнішніми мітками (попередньо проведена оцінка: списки, рейтинги) [6] або простим усередненням оцінок його публікацій."],
            21.5, 9), 0, 198, XW)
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
                 "власний індекс SQI: 0–100", True)]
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
        steps3 = [("1. Оцінка поста", "(0–1) — найсильніша техніка: найбільша з 10 ймовірностей технік, які дає детектор"),
                  ("2. Середнє за джерелом", "— середнє оцінок усіх постів каналу; так агрегують «публікація → джерело» у [5; 6]"),
                  ("3. SQI = 100 × (1 − середнє)", "— «перевертаємо», щоб більше означало надійніше, і зводимо до звичної шкали 0–100, як у рейтингу видань NewsGuard [1]")]
        met = (f'<div style="border:3px solid {NOC};padding:8px 16px">'
               f'<p style="font-size:24px;line-height:30px;font-weight:700;color:{NOC}">Метрика — власний індекс якості джерела SQI (Source Quality Index); вводиться в цій роботі</p>'
               + "".join(f'<p style="font-size:22px;line-height:28px;color:{INK2};margin-top:6px"><b style="color:{INK}">{h}</b> {d}</p>' for h, d in steps3)
               + f'<p style="font-size:22px;line-height:28px;color:{INK};margin-top:6px"><b>Приклад:</b> середня оцінка постів 0,57 → SQI = 100 × (1 − 0,57) = 43. '
                 f'Шкала: 0 — найменш, 100 — найбільш надійне джерело.</p></div>')
        inner = top + box(tech, 0, 172, 600) + box(met, 640, 172, 1056)
        return slide("rating", 0, "Проблема · що вимірюємо", "Надійність джерела за ознаками маніпуляцій",
                     "<b>Питання:</b> з яких вимірів складається надійність джерела і як виміряти її за маніпулятивними техніками?", inner,
                     "надійність джерела має кілька вимірів [1–3]; робота вимірює один — надійність за ознаками маніпуляцій: від 10 технік у пості [4] "
                     "до власного індексу джерела SQI за шкалою 0–100. Стандартним є лише спосіб агрегації — усереднення [5; 6]; сам індекс вводиться в роботі. "
                     "Фактичну точність система показує окремо — через збіги зі спростуваннями.",
                     n, t, ["lin2023", "baly2018", "imi2026white", "kyslyi2025", "zhou2021", "bianchi2024"],
                     "Надійність джерела — це кілька вимірів: фактична точність, як у NewsGuard чи MBFC; редакційні стандарти, як у білому списку ІМІ; "
                     "і маніпулятивність подачі. Ми вимірюємо саме третій — надійність за ознаками маніпуляцій. Критерії — 10 технік таксономії UNLP у чотирьох групах. "
                     "Метрики: оцінка поста — найсильніша техніка; рейтинг джерела — середнє оцінок постів; шкала 0–100. "
                     "Фактичну точність система теж показує — через збіги зі спростуваннями фактчекерів, — але в цю оцінку не змішує.",
                     bt=250, rt=724)
    L.append(("rating", s2b))

    def s3(n, t):
        ST = "#1f5fa8"   # колір статусу твердження: факт / припущення
        items = [("Обсяг — шум", "у каналу мало постів → одна випадкова оцінка сильно зсуває середнє; засіб — згладжування до загального середнього",
                  "встановлений факт [1]"),
                 ("Мова — помиляється детектор", "той самий зміст може отримати різну оцінку залежно від мови. Нейромережа хапається за легку ознаку — «ярлик», "
                                                 "а в навчальних даних маніпулятивні 61,9 % українських і 75,5 % російських постів: вона може вивчити «російська = маніпулятивніше»",
                  "механізм відомий [2]; для детекторів маніпуляцій uk/ru не перевірено — наше припущення, підкріплене даними [3]"),
                 ("Подія — детектор правий, спотворюється рейтинг", "про обстріл усі джерела пишуть зі страхом і навантаженою лексикою — техніки справді є в тексті. "
                                                                    "Але канал, що багато пише про важкі події, отримує гірший рейтинг за тієї самої поведінки. "
                                                                    "Власна маніпуляція джерела — лише те, що понад рівень інших джерел на тій самій події",
                  "прямих досліджень для рейтингу джерел немає; порівняння на одній історії — лише для партійних медіа [4]; наше припущення")]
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
                    "і на цій основі оцінює надійність новинного джерела так, щоб оцінка відображала поведінку самого джерела, а не мову публікацій, склад подій чи обсяг даних.", 22.5)
               + f'<div style="display:flex;gap:40px;margin:12px 0 12px">'
               f'<p style="flex:1;font-size:{sz}px;line-height:{round(sz * 1.3)}px;color:{INK2}"><b style="color:{INK}">Об’єкт</b> — процес '
               f'автоматизованого виявлення маніпулятивного впливу в новинах і оцінювання надійності їх джерел.</p>'
               f'<p style="flex:1;font-size:{sz}px;line-height:{round(sz * 1.3)}px;color:{INK2}"><b style="color:{INK}">Предмет</b> — нейромережеві '
               f'моделі виявлення маніпулятивних технік і методи агрегації їх оцінок до рівня джерела.</p></div>')
        rows = [["1", "Проаналізувати проблему й наявні методи, визначити чинники, що спотворюють оцінку джерела (обсяг, мова, подія), і сформулювати гіпотези"],
                ["2", "Зібрати корпус україно- й російськомовних Telegram-каналів і онлайн-видань, підготувати розмічені навчальні дані"],
                ["3", "Обрати й навчити нейромережеві моделі виявлення маніпулятивних технік і пояснення результату"],
                ["4", "Розробити індекс надійності джерела з поправками на мову й подію та з урахуванням обсягу даних"],
                ["5", "Експериментально перевірити якість моделей і висунуті гіпотези"],
                ["6", "Реалізувати програмну систему з обробкою нових публікацій у реальному часі"]]
        inner = top + table(["№", "Задачі"], rows, [5, 95], 18)
        return slide("goal", 0, "Мета і задачі", "Мета: виявлення технік і неупереджена оцінка джерела",
                     "<b>Маємо:</b> рейтинг-середнє, який спотворюють шум обсягу, мова й подія. <b>Питання:</b> що саме має бути отримано і через які кроки до цього дійти?", inner,
                     "мета охоплює два рівні: публікацію (які маніпулятивні техніки є в тексті й де саме) і джерело (індекс надійності без впливу мови, "
                     "подій і шуму обсягу). Шість задач ведуть від аналізу й гіпотез через дані й моделі до індексу, його перевірки й робочої системи. "
                     "Спершу — що вже зроблено іншими.",
                     n, t, [], "Мета має два рівні. Перший — публікація: система показує, які маніпулятивні техніки є в тексті і де саме. "
                     "Другий — джерело: на основі оцінок публікацій система оцінює надійність джерела, і ця оцінка не має залежати від того, про які події і якою мовою воно пише. "
                     "Шість задач — від аналізу проблеми до робочої системи.")
    L.append(("goal", s4))

    def s5(n, t):
        def idea(title, rows):
            return (f'<p style="font-size:{round(21 * K)}px;line-height:{round(28 * K)}px;font-weight:700;background:{INK};color:#ffffff;'
                    f'padding:8px 14px">{title}</p>'
                    + table(["Питання", "Гіпотеза", "Підтверджено, якщо…"], rows, [22, 40, 38], 16.5))
        a_rows = [["1. Чи є спотворення?", "<b>H1</b> — тема «псує» рейтинг",
                   "пости про війну оцінено значуще* гірше"],
                  ["2. Чи виправляється?", "<b>H2</b> — порівняння на одній події [1] робить рейтинг точнішим",
                   "рейтинг краще відрізняє білий список ІМІ від переліків СБУ/РНБО"],
                  ["3. Чи точніший рейтинг?", "<b>H6</b> — замовчування подій — ознака ненадійності",
                   "рейтинг з цим сигналом краще відрізняє групи джерел"]]
        b_rows = [["1. Чи є спотворення?", "<b>H3</b> — мова «псує» оцінку детектора",
                   "переклад на російську значуще* підвищує оцінку, на українську — знижує"],
                  ["2. Чи виправляється?", "<b>H4</b> — донавчання на перекладах [2] прибирає мовне зміщення",
                   "зміщення меншає, а якість падає не більше ніж на 0,01** [3]"],
                  ["3. Чи точніший рейтинг?", "<b>H5</b> — після поправок рейтинг відрізняє групи, а не мови",
                   "різниця мов незначуща*, різниця груп — значуща*"]]
        sz = round(19.5 * K)
        inner = (f'<div style="background:{SOFT};border-left:6px solid {INK};padding:7px 16px;margin-bottom:10px">'
                 f'<p style="font-size:{sz}px;line-height:{round(sz * 1.28)}px;color:{INK}">Ідею («подія спотворює рейтинг», «мова спотворює рейтинг») '
                 f'не перевірити одним експериментом, тому кожну розкладаємо на ланцюжок із трьох гіпотез — трьох послідовних питань: '
                 f'<b>чи справді є спотворення → чи можна його виправити → чи стає рейтинг джерела точнішим</b>. '
                 f'Ідею підтверджено, лише якщо підтверджено весь її ланцюжок (кон’юнктивне правило рішення); якщо спотворення немає, ідею спростовано.</p></div>'
                 + '<div style="display:flex;gap:36px">'
                 + f'<div style="flex:1">{idea("Ідея А: подія спотворює рейтинг", a_rows)}</div>'
                 + f'<div style="flex:1">{idea("Ідея Б: мова спотворює рейтинг", b_rows)}</div></div>'
                 )
        return slide("hyp", 0, "Гіпотези", "Від двох ідей — до гіпотез, що їх підтвердять або спростують",
                     "<b>Маємо:</b> два припущення про спотворення рейтингу — подія і мова (слайд 4), яких наявні підходи разом не перевіряють (слайд 6). "
                     "<b>Питання:</b> як перевірити кожне так, щоб його можна було і підтвердити, і спростувати?", inner,
                     "два припущення перетворено на дві ідеї та шість гіпотез — по три на ідею; кожна гіпотеза має критерій, за яким її можна спростувати. "
                     "Критерії записано до експериментів (13.10.2026), що виключає підгонку висновків під отримані числа. Далі — з чого складається індекс і де в ньому місце кожної гіпотези.",
                     n, t, ["morlan2025", "kaushik2020", "piaggio2012"],
                     "Зі слайда 3 маємо дві ідеї: подія і мова можуть спотворювати рейтинг. Кожну перевіряємо питаннями: чи є проблема, чи виправляється, чи кращий рейтинг. "
                     "Для події це H1, H2 і H6 — чи покращує рейтинг врахування того, про які події джерело мовчить; для мови — H3, H4 і H5. "
                     "Критерії записано до експериментів. Допуск 0,01 на якість означає: виправлення не має погіршити детектор більше, ніж різниця між 2-м і 3-м місцями змагання UNLP.",
                     bt=284, rt=730, fn=["<b>* значуще</b> — 90 % інтервал різниці (бутстреп) не містить нуля, тобто ефект не пояснюється випадковістю вибірки.",
                                 "<b>** 0,01</b> — менше за різницю між 2-м і 3-м місцями змагання UNLP 2025 (0,014): виправлення не має робити детектор помітно гіршим."])
    L.append(("hyp", s5))

    def s6(n, t):
        Y, N = "✓", "—"
        rows = [["Виявлення технік у тексті: UNLP 2025 [1]", "знаходить техніки маніпуляції в окремому тексті", "текст", N, N],
                ["Профілювання медіа [2]; рейтинги доменів LLM [3]", "оцінює видання за зовнішніми мітками або мовною моделлю", "джерело", N, N],
                ["Тест перекладу для токсичності [4]", "той самий твіт німецькою на 8,5 % «токсичніший», ніж англійською", "текст", N, "✓ (токсичність, de/en)"],
                ["Контрфактичні пари [5]", "навчання на парах «той самий зміст — інша ознака» прибирає хибні ознаки", "текст", N, "✓ (не для uk/ru)"],
                ["Порівняння на одній історії [6]", "порівнює медіа на тих самих новинах", "джерело", "✓ (партійні медіа)", N],
                ["<b>Ця робота</b>", "<b>техніки в тексті → індекс джерела з поправками на мову й подію та інтервалом</b>", "<b>текст + джерело</b>", "<b>✓</b>", "<b>✓ тест перекладу uk/ru</b>"]]
        inner = table(["Підхід", "Що робить", "Рівень", "Техніки в контексті події*", "Техніки й мова**"], rows, [25, 37, 12, 13, 13], 16.5, hl=5)
        return slide("gap", 0, "Аналіз підходів", "Наявні підходи не контролюють подію й мову на рівні джерела",
                     "<b>Питання:</b> що вже вміють наявні підходи і чого їм бракує, щоб відокремити джерело від мови й події?", inner,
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
    def s7b(n, t):
        keys = ["casella1985"]
        rt, H = lay(keys, ())
        CB, CA, CN = "#1f5fa8", "#1a7f4b", "#767676"      # мова (ідея Б), подія (ідея А), шум обсягу

        def frac(num, den):
            return (f'<span style="display:inline-block;vertical-align:middle;text-align:center;margin:0 6px">'
                    f'<span style="display:block;border-bottom:2px solid {INK};padding:0 8px 2px">{num}</span>'
                    f'<span style="display:block;padding-top:2px">{den}</span></span>')

        def col(c, t_):
            return f'<span style="color:{c};font-weight:700">{t_}</span>'
        ab = col(CN, "α"), col(CN, "β"), col(CN, "ω<sub>i</sub>"), col(CN, "W<sub>s</sub>")
        fs = f"font-family:{SERIF};font-size:27px;line-height:34px"
        sqi = (f'<div style="display:flex;align-items:center;gap:22px;padding:2px 16px 8px">'
               f'<p style="font-size:21px;line-height:26px;width:250px;color:{INK2}"><b style="color:{INK}">Було</b> — SQI, слайд 3: згладжене середнє оцінок постів</p>'
               f'<p style="{fs}">SQI<sub>s</sub> = 100 · ( 1 − {frac(f"{ab[0]} + Σ {ab[2]} · x<sub>i</sub>", f"{ab[0]} + {ab[1]} + {ab[3]}")} ),'
               f'&nbsp;&nbsp;&nbsp; x<sub>i</sub> = max<sub>j</sub> p<sub>j</sub>(i)</p></div>')
        fplus, mu = col(CB, "f<sup>+</sup>(i)"), col(CA, "μ(e<sub>i</sub>)")
        sqie = (f'<div style="display:flex;align-items:center;gap:22px;border:3px solid {NOC};padding:6px 16px">'
                f'<p style="font-size:21px;line-height:26px;width:250px;color:{INK2}"><b style="color:{NOC}">Пропонується</b> — SQI-E: замість оцінки поста — оцінка з поправками</p>'
                f'<p style="{fs}">SQI-E<sub>s</sub> = 100 · ( 1 − {frac(f"{ab[0]} + Σ {ab[2]} · x<sub>i</sub><sup>adj</sup>", f"{ab[0]} + {ab[1]} + {ab[3]}")} ),'
                f'&nbsp;&nbsp;&nbsp; x<sub>i</sub><sup>adj</sup> = m + {fplus} − {mu}</p></div>')
        items = [(fplus, CB, "оцінка поста i детектором, донавченим на перекладах: той самий зміст — та сама оцінка обома мовами",
                  "поправка на <b>мову</b> · ідея Б: лишається, якщо підтвердяться H3 і H4"),
                 (mu, CA, "середня оцінка інших джерел на тій самій події e<sub>i</sub> (мови — з рівною вагою); різниця — надлишкова маніпулятивність поста",
                  "поправка на <b>подію</b> · ідея А: лишається, якщо підтвердяться H1 і H2; окремий доданок — лише за H6"),
                 (col(CN, "α, β, ω<sub>i</sub>, W<sub>s</sub>"), CN, "згладжування для джерел з малою кількістю постів, вага давності поста й сума ваг; m — середня оцінка по корпусу",
                  "<b>шум обсягу</b> · відомий засіб [1], гіпотези не потребує; підсумок перевіряє H5")]
        lst = "".join(f'<div style="display:flex;gap:14px;border-left:6px solid {c};padding:3px 0 3px 14px;margin-top:9px">'
                      f'<p style="font-family:{SERIF};font-size:25px;line-height:30px;width:170px;flex:none">{sym}</p>'
                      f'<p style="font-size:21px;line-height:27px;color:{INK}">— {d}<br><span style="color:{INK2}">{h}</span></p></div>'
                      for sym, c, d, h in items)
        inner = sqi + sqie + lst
        return slide("idx", 1, "Задум · індекс з поправками", "Від SQI до SQI-E: формула і місце кожної поправки",
                     "<b>Маємо:</b> індекс SQI (слайд 3), три його спотворення (слайд 4) і гіпотези про два з них (слайд 7). "
                     "<b>Питання:</b> як змінити формулу індексу, щоб прибрати кожне спотворення?", inner,
                     "пропонований індекс SQI-E відрізняється від SQI одним: замість оцінки поста береться оцінка з двома поправками — на мову (f⁺) і на подію (μ); "
                     "шум обсягу прибирає згладжування, як і в SQI. Це формула-кандидат: гіпотези ідей А і Б треба перевірити, щоб вирішити, "
                     "які доданки в ній лишаться. Кожен доданок обчислює окремий блок конвеєра.",
                     n, t, keys,
                     "На третьому слайді ми ввели індекс SQI — згладжене середнє оцінок постів у шкалі від нуля до ста. Пропонований індекс SQI-E відрізняється одним: "
                     "замість оцінки поста береться оцінка з двома поправками. Перша — f з плюсом: це оцінка детектором, донавченим на перекладах, поправка на мову; "
                     "вона лишиться, якщо підтвердяться гіпотези ідеї Б. Друга — мю: середня оцінка інших джерел на тій самій події, поправка на подію; "
                     "вона лишиться, якщо підтвердяться гіпотези ідеї А. Шум обсягу прибирає згладжування — це відомий засіб, він є і в SQI. "
                     "Отже, це формула-кандидат: гіпотези треба перевірити, щоб вирішити, які доданки в ній лишаться.", rt=rt)
    L.append(("idx", s7b))


    def pre(have, q):
        """Преамбула-місток: що вже встановлено попередніми слайдами → яке питання вирішує цей слайд."""
        return f"<b>Маємо:</b> {have} <b>Питання:</b> {q}"

    FN_AUC = ("<b>* AUC</b> — ймовірність того, що випадковий канал білого списку ІМІ має вищий рейтинг, ніж випадковий канал "
              "з переліків СБУ/РНБО: 0,5 — навмання, 1 — повне розрізнення.")
    FN_EFF = ("<b>** ефект мови / групи</b> — різниця оцінок за мовою / еталонною групою джерела за інших рівних умов "
              "(регресія, 90 % інтервал); ефект мови має прямувати до нуля.")
    ok_ = f'<b style="color:{OKC}">✓ підтверджено</b>'
    no_ = f'<b style="color:{NOC}">✗ не підтверджено</b>'
    part_ = f'<b style="color:{PARTC}">◐ частково</b>'

    def s8(n, t):
        T = lambda t_: f'<span style="font-family:{SERIF}">{t_}</span>'
        steps = [("1", "Детектор", T("x<sub>i</sub>") + " — оцінка поста", "оцінює 10 технік у кожному пості",
                  '<span class="nx"><b>M1*</b> (детектор технік) — Gemma 2-2B + LoRA</span>',
                  ["<b>H3</b> — мова «псує» оцінку детектора"]),
                 ("2", "Корекція мови", T("f<sup>+</sup>(i)") + " — поправка на мову", "той самий детектор, донавчений на перекладах uk↔ru",
                  '<span class="nx"><b>M1</b>, донавчена на перекладах</span>',
                  ["<b>H4</b> — донавчання на перекладах прибирає мовне зміщення"]),
                 ("3", "Події", T("e<sub>i</sub>") + " — подія поста", "групує пости різних каналів про ту саму новину",
                  '<span class="nx"><b>M3</b> (події) — multilingual-e5-base</span>',
                  ["<b>H1</b> — тема «псує» рейтинг"]),
                 ("4", "Поправки", T("μ(e<sub>i</sub>)") + " — поправка на подію", "середня оцінка інших джерел на події; замовчування",
                  "— (розрахунок)",
                  ["<b>H2</b> — порівняння на одній події робить рейтинг точнішим", "<b>H6</b> — замовчування подій — ознака ненадійності"]),
                 ("5", "Індекс", T("α, β, ω<sub>i</sub>, W<sub>s</sub>") + " — згладжування", "згладжене середнє надлишків → SQI-E, 90 % інтервал",
                  "— (розрахунок)",
                  ["<b>H5</b> — після поправок рейтинг відрізняє групи, а не мови"]),
                 ("6", "Пояснення", "поза формулою", "де техніка в тексті, мішень і тон, збіги зі спростуваннями",
                  "M2, M4, M5 — XLM-R-large",
                  ["гіпотез немає: це мета рівня публікації"])]
        fn = ["<b>* M1–M5</b> — позначення нейромережевих моделей конвеєра; кольори моделей однакові на всіх рисунках. "
              "Номери й назви блоків далі показано на смузі «Конвеєр» угорі праворуч."]
        rt, H = lay((), fn)
        intro = (f'<div style="background:{SOFT};border-left:6px solid {INK};padding:7px 16px">'
                 f'<p style="font-size:23px;line-height:29px;color:{INK}">Кожен доданок формули SQI-E (слайд 8) має хтось обчислити — це <b>блок конвеєра</b>. '
                 f'Гіпотеза стосується доданка і перевіряється на блоці, який його обчислює; якщо вона не підтверджується, доданок прибирається з формули.</p></div>')
        w = (XW - 2 * 24) // 3
        hh, top0 = 180, 86
        cards = intro
        for k, (num, a_, term, b_, net, hyps) in enumerate(steps):
            x, y = (k % 3) * (w + 24), top0 + (k // 3) * (hh + 12)
            hy = "".join(f'<p style="font-size:19px;line-height:24px">{h}</p>' for h in hyps)
            cards += (f'<div style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{hh}px;border:{3 if k < 5 else 1}px solid {INK};'
                      f'padding:6px 14px;background:{"#ffffff" if k % 2 else SOFT}">'
                      f'<p style="font-size:23px;line-height:30px;font-weight:700"><span style="font-family:{SERIF};font-size:28px">{num}</span>&nbsp; {a_}: '
                      f'<span style="font-weight:400">{term}</span></p>'
                      f'<p style="font-size:19px;line-height:24px;color:{INK2}">{b_}</p>'
                      f'<p style="font-size:19px;line-height:24px"><b>Нейромережа:</b> {net}</p>'
                      f'<div style="position:absolute;left:14px;right:14px;bottom:6px;background:{HL};padding:3px 8px">'
                      f'<p style="font-size:19px;line-height:24px;color:{MUTE}">Перевіряє:</p>{hy}</div></div>')
            if k % 3 < 2:
                cards += f'<p style="position:absolute;left:{x + w}px;top:{y + 72}px;width:24px;text-align:center;font-size:28px">›</p>'
        return slide("stages", 1, "Задум · конвеєр-кандидат", "Конвеєр-кандидат: де перевіряється кожна гіпотеза",
                     pre("формулу-кандидат SQI-E: кожен її доданок хтось має обчислити.",
                         "який блок конвеєра обчислює кожен доданок формули і яку гіпотезу про цей доданок там перевіряємо?"), cards,
                     "встановлено відповідність «доданок формули → блок конвеєра → гіпотеза»: п'ять блоків обчислюють складові SQI-E, шостий пояснює оцінку читачеві й на число індексу не впливає. Далі проходимо блоки по черзі; для цього спершу потрібні дані й навчені моделі.",
                     n, t, [], "Щоб порахувати індекс, задумуємо конвеєр із шести блоків. Детектор технік — тут перевіряємо, чи мова псує оцінку; "
                     "корекція мови — чи це виправляється; події — чи тема псує рейтинг; поправки на подію й замовчування; агрегація в індекс. "
                     "Шостий блок — пояснення для читача, в індекс він не входить. Правило просте: складова лишається, лише якщо перевірка показала її користь. "
                     "Далі — дані, моделі, і йдемо по блоках по черзі.", rt=rt, fn=fn)
    L.append(("stages", s8))

    # ---------------- ДАНІ Й МОДЕЛІ
    def s10(n, t):
        keys = ["imi2026white", "nv2022sbu", "ukrinform2021"]
        fn = ["<b>* еталон</b> — зовнішня оцінка якості джерела, не залежна від наших моделей: білий список ІМІ (редакційні стандарти) [1] "
              "і переліки каналів, оприлюднені СБУ й РНБО [2; 3]."]
        rt, H = lay(keys, fn)
        big = lambda v: f'<span style="font-family:{SERIF};font-size:30px;font-weight:700">{v}</span>'
        rows = [[big("28") + " Telegram-каналів", "≈ 95 тис. постів за 02–10.2026 (76 008 — для індексу), 51 897 фото",
                 "на них рахується індекс джерела й перевіряються гіпотези; з них беруться вибірки для розмітки"],
                [big("22") + " онлайн-видання", "84 456 статей", "перевірка, чи переноситься метод з постів на статті"],
                [big("13 251") + " матеріал фактчекерів", "8 887 мовних версій спростувань", "база спростованих тверджень для блока «Пояснення»"],
                ["<b>Еталони*</b> якості каналів", "15 — білий список ІМІ [1]; 6 — переліки СБУ/РНБО [2; 3]; 7 — без мітки",
                 "лише перевірка: чи відрізняє рейтинг ці групи; у навчання й в індекс не входять"]]
        inner = (table(["Що зібрано (сирі дані без міток)", "Обсяг", "Для чого потрібно"], rows, [26, 34, 40], 20, hl=0)
                 + '<div style="height:12px"></div>'
                 + note("<b>Загроза:</b> канали з переліків майже всі російськомовні — рейтинг може відрізняти групи лише тому, що відрізняє мови. "
                        "Тому вплив мови перевіряється окремо (блоки 1, 2 і 5).", 20.5))
        return slide("corpus", 2, "Дані · корпус", "Корпус: сирі дані без міток і зовнішні еталони",
                     pre("конвеєр-кандидат, блокам якого потрібні дані.", "які сирі дані зібрано, для чого потрібна кожна частина і чим вони обмежені?"), inner,
                     "зібрано три власні корпуси сирих даних: Telegram-канали — для розрахунку індексу й перевірки гіпотез, онлайн-видання — для перевірки перенесення, "
                     "архів фактчекерів — для пояснень; незалежні еталони [1–3] — лише для перевірки. Міток у корпусі немає, "
                     "а нейромережі конвеєра навчаються на прикладах з правильними відповідями — їх ще треба отримати.",
                     n, t, keys, "Корпус — це сирі дані без міток. Двадцять вісім Telegram-каналів, майже 95 тисяч постів: на них рахується індекс і перевіряються гіпотези. "
                     "Двадцять два сайти, 84 тисячі статей — для перевірки перенесення. Архів фактчекерів — для пояснень. "
                     "Еталони — білий список ІМІ й переліки СБУ та РНБО — у навчання й індекс не входять, лише в перевірку. "
                     "Головна загроза: канали з переліків майже всі російськомовні, тож мову й групу треба розділяти.", rt=rt, fn=fn)
    L.append(("corpus", s10))

    def s11(n, t):
        keys = ["kyslyi2025", "krippendorff2004"]
        fn = ["<b>* α Кріппендорфа, κ Коена</b> — згода розмітника з автором з поправкою на випадковість: 1 — повна згода, 0 — як навмання; "
              "мітки вважають придатними за α ≥ 0,667 [2]. Автор перевіряв <b>сліпо</b> — не бачачи міток моделі."]
        rt, H = lay(keys, fn)
        intro = (f'<div style="background:{SOFT};border-left:6px solid {INK};padding:7px 16px;margin-bottom:10px">'
                 f'<p style="font-size:22px;line-height:28px;color:{INK}">Нейромережу навчають на прикладах з правильними відповідями, тому <b>кожній моделі конвеєра потрібен свій датасет</b>: '
                 f'готовий, якщо він існує, або вибірка з корпусу, розмічена мовною моделлю Claude під перевіркою автора (людей-розмітників не було). Модель подій M3 навчання не потребує.</p></div>')
        rows = [["M1, блок 1<br>M2, блок 6", "які з 10 технік є в пості й де саме в тексті",
                 "<b>UNLP 2025</b> [1] — готовий еталон змагання, розмітка Texty.org.ua",
                 "9 557 постів (3 822 навчальні): єдиний набір з мітками технік українською й російською"],
                ["M1, блок 2", "не зважати на мову тексту",
                 "<b>переклади</b> тих самих навчальних постів іншою мовою (NLLB-200), мітки оригіналу",
                 "3 822: по одному перекладу на кожен навчальний пост"],
                ["M4, блок 6", "чи пост політичний, про кого він, з яким тоном, який наратив",
                 "<b>вибірка постів корпусу</b>; мітки Claude, α* з автором 0,72–0,91",
                 "1 136: готового датасету немає, розмічено власну вибірку"],
                ["M5, блок 6", "чи пост повторює вже спростоване твердження",
                 "<b>пари «твердження — пост»</b>; мітки Claude, α* з автором 0,72",
                 "1 661 пара, з них 92 збіги: збіги рідкісні, тому пар багато"],
                ["M1′, статті", "техніки в абзацах статей, а не в постах",
                 "<b>абзаци статей</b>; мітки Claude, κ* з автором 0,52 → 1,0 після уточнення правила",
                 "1 000 + 200 тестових: детектор постів на статтях хибно тривожив"]]
        inner = (intro + table(["Модель і блок", "Чого вона має навчитися", "Датасет і звідки мітки", "Обсяг і чому такий"], rows, [21, 21, 29, 29], 16.5))
        return slide("datasets", 2, "Дані · датасети для навчання", "Датасети: кожній нейромережі — свої приклади з мітками",
                     pre("сирий корпус без міток.", "на яких прикладах навчати кожну нейромережу конвеєра і звідки взяти правильні відповіді?"), inner,
                     "встановлено: для технік і фрагментів є зовнішній еталон UNLP 2025 [1]; переклади потрібні лише для корекції мови; для трьох нових задач "
                     "готових датасетів немає, тому розмічено вибірки корпусу мовною моделлю під сліпою перевіркою автора (згода 0,72–0,91 — вище порога 0,667 [2]). "
                     "Обсяг кожного датасету визначає задача. Дані є — лишається обрати нейромережі.",
                     n, t, keys, "Нейромережу навчають на прикладах з правильними відповідями, тому кожній моделі потрібен свій датасет. "
                     "Для технік і фрагментів є готовий еталон — набір змагання UNLP 2025. Переклади цих самих постів потрібні для корекції мови. "
                     "Для політичного шару, спростувань і статей готових датасетів немає: розмічено вибірки корпусу. Мітки ставила мовна модель Claude, "
                     "я сліпо перевіряв вибірку; згода 0,72–0,91 — вище порога придатності. Локальну Qwen3 відкинуто: її згода з автором нижча за поріг.", rt=rt, fn=fn)
    L.append(("datasets", s11))

    def s9(n, t):
        keys = ["gemma2", "conneau2020", "wang2024e5"]
        fn = ["<b>* типи мереж:</b> класифікатор — ймовірності класів для всього тексту; токенний — для кожного слова; бі-енкодер — текст → вектор "
              "для швидкого пошуку; крос-енкодер — читає пару текстів разом; LoRA — донавчання малими адаптерами замість усіх ваг."]
        rt, H = lay(keys, fn)
        rows = [[sq("M1") + ", блоки 1–2", "Gemma 2-2B + LoRA [1]", "класифікатор, 2,6 млрд", "TF-IDF, XLM-R-large, Gemma 2-27B", "клас лідерів UNLP 2025; 27B не вміщується в 12 ГБ"],
                [sq("M3") + ", блок 3", "multilingual-e5-base [3]", "бі-енкодер, 278 млн", "HDBSCAN, BERTopic", "спільний простір двох мов; працює на потоці"],
                [sq("M2") + ", блок 6", "XLM-R-large [2]", "токенний, 550 млн", "генеративна LLM", "розмітка кожного слова, поріг за даними"],
                [sq("M4") + " і наратив, блок 6", "XLM-R-large [2]", "багатозадачний", "окремі моделі, LLM", "спільне подання для трьох полів"],
                [sq("M5") + ", блок 6", "e5 + XLM-R-large", "бі- + крос-енкодер", "схожість векторів, правило", "швидкий пошук + точна перевірка пари"]]
        inner = (table(["Задача (блок конвеєра)", "Нейромережа", "Тип*, розмір", "Порівнювали з", "Чому обрано"], rows, [23, 17, 15, 19, 26], 18)
                 + '<div style="height:12px"></div>'
                 + note("<b>Єдиний протокол навчання:</b> дані ділять на 5 частин (фолдів) — модель вчиться на чотирьох і прогнозує п'яту («поза фолдом»); "
                        "пороги й калібрування підбирають лише за такими прогнозами; закритий тест — один раз; одна відеокарта RTX 5070, 12 ГБ.", 19))
        return slide("choice", 2, "Моделі · вибір нейромереж", "Під кожен блок конвеєра — свій тип нейромережі",
                     pre("дані й мітки для кожної задачі.", "якою нейромережею розв'язувати кожен блок конвеєра і з чим її порівнювати?"), inner,
                     "моделі обрано за типом задачі, порівнянням з альтернативами й обмеженням однієї відеокарти на 12 ГБ. Великі мовні моделі (LLM) "
                     "використано лише для розмітки — у конвеєрі працюють лише власні навчені моделі. Єдиний протокол навчання виключає підгонку під тест. "
                     "Далі йдемо по блоках конвеєра, починаючи з детектора.",
                     n, t, keys, "Під кожен блок свій тип мережі. Для технік — Gemma 2-2B з LoRA: це клас переможців змагання, а модель-переможець на 27 млрд параметрів "
                     "не вміщується у відеокарту. Усі моделі навчено за одним протоколом: п'ять фолдів, пороги лише за прогнозами поза фолдом, закритий тест один раз.",
                     rt=rt, fn=fn)
    L.append(("choice", s9))

    # ---------------- ПЕРЕВІРКА: блок за блоком
    def s12(n, t):
        keys = ["hu2022", "kyslyi2025", "platt1999"]
        fn = ["<b>* macro-F1</b> — середнє F1 за 10 техніками (F1 поєднує точність і повноту; 1 — ідеал): рідкісні техніки важать стільки ж, як часті.",
              "<b>** ECE</b> — середня різниця між ймовірністю, яку дає модель, і фактичною часткою правильних відповідей; 0 — ідеальне калібрування."]
        rt, H = lay(keys, fn)
        inner = (box(para("<b>Навчання:</b> Gemma 2-2B + LoRA (ранг 16) [1], 3 822 пости, 5 фолдів × 3 епохи; пороги класів і калібрування Платта [3] — "
                          "за прогнозами поза фолдом.", 20)
                     + '<div style="height:10px"></div>'
                     + table(["Модель", "macro-F1* на закритому тесті"], [["TF-IDF + логістична регресія (база)", "0,402"], ["XLM-R-large", "0,439"],
                                                                          ["<b>Gemma 2-2B + LoRA</b>", "<b>0,468</b> [0,455; 0,481]"],
                                                                          ["ансамбль трьох моделей", "0,475 (+0,007, не значуще)"]], [58, 42], 20, hl=2),
                     0, 0, 700)
                 + img(FIG / "4_leaderboard_ours.png", 950, min(H, 320), left=746, top=0)
                 + box(para("Калібрування: ECE** на тесті 0,105 → 0,012 — ймовірності технік можна усереднювати в індексі.", 20, INK2), 746, 330, 950))
        return slide("m1", 3, "Перевірка · блок 1: детектор технік", "Детектор технік M1: нейромережа Gemma 2-2B + LoRA",
                     pre("дані, моделі й протокол навчання.", "чи достатньо якісний детектор технік на одній відеокарті, щоб будувати на ньому рейтинг джерел?"), inner,
                     "встановлено: Gemma 2-2B з LoRA досягає macro-F1 0,468 — між 2-м і 3-м місцем змагання [2] — на моделі, у 13 разів меншій за модель переможця; "
                     "ансамбль значущо не додає, тому в системі одна модель. Детектор придатний як основа рейтингу, якщо він однаково оцінює тексти обома мовами; це перевіряє H3.",
                     n, t, keys, "Блок перший — детектор технік. Кожен крок складності окупився: TF-IDF 0,402, XLM-R 0,439, Gemma з LoRA 0,468 — між другим і третім місцем змагання. "
                     "Ансамбль додає лише сім тисячних, тому в системі одна модель. Після калібрування ймовірності можна усереднювати. "
                     "Лишається питання: чи однаково детектор оцінює обидві мови.", rt=rt, fn=fn, blk=1)
    L.append(("m1", s12))

    def s19(n, t):
        keys = ["geirhos2020", "nogara2025"]
        fn = ["<b>* значуще</b> — 90 % інтервал різниці (бутстреп) не містить нуля, тобто ефект не пояснюється випадковістю вибірки.",
              "<b>** тест перекладу</b> [2] — той самий текст оцінюють до й після машинного перекладу: зміст той самий, тож зміна оцінки (Δk₁ на рисунку) — "
              "внесок мови. Протилежні знаки двох напрямів виключають пояснення «переклад просто псує текст».",
              "<b>NLLB-200, M2M-100</b> — дві незалежні нейромережі машинного перекладу (Meta): збіг результатів показує, що ефект не залежить від перекладача."]
        rt, H = lay(keys, fn)
        hc = hcard(3, "мова «псує» оцінку детектора: той самий зміст російською отримує вищу оцінку маніпулятивності, бо нейромережа вчиться на «ярликах» [1].",
                   "переклад на російську значуще* підвищує оцінку, на українську — знижує.", "ok")
        ih = H - 92
        iw = round(ih * 3388 / 1493)
        inner = (hc + img(FIG / "4_h3_translation_test.png", iw, ih, left=0, top=92)
                 + box(bullets(["тест перекладу**: uk → ru <b>+0,096</b> [0,081; 0,113], ru → uk <b>−0,070</b>; іншим перекладачем (M2M-100) +0,090 і −0,046;",
                                "нейтральні тексти хибно позначено маніпулятивними: <b>45,0 %</b> російських проти <b>20,6 %</b> українських;",
                                "та сама новина двома мовами в різних каналах (1 038 природних пар): російська версія <b>+0,083</b>;",
                                "зміщення є в усіх трьох архітектурах: TF-IDF +0,118, XLM-R +0,079, Gemma +0,083."], 21, 10), iw + 40, 92, XW - iw - 40))
        return slide("h3", 3, "Перевірка · блок 1: мовне зміщення", "H3 (мова «псує» оцінку детектора) — підтверджено",
                     pre("якісний детектор; але в навчальних даних маніпулятивні 61,9 % українських і 75,5 % російських постів.",
                         "чи залежить оцінка від самої мови тексту?"), inner,
                     "встановлено: російська версія того самого тексту стабільно отримує вищу оцінку маніпулятивності. Ефект відтворено двома перекладачами, "
                     "на природних парах і в трьох архітектурах, отже це властивість навчальних даних, а не перекладу чи однієї моделі. "
                     "Для рейтингу це означає штраф російськомовним джерелам незалежно від їх поведінки — його треба прибрати.",
                     n, t, keys, "Перевірка H3. Беремо той самий текст і перекладаємо: на російську — оцінка зростає на 0,096, на українську — падає на 0,070. "
                     "Другий перекладач дає те саме. Нейтральні тексти детектор хибно позначає маніпулятивними у 45 % для російської проти 21 % для української. "
                     "На природних парах — тій самій новині двома мовами — різниця 0,083. Це зміщення є в усіх трьох архітектурах.", rt=rt, fn=fn, blk=1)
    L.append(("h3", s19))

    def s20(n, t):
        keys = ["kaushik2020", "nllb2024"]
        fn = ["<b>* хибне спрацювання</b> — нейтральний текст, який детектор позначив маніпулятивним; розрив ru − uk показує, наскільки частіше це стається "
              "з російськими текстами; в. п. — відсоткові пункти."]
        rt, H = lay(keys, fn)
        hc = hcard(4, "донавчання на перекладах [1] прибирає мовне зміщення: якщо кожен навчальний пост є обома мовами з тією самою міткою, мова перестає бути підказкою.",
                   "зміщення меншає, а якість падає не більше ніж на 0,01.", "ok")
        ih = H - 92
        iw = round(ih * 2374 / 1441)
        g = lambda v: f'<span style="border:3px solid {OKC};padding:1px 7px;font-weight:700;white-space:nowrap">{v}</span>'
        inner = (hc + img(FIG / "4_fpr_by_language.png", iw, ih, left=0, top=92)
                 + box(table(["Показник", "До", "Після", "Що це означає (головне — в рамках)"],
                             [["хибні спрацювання* на нейтральних: uk / ru", "20,6 % / 45,0 %", "23,2 % / 30,6 %", "російські тексти вже не «караються» вдвічі частіше"],
                              ["<b>розрив хибних спрацювань ru − uk</b>", g("24,4 в. п."), g("7,4 в. п."), "<b>головне: зміщення зменшилося втричі</b>"],
                              ["природні пари: ru − uk", "+0,083", "+0,030", "та сама новина двома мовами оцінюється майже однаково"],
                              ["зсув під іншим перекладачем (M2M-100)", "0,068", "0,034", "модель перестала зважати на мову, а не звикла до перекладача"],
                              ["<b>macro-F1 на закритому тесті</b>", g("0,468"), g("0,464"), "<b>якість та сама:</b> −0,004 [−0,017; 0,008], не значуще"]],
                             [33, 16, 16, 35], 16),
                       iw + 40, 92, XW - iw - 40))
        return slide("h4", 3, "Перевірка · блок 2: корекція мови", "H4 (переклади прибирають мовне зміщення) — підтверджено",
                     pre("детектор завищує оцінку російськомовних текстів.", "чи можна прибрати це зміщення, не зіпсувавши якість детектора?"), inner,
                     "встановлено: після донавчання на 3 822 перекладах [2] розрив хибних спрацювань між мовами зменшився втричі, а зсув під перекладачем, "
                     "якого модель не бачила, — удвічі: модель перестала використовувати мову як ознаку, а не звикла до стилю одного перекладача. "
                     "Якість значущо не змінилася. Ідею Б на рівні поста підтверджено; далі — ідея А: подія.",
                     n, t, keys, "Перевірка H4. Кожен навчальний пост перекладено іншою мовою з тією самою міткою, модель донавчено. "
                     "Розрив хибних спрацювань упав з 24 до 7 відсоткових пунктів, зсув під іншим перекладачем — удвічі. Якість та сама: мінус чотири тисячні, не значуще. "
                     "Це основна модель постів. Залишкове зміщення є — про нього в обмеженнях.", rt=rt, fn=fn, blk=2)
    L.append(("h4", s20))

    def s14(n, t):
        keys = ["wang2024e5"]
        fn = ["<b>* поріг схожості</b> 0,92 і вікно 48 год обрано перебором на 72,8 тис. постів; у базі порівняння українсько- й російськомовні пости "
              "мають рівну вагу (у прикладі: російською 0,261, українською 0,085), щоб її не зсувала мовна більшість."]
        rt, H = lay(keys, fn)
        goal = (f'<div style="border:3px solid {INK};background:{SOFT};padding:7px 16px">'
                f'<p style="font-size:22px;line-height:28px"><b>Мета блока:</b> для кожного поста знайти пости інших каналів <b>про ту саму новину</b>. '
                f'<b>Навіщо:</b> щоб порівнювати пост не з усіма підряд, а з тим, як про цю саму новину написали інші, — це поправка на подію з формули (слайд 8).</p></div>')
        defs = [("Подія", "група постів різних каналів про одну новину"),
                ("База порівняння", "середня оцінка маніпулятивності постів <b>інших</b> каналів про цю подію — з нею порівнюємо оцінку нашого поста"),
                ("Модель M3", "готова нейромережа multilingual-e5-base [1]: перетворює текст на набір чисел — «вектор змісту». Її вже навчено розробниками "
                              "на мільярдах текстів, тому донавчати не треба")]
        w3 = (XW - 2 * 20) // 3
        dcards = "".join(f'<div style="position:absolute;left:{k * (w3 + 20)}px;top:84px;width:{w3}px;height:118px;border:1px solid {INK};padding:6px 14px">'
                         f'<p style="font-size:20px;line-height:26px"><b style="font-size:22px">{h}</b> — {d}</p></div>' for k, (h, d) in enumerate(defs))
        steps = [("1", "Пост → вектор змісту", "тексти про одне й те саме, українською чи російською, отримують близькі вектори"),
                 ("2", "Схожі вектори → одна подія", "пост приєднується до події, якщо дуже схожий на її пости* і минуло не більше 48 год"),
                 ("3", "Подія → база порівняння", "середня оцінка постів інших каналів на цій події")]
        scards = ""
        for k, (num, h, d) in enumerate(steps):
            scards += (f'<div style="position:absolute;left:{k * (w3 + 20)}px;top:212px;width:{w3}px;height:96px;border:2px solid {INK};background:{HL};padding:5px 14px;display:flex;gap:12px">'
                       f'<p style="font-family:{SERIF};font-size:34px;line-height:40px;font-weight:700;flex:none">{num}</p>'
                       f'<p style="font-size:20px;line-height:26px"><b>{h}</b><br><span style="color:{INK2}">{d}</span></p></div>')
            if k < 2:
                scards += f'<p style="position:absolute;left:{k * (w3 + 20) + w3}px;top:240px;width:20px;text-align:center;font-size:26px">›</p>'
        g = lambda v: f'<span style="border:3px solid {OKC};padding:0 7px;font-weight:700;white-space:nowrap">{v}</span>'
        ex = (f'<p style="font-size:23px;line-height:31px"><b>Приклад.</b> Новина про відмову припинити удари по НПЗ: 30 постів 16 каналів — це одна подія. '
              f'Пост каналу «ЗеРада» має оцінку 0,848, інші канали про цю новину — у середньому {g("0,173")} (база порівняння). '
              f'Різниця ≈ {g("+0,67")} — стільки маніпулятивності додає саме джерело, а не новина.</p>')
        res = (f'<p style="font-size:23px;line-height:31px"><b>На всьому корпусі:</b> 76 020 постів → 37 560 подій; '
               f'для {g("57,6 %")} постів знайшлися інші канали на тій самій новині, тобто є база порівняння.</p>')
        inner = goal + dcards + scards + box(ex, 0, 320, 1030) + box(res, 1070, 320, 626)
        return slide("m3", 3, "Перевірка · блок 3: події", "Блок 3. Події: модель M3 групує пости про одну новину",
                     pre("оцінку поста без мовного зміщення (блоки 1–2).", "з чим порівняти пост, щоб відокремити внесок джерела від самої новини?"), inner,
                     "встановлено: готова нейромережа без донавчання об'єднала 76 020 постів у 37 560 подій, і для 57,6 % постів є база порівняння — "
                     "оцінки інших каналів на тій самій новині. Різниця між оцінкою поста й базою показує, що додає саме джерело. "
                     "Тепер можна перевірити, чи справді тема «псує» рейтинг.",
                     n, t, keys, "Блок третій — події. Мета: для кожного поста знайти пости інших каналів про ту саму новину, щоб порівнювати пост саме з ними. "
                     "Подія — це група постів різних каналів про одну новину. База порівняння — середня оцінка постів інших каналів про цю подію. "
                     "Модель M3 — готова нейромережа, яка перетворює текст на вектор змісту; її вже навчено розробниками, тому донавчати не треба. "
                     "Три кроки: пост перетворюється на вектор; схожі вектори за 48 годин утворюють подію; для події рахується середня оцінка інших каналів. "
                     "Приклад: про одну новину написали 16 каналів. Пост «ЗеРади» має оцінку 0,85, інші канали — в середньому 0,17. "
                     "Різниця — це те, що додає саме джерело. На всьому корпусі база порівняння є для 58 % постів.",
                     rt=rt, fn=fn, blk=3)
    L.append(("m3", s14))

    def s_h1(n, t):
        fn = ["<b>* кореляція</b> — число від −1 до +1: показує, чи змінюються дві величини разом. Близько −1 — що більше однієї, то менше іншої; близько 0 — зв'язку немає.",
              "<b>** за однакових групи й мови</b> — порівнюємо воєнні й невоєнні пости джерел тієї самої групи й тієї самої мови (регресія), щоб різницю не пояснювало те, хто і якою мовою пише."]
        rt, H = lay((), fn)
        g = lambda v: f'<span style="border:3px solid {OKC};padding:0 7px;font-weight:700;white-space:nowrap">{v}</span>'
        hc = hcard(1, "тема «псує» рейтинг: пости про війну отримують вищу оцінку маніпулятивності, хоч би хто їх писав, тож канали, що багато пишуть про війну, оштрафовано.",
                   "пости про війну оцінено значуще гірше.", "no", 21)
        steps = [("1", "Позначили кожен із 76 020 постів: про війну чи ні",
                  "двома незалежними способами — за словником воєнної лексики і за близькістю вектора змісту до опису воєнної теми; пост «воєнний», якщо згодні обидва (половина постів)"),
                 ("2", "Порівняли оцінки детектора для воєнних і невоєнних постів", "за однакових групи джерела й мови**"),
                 ("3", "Порівняли канали між собою", "чи мають канали з більшою часткою воєнних постів гірший рейтинг — кореляція*")]
        left = (para("<b>Що зробили</b>", 20, extra="margin-bottom:6px")
                + "".join(f'<div style="display:flex;gap:12px;border:2px solid {INK};background:{HL};padding:5px 12px;margin-bottom:7px">'
                          f'<p style="font-family:{SERIF};font-size:30px;line-height:34px;font-weight:700;flex:none">{num}</p>'
                          f'<p style="font-size:21px;line-height:27px"><b>{h}</b><br><span style="color:{INK2}">{d}</span></p></div>' for num, h, d in steps))
        rows = [["різниця середніх оцінок поста (шкала 0–1, слайд 3): воєнні мінус невоєнні", g("−0,014") + "<br>90 % інтервал: від −0,029 до 0,000",
                 "оцінка воєнних постів у середньому на 0,014 <b>нижча</b>, тобто вони не гірші; з основним детектором −0,028"],
                ["кореляція* частки воєнних постів каналу з його рейтингом", g("+0,24"),
                 "більше постів про війну — <b>не гірший</b> рейтинг; якби тема псувала, число було б від'ємним"]]
        right = (para("<b>Що отримали</b>", 20, extra="margin-bottom:6px")
                 + table(["Що виміряли", "Результат", "Що це означає"], rows, [36, 24, 40], 17)
                 + '<div style="height:8px"></div>'
                 + note("<b>Чому два способи в кроці 1.</b> Спершу тему міряли середньою оцінкою подій каналу й отримали кореляцію* −0,79 — нібито сильний штраф. "
                        "Але цю міру пораховано з тих самих оцінок детектора, що й рейтинг: замкнене коло. Незалежна міра штрафу не показала.", 17))
        inner = hc + box(left, 0, 84, 800) + box(right, 840, 84, 856)
        return slide("h1", 3, "Перевірка · блок 3: тематика", "H1 (тема «псує» рейтинг) — не підтверджено",
                     pre("події й базу порівняння.", "чи справді джерела, що пишуть про війну, отримують гірший рейтинг лише через тематику?"), inner,
                     "встановлено: тематичного штрафу в корпусі немає — воєнні пости мають оцінку на 0,014 нижчу, а не вищу, і канали з більшою часткою воєнних постів "
                     "не мають гіршого рейтингу. Перше питання ідеї А («чи є спотворення?») має відповідь «ні». Лишається перевірити, чи дає користь "
                     "сама поправка на подію і сигнал замовчування.",
                     n, t, [], "Перевірка H1. Що зробили: кожен пост позначили — про війну він чи ні — двома незалежними способами: словником і вектором змісту. "
                     "Потім порівняли оцінки детектора для воєнних і невоєнних постів за однакових групи й мови. Різниця — мінус 0,014: воєнні пости не гірші. "
                     "На рівні каналів: більша частка воєнних постів не дає гіршого рейтингу. Отже, тематичного штрафу немає. "
                     "Важлива деталь: перша міра тематики дала кореляцію мінус 0,79, але її було пораховано з тих самих оцінок детектора — це замкнене коло.",
                     rt=rt, fn=fn, blk=3)
    L.append(("h1", s_h1))

    def s_h26(n, t):
        fn = [FN_AUC, FN_EFF]
        rt, H = lay((), fn)
        w = (XW - 36) // 2
        g = lambda v: f'<span style="border:3px solid {OKC};padding:0 7px;font-weight:700;white-space:nowrap">{v}</span>'
        did = lambda t_: (f'<p style="font-size:19px;line-height:25px;background:{HL};border-left:5px solid {INK};padding:5px 12px;margin-bottom:8px">'
                          f'<b>Що зробили:</b> {t_}</p>')
        mean = lambda t_: f'<p style="font-size:19px;line-height:25px;margin-top:8px"><b>Що це означає:</b> {t_}</p>'
        left = (hcard(2, "порівняння на одній події робить рейтинг точнішим.",
                      "рейтинг з поправкою краще відділяє білий список ІМІ від переліків СБУ/РНБО.", "no", 20)
                + did("порахували рейтинг 27 каналів двічі — без поправки на подію і з нею (від оцінки кожного поста віднято базу порівняння); "
                      "для обох рейтингів виміряли, як добре вони відділяють еталонні групи (AUC*).")
                + table(["Рейтинг", "AUC*", "Ефект мови**"], [["без поправки на подію", g("0,929"), "0,131"],
                                                             ["з поправкою на подію", g("0,917"), "0,107"]], [50, 24, 26], 18)
                + mean("розрізнення груп не зросло — гіпотезу не підтверджено. Побічна користь є: ефект мови зменшився на 19 %, "
                       "бо в базі порівняння мови мають рівну вагу."))
        right = (hcard(6, "замовчування подій — ознака ненадійності: канал, що оминає великі події, менш надійний.",
                       "рейтинг із сигналом замовчування краще відділяє групи.", "no", 20)
                 + did("для 991 великої події (про яку писали ≥ 8 каналів) порахували, скільки подій канал мав би висвітлити за своєю активністю і скільки висвітлив; "
                       "цю різницю додали до рейтингу й виміряли AUC*.")
                 + table(["Рейтинг", "AUC*"], [["з поправками, без сигналу замовчування", g("0,952")],
                                               ["+ замовчування", "0,976"],
                                               ["+ замовчування, з урахуванням мови каналу", g("0,845")]], [72, 28], 18)
                 + mean("сигнал лише відрізняв мови: російськомовні пости рідше потрапляють у події з українськими постами. "
                        "З урахуванням мови рейтинг гіршає — не підтверджено."))
        inner = box(left, 0, 0, w) + box(right, w + 36, 0, w)
        return slide("h26", 3, "Перевірка · блок 4: подія і замовчування", "H2 (порівняння на події) і H6 (замовчування) — не підтверджено",
                     pre("тематичного штрафу немає.", "чи дає тоді користь порівняння на одній події і чи є замовчування подій ознакою ненадійності?"), inner,
                     "встановлено: сама поправка на подію розрізнення груп не підвищує (0,929 → 0,917), а сигнал замовчування після врахування мови "
                     "лише погіршує рейтинг (0,952 → 0,845). В обох випадках за «подією» ховалася мова. Замовчування з формули прибрано; "
                     "поправку на подію перевіримо ще раз — разом з корекцією мови, на рівні джерела.",
                     n, t, [], "Перевірка H2 і H6. Для H2 рейтинг каналів порахували двічі — без поправки на подію і з нею — і подивилися, як добре кожен відділяє "
                     "білий список від переліків. З поправкою краще не стало: 0,929 проти 0,917. Але ефект мови зменшився на п'яту частину. "
                     "Для H6 порахували, скільки великих подій канал мав би висвітлити і скільки висвітлив. Сигнал спершу виглядав сильним — 0,976, "
                     "але після врахування мови каналу впав до 0,845: російськомовні пости просто рідше потрапляють в україномовні події. "
                     "Це артефакт групування подій, а не поведінка джерел.", rt=rt, fn=fn, blk=4)
    L.append(("h26", s_h26))

    def s21(n, t):
        fn = [FN_AUC]
        rt, H = lay((), fn)
        hc = hcard(5, "після поправок рейтинг відрізняє групи джерел, а не мови.",
                   "ефект мови стає незначущим, ефект групи лишається значущим.", "part")
        top = 92
        ih = H - top - 4
        iw = min(1040, round(ih * 3825 / 1340))
        ih = round(iw * 1340 / 3825)
        g = lambda v: f'<span style="border:3px solid {OKC};padding:0 6px;font-weight:700;white-space:nowrap">{v}</span>'
        rows = [["1. без поправок (SQI)", g("0,929")], ["2. лише поправка на подію", "0,917"],
                ["3. лише корекція мови", "0,952"], ["<b>4. обидві поправки (SQI-E)</b>", g("0,952")]]
        defs = (f'<p style="font-size:19px;line-height:25px;margin-bottom:6px"><b>Ефект групи</b> — на скільки оцінка маніпулятивності каналів з переліків вища, '
                f'ніж у каналів білого списку (за однакової мови). Має бути <b>великим</b>.</p>'
                f'<p style="font-size:19px;line-height:25px;margin-bottom:8px"><b>Ефект мови</b> — на скільки оцінка російськомовних каналів вища, ніж україномовних '
                f'(за однакової групи). Має бути <b>близько нуля</b>.</p>')
        inner = (hc + img(FIG / "4_index_effects_plain.png", iw, ih, left=0, top=top)
                 + box(defs + table(["Варіант рейтингу (рядок рисунка)", "AUC*"], rows, [72, 28], 16.5, hl=3)
                       + '<div style="height:6px"></div>'
                       + para("Точка — величина ефекту, відрізок — 90 % інтервал. У п'яти двомовних каналах ефект мови: 0,047 → 0,005.", 16.5, INK2),
                       iw + 30, top, XW - iw - 30))
        return slide("h5", 3, "Перевірка · блок 5: агрегація в індекс", "H5 (рейтинг відрізняє групи, а не мови) — частково",
                     pre("корекцію мови і поправку на подію, що вирівнює мовний склад подій.", "чи відрізняє підсумковий рейтинг групи джерел, а не мови?"), inner,
                     "встановлено (рядок 4 проти рядка 1): ефект мови падає з 0,131 до 0,048 — рейтинг майже перестав залежати від мови; ефект групи при цьому "
                     "не зменшується (0,215 → 0,238), а розрізнення еталонних груп зростає (AUC 0,929 → 0,952). Основний внесок дає корекція мови (рядок 3), "
                     "додатковий — поправка на подію (рядок 4), тому обидві лишаються. «Частково», бо 0,048 — ще не нуль.",
                     n, t, [], "Блок п'ятий — підсумковий рейтинг. На рисунку чотири варіанти рейтингу: без поправок, лише поправка на подію, лише корекція мови, обидві поправки. "
                     "Ліворуч — ефект групи: на скільки оцінка каналів з переліків вища, ніж у білого списку; він має бути великим. "
                     "Праворуч — ефект мови: на скільки оцінка російськомовних каналів вища, ніж україномовних; він має бути близько нуля. "
                     "З обома поправками ефект мови падає з 0,131 до 0,048, ефект групи не зменшується, AUC зростає до 0,952. "
                     "Вердикт — частково: між каналами мова ще значуща, бо майже збігається з групою; у двомовних каналах мовна частка — нуль.",
                     rt=rt, fn=fn, blk=5)
    L.append(("h5", s21))

    def goalbox(goal, model, did):
        """Шапка слайда моделі пояснень: мета блока · що за модель · що зробили."""
        return (f'<div style="border:3px solid {INK};background:{SOFT};padding:6px 16px">'
                f'<p style="font-size:23px;line-height:29px"><b>Мета:</b> {goal}</p></div>'
                f'<div style="display:flex;gap:20px;margin-top:8px">'
                f'<p style="flex:1;font-size:21px;line-height:27px;border:1px solid {INK};padding:6px 14px"><b>Модель:</b> {model}</p>'
                f'<p style="flex:1;font-size:21px;line-height:27px;background:{HL};border-left:5px solid {INK};padding:6px 14px"><b>Що зробили:</b> {did}</p></div>')

    two = lambda a, b: (f'<div style="display:flex;gap:36px;margin-top:12px"><div style="width:1060px;flex:none">{a}</div>'
                        f'<div style="flex:1">{b}</div></div>')
    gfr = lambda v: f'<span style="border:3px solid {OKC};padding:0 7px;font-weight:700;white-space:nowrap">{v}</span>'

    def s13(n, t):
        keys = ["kyslyi2025"]
        fn = ["<b>* char-F1</b> — збіг підсвічених моделлю символів з еталонною розміткою: 1 — повний збіг, 0 — жодного.",
              "<b>** техніка фрагмента</b> — її визначає M1, а не M2: в еталоні UNLP 2025 фрагменти підкреслено без назви техніки [1], "
              "тому якість цієї прив'язки окремо не вимірювалась."]
        rt, H = lay(keys, fn)
        # блок-схема: як фрагмент отримує назву техніки (M1 → M2 → M1 на реченні → вибір)
        fsteps = [("1", M["M1"], 'Детектор <span class="nx">M1</span>: техніки поста', "які з 10 технік є в пості загалом"),
                  ("2", M["M2"], 'Модель <span class="nx">M2</span>: фрагменти', "для кожного слова: маніпулятивне чи ні — без назви техніки"),
                  ("3", M["M1"], 'Детектор <span class="nx">M1</span>: речення фрагмента', "оцінює 10 технік ще раз — лише для цього речення"),
                  ("4", INK, "Фрагмент → техніка**", "найімовірніша з технік поста, якщо ≥ 0,3; інакше — без назви")]
        flow = '<div style="display:flex;align-items:stretch;margin-top:8px">'
        for k, (num, col, h, d) in enumerate(fsteps):
            flow += (f'<div style="flex:1;border:2px solid {INK};background:{HL};padding:5px 12px;display:flex;gap:10px">'
                     f'<p style="font-family:{SERIF};font-size:34px;line-height:40px;font-weight:700;flex:none;color:{col}">{num}</p>'
                     f'<p style="font-size:19px;line-height:25px"><b style="font-size:20px">{h}</b><br><span style="color:{INK2}">{d}</span></p></div>')
            if k < 3:
                flow += '<p style="flex:none;width:24px;text-align:center;font-size:26px;line-height:84px">›</p>'
        flow += '</div>'
        frag = (f'<p style="font-size:{round(20 * K)}px;line-height:{round(30 * K)}px;color:{INK};border:1px solid {LINE};padding:10px 16px">'
                f'…<span style="background:#ddd8f7">Вот такой "слон" – послал Трампа, эскалация должна продолжаться</span>… '
                f'<span style="background:#ddd8f7">Плюс сегодня Зе опять переобулся…</span></p>')
        head = (f'<div style="border:3px solid {INK};background:{SOFT};padding:6px 16px">'
                f'<p style="font-size:23px;line-height:29px"><b>Мета:</b> показати читачеві, <b>які саме слова</b> поста містять маніпулятивну техніку '
                f'і яку саме, — щоб оцінку можна було перевірити очима. На число індексу не впливає.</p></div>' + flow)
        did = (f'<p style="font-size:19px;line-height:25px;background:{HL};border-left:5px solid {INK};padding:6px 14px;margin-top:10px">'
               f'<b>Що зробили:</b> M2 — нейромережа XLM-R-large; навчили на постах UNLP 2025, де фахівці Texty.org.ua підкреслили маніпулятивні '
               f'фрагменти [1]; перевірили на закритому тесті й на мовне зміщення.</p>')
        rows = [["збіг підсвіченого з еталоном (char-F1*)", gfr("0,624"), "між 1-м (0,641) і 2-м (0,605) місцями змагання"],
                ["частка підсвіченого тексту в тій самій новині: російською / українською", "6,3 % / 3,0 %", "те саме мовне зміщення: російську версію підсвічено вдвічі більше"],
                ["те саме після донавчання на перекладах", gfr("3,0 % / 2,4 %"), "зміщення майже зникло; якість та сама — 0,619"]]
        inner = head + two(table(["Що виміряли", "Результат", "Що це означає"], rows, [40, 20, 40], 18.5),
                           para("<b>Приклад:</b> 2 фрагменти реального поста; техніка обох — навантажена лексика", 17, INK2, "margin-bottom:6px") + frag + did)
        return slide("m2", 3, "Перевірка · блок 6: пояснення — фрагменти", "Блок 6. Пояснення: M2 (фрагменти) — де в тексті техніка",
                     pre("індекс джерела — одне число.", "чи може система показати читачеві, де саме в тексті маніпуляція, на якій ґрунтується оцінка?"), inner,
                     "встановлено: модель підсвічує маніпулятивні фрагменти на рівні призерів змагання (0,624 — між 1-м і 2-м місцями) [1]. Вона мала те саме "
                     "мовне зміщення, що й детектор, і той самий засіб — донавчання на перекладах — його прибрав. Отже, мовне зміщення — властивість даних, "
                     "а не однієї моделі.",
                     n, t, keys, "Блок шостий — пояснення. Індекс — це одне число, а читачеві треба показати, на чому воно ґрунтується. "
                     "Модель M2 для кожного слова поста вирішує, маніпулятивне воно чи ні, — без назви техніки. Назву дає детектор M1: він ще раз оцінює "
                     "речення з фрагментом, і фрагмент отримує найімовірнішу з технік, знайдених у пості. Навчили на розмітці змагання; збіг з еталоном — 0,624, між першим і другим місцем. "
                     "Перевірили на мовне зміщення: у російській версії тієї самої новини модель підсвічувала вдвічі більше тексту. Після донавчання на перекладах різниця майже зникла.",
                     rt=rt, fn=fn, blk=6)
    L.append(("m2", s13))

    def s15(n, t):
        keys = ["krippendorff2004"]
        fn = ["<b>* α</b> (Кріппендорфа) — згода з міткою автора з поправкою на випадковість: 1 — повна згода, 0 — як навмання; поріг придатності 0,667 [1]."]
        rt, H = lay(keys, fn)
        head = goalbox("показати для політичного поста, <b>про кого він і з яким ставленням</b>: мішень (про кого), тон (негативний, нейтральний, позитивний), "
                       "наратив (усталений сюжет пропаганди). Політичну орієнтацію джерела не оцінюємо; на число індексу не впливає.",
                       "M4 — нейромережа XLM-R-large з трьома виходами: чи пост політичний, мішень і тон, наратив.",
                       "навчили на 1 136 постах корпусу з мітками мовної моделі Claude; якість перевірили на 100 постах, які автор розмітив сам, не бачачи міток моделі.")
        rows = [["чи пост політичний", gfr("0,812"), "0,91", "надійно: вище порога 0,667"],
                ["наратив", "0,640", "0,78", "трохи нижче порога"],
                ["мішень і тон", gfr("0,590"), "0,72", "нижче порога — лише підказка читачеві"]]
        ex = (para("<b>Приклад</b> (той самий пост «ЗеРади»):", 19, INK2, "margin-bottom:6px")
              + bullets(["Президент і ОП — негативний тон (0,817);", "США — негативний тон (0,683);", "наративів не виявлено."], 18.5, 4)
              + '<div style="height:8px"></div>'
              + para("Мовне зміщення було й тут: у російській версії тієї самої новини — більше негативу щодо Президента (+0,019); після донавчання на перекладах — +0,002.", 17.5, INK2))
        inner = head + two(table(["Що визначає модель", "Згода* моделі з автором", "Згода* розмітника з автором", "Що це означає"], rows, [27, 20, 22, 31], 18), ex)
        return slide("m4", 3, "Перевірка · блок 6: пояснення — мішень і тон", "Блок 6. Пояснення: M4 (мішень і тон) — про кого пост",
                     pre("підсвічені фрагменти з технікою.", "чи можна автоматично показати, проти кого спрямовано політичний пост, не оцінюючи орієнтації джерела?"), inner,
                     "встановлено: політичність модель визначає надійно (0,81), мішень і тон — гірше (0,59, нижче порога 0,667 [1]); вона поступається розмітникові, "
                     "на якому вчилася (0,72–0,91). Тому політичний шар показано лише як підказку до політичних постів і в індекс не включено. "
                     "Мовне зміщення прибрано тим самим донавчанням на перекладах — уже втретє.",
                     n, t, keys, "Друга модель пояснень — політичний шар. Для політичного поста вона показує, про кого він і з яким тоном, та чи є в ньому відомий наратив пропаганди. "
                     "Орієнтацію джерела ми не класифікуємо. Навчили на 1 136 постах, перевірили на ста постах, які я розмітив сам. "
                     "Політичність визначається надійно, мішень і тон — гірше, нижче порога. Тому це лише підказка читачеві, а не складова індексу.",
                     rt=rt, fn=fn, blk=6)
    L.append(("m4", s15))

    def s16(n, t):
        fn = ["<b>* точність</b> — частка правильних серед знайдених збігів; <b>повнота</b> — частка знайдених серед усіх справжніх збігів (1 — ідеал)."]
        rt, H = lay((), fn)
        head = goalbox("показати, що <b>твердження з поста вже спростували фактчекери</b> (архів 13 251 матеріалу). Це про факти, а не про подачу; на число індексу не впливає.",
                       "M5 — дві нейромережі: e5 швидко відбирає 10 найсхожіших спростувань, XLM-R-large читає пару «спростоване твердження — пост» "
                       "і вирішує, чи це те саме твердження.",
                       "навчили на 1 661 парі з мітками Claude (92 справжні збіги); порівняли з простим правилом «багато спільних слів і схожі вектори»; "
                       "окремо перевірили на 50 парах, які розмітив автор.")
        rows = [["просте правило", "0,611", "0,12", "4 з 10 знайдених — хибні; знаходить 1 збіг з 8"],
                ["<b>M5</b>", gfr("0,821"), gfr("0,25"), "8 з 10 знайдених — правильні; знаходить удвічі більше"],
                ["<b>M5</b> на парах автора", "0,957", "0,759", "на незалежній перевірці — ще краще"]]
        # схема взаємодії двох нейромереж M5 (SVG з viewBox — масштабується під ширину колонки, не розповзається)
        def _t(x, y, txt, size=18, bold=False, col=INK, anchor="middle"):
            return (f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-size="{size}" font-weight="{700 if bold else 400}" fill="{col}">{txt}</text>')
        _ar = lambda x, y1, y2: f'<line x1="{x}" y1="{y1}" x2="{x}" y2="{y2 - 2}" stroke="{INK}" stroke-width="2" marker-end="url(#m5a)"/>'
        _chip = lambda x, y, w, bg: f'<rect x="{x}" y="{y}" width="{w}" height="38" rx="19" fill="{bg}" stroke="{INK}" stroke-width="2"/>'
        _box = lambda y: f'<rect x="2" y="{y}" width="596" height="60" fill="{HL}" stroke="{INK}" stroke-width="2"/>'
        side = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 600 256" style="display:block;width:100%;height:auto;font-family:{SANS}">'
                f'<defs><marker id="m5a" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{INK}"/></marker></defs>'
                + _chip(2, 2, 200, "#ffffff") + _t(102, 27, "пост", 19, True)
                + _chip(222, 2, 376, "#ffffff") + _t(410, 27, "архів: 8 887 спростувань", 19, True)
                + _ar(102, 40, 58) + _ar(410, 40, 58)
                + _box(58) + _t(30, 100, "1", 32, True, M["M5"]) + _t(60, 82, "e5 — швидкий відбір", 19, True, anchor="start")
                + _t(60, 106, "тексти → вектори; 10 найсхожіших спростувань", anchor="start")
                + _ar(300, 118, 136)
                + _box(136) + _t(30, 178, "2", 32, True, M["M5"]) + _t(60, 160, "XLM-R-large — точна перевірка", 19, True, anchor="start")
                + _t(60, 184, "читає пару «твердження — пост»: те саме твердження?", anchor="start")
                + _ar(166, 196, 214) + _ar(474, 196, 214)
                + _chip(2, 214, 330, SOFT) + _t(18, 239, "так", 18, True, OKC, "start") + _t(52, 239, "→ посилання на спростування", anchor="start")
                + _chip(350, 214, 248, SOFT) + _t(366, 239, "ні", 18, True, NOC, "start") + _t(390, 239, "→ «збігів немає»", anchor="start")
                + '</svg>')
        inner = head + two(table(["Метод", "Точність*", "Повнота*", "Що це означає"], rows, [25, 15, 15, 45], 18.5, hl=1), side)
        return slide("m5", 3, "Перевірка · блок 6: пояснення — спростування", "Блок 6. Пояснення: M5 (спростування) — чи спростовано",
                     pre("техніки, фрагменти й мішені описують подачу.", "як показати, що саме твердження поста вже спростували фактчекери?"), inner,
                     "встановлено: модель знаходить удвічі більше збігів, ніж просте правило (повнота 0,25 проти 0,12), і помиляється рідше (точність 0,821 проти 0,611). "
                     "Повнота лишається низькою, тому збіг зі спростуванням — пояснення для читача, а не складова індексу. "
                     "Усі шість блоків пройдено — що з перевіреного лишається в індексі?",
                     n, t, [], "Третя модель пояснень шукає, чи твердження з поста вже спростували фактчекери. Працює у два кроки: швидкий пошук схожих спростувань "
                     "і точна перевірка пари. Порівняно з простим правилом знаходить удвічі більше збігів і рідше помиляється. "
                     "Але повнота низька — відсутність збігу нічого не доводить. Тому це пояснення, а не складова індексу.",
                     rt=rt, fn=fn, blk=6)
    L.append(("m5", s16))

    def s22(n, t):
        B, A = "<b>Б</b>: мова", "<b>А</b>: подія"
        rows = [[B, "<b>H3</b>", "мова «псує» оцінку детектора", "переклад на російську підвищує оцінку, на українську — знижує", "+0,096 і −0,070; природні пари +0,083", ok_],
                [B, "<b>H4</b>", "донавчання на перекладах прибирає зміщення", "зміщення меншає, якість падає не більше ніж на 0,01", "розрив 24,4 → 7,4 в. п.; якість −0,004", ok_],
                [B, "<b>H5</b>", "рейтинг відрізняє групи, а не мови", "ефект мови незначущий, ефект групи значущий", "мова 0,131 → 0,048 (у двомовних каналах 0,005); група 0,238", part_],
                [A, "<b>H1</b>", "тема «псує» рейтинг", "пости про війну оцінено значуще гірше", "−0,014 [−0,029; 0,000]: не гірше", no_],
                [A, "<b>H2</b>", "порівняння на одній події точніше", "розрізнення груп (AUC) росте", "0,929 → 0,917", no_],
                [A, "<b>H6</b>", "замовчування — ознака ненадійності", "розрізнення груп із сигналом росте", "0,952 → 0,845 з контролем мови", no_]]
        inner = table(["Ідея", "", "Гіпотеза", "Критерій (записано до експериментів)", "Результат", "Вердикт"], rows, [9, 5, 21, 26, 24, 15], 19.5, hl=[0, 1])
        return slide("verdicts", 6, "Запасний слайд · підсумок гіпотез", "Головне зміщення — мова, а не тематика",
                     "<b>Питання:</b> які гіпотези підтвердилися, які ні — і що це означає для ідей А і Б?", inner,
                     "встановлено: ідею Б підтверджено всім ланцюжком — мовне зміщення є, усувається, і рейтинг стає точнішим. Ідею А не підтверджено: "
                     "тематичного штрафу немає, а в «ефектах події» щоразу ховалася мова — у мірі тематики й у моделі подій. Це теж результат: "
                     "перевіряти на зміщення треба не лише детектор, а й допоміжні міри та моделі.",
                     n, t, [], "Запасний слайд: усі шість гіпотез однією таблицею. Ідея Б — мова — підтверджена повністю: зміщення є, усувається, рейтинг точнішає. "
                     "Ідея А — подія — не підтверджена: тематичного штрафу немає, поправка на подію сама AUC не підвищує, замовчування — артефакт. "
                     "У всіх трьох негативних результатах за подією ховалася мова.")
    L.append(("verdicts", s22))

    # ---------------- ІНДЕКС
    def s_final(n, t):
        keys = ["casella1985"]
        fn = ["<b>* надлишкова маніпулятивність</b> — оцінка поста детектором з корекцією мови мінус середня оцінка інших джерел на тій самій події "
              "(мови — з рівною вагою); E у назві SQI-E — event (подія)."]
        rt, H = lay(keys, fn)
        items = [(True, "Корекція мови", "зміщення є й усувається: розрив хибних спрацювань 24,4 → 7,4 в. п., AUC 0,929 → 0,952"),
                 (True, "Поправка на подію", "розрізнення груп сама не підвищує, але зменшує ефект мови (0,071 → 0,048) — лишається як захист бази порівняння"),
                 (False, "Сигнал замовчування", "артефакт мовного зміщення подій: з ним AUC 0,845 проти 0,952 без нього — прибрано"),
                 (True, "Давність, згладжування, інтервал", "відомий засіб проти шуму обсягу [1]; порядок каналів не змінює, дає 90 % інтервал довіри"),
                 (True, "Пояснення", "фрагменти, мішень і тон, спростування — на сторінці публікації, поза індексом")]
        lst = "".join(f'<p style="font-size:22px;line-height:28px;margin-bottom:9px;padding-left:34px;text-indent:-34px">'
                      f'<b style="color:{OKC if ok else NOC};font-size:26px">{"✓" if ok else "✗"}</b>&nbsp; <b>{h}</b> — {d}</p>'
                      for ok, h, d in items)
        ih = min(H, 478)
        iw = round(ih * 3921 / 2551)
        inner = (img(FIG / "2_post_path.png", iw, ih, left=0, top=0)
                 + box(lst + note("<b>SQI-E</b> = 100 × (1 − згладжене середнє надлишкової маніпулятивності*): 0 — найменш, 100 — найбільш надійне джерело.", 17),
                       iw + 36, 0, XW - iw - 36))
        return slide("final", 4, "Індекс · що лишилося після перевірки", "Після перевірки: індекс SQI-E і остаточний конвеєр",
                     pre("вердикти шести гіпотез.", "які складові індексу-кандидата лишаються за правилом «лишається те, що довело користь»?"), inner,
                     "встановлено: ідею Б (мова) підтверджено всім ланцюжком гіпотез, ідею А (подія) — ні. До індексу SQI-E увійшли корекція мови, поправка на подію "
                     "та згладжування з інтервалом; сигнал замовчування прибрано. Індекс краще розрізняє еталонні групи (AUC 0,929 → 0,952) і майже втричі менше залежить від мови "
                     "(0,131 → 0,048). Що він показує на реальних каналах?",
                     n, t, keys, "Підсумок перевірки: ідея Б — мова — підтверджена всім ланцюжком, ідея А — подія — ні. Що лишилося. Корекцію мови лишаємо — підтверджено. Поправку на подію лишаємо, хоча H2 не підтвердилась: розрізнення груп вона не підвищує, "
                     "але зменшує ефект мови з 0,071 до 0,048. Сигнал замовчування прибираємо. Так виходить індекс SQI-E і остаточний конвеєр: "
                     "ліворуч — шлях однієї публікації через нейромережі.", rt=rt, fn=fn)
    L.append(("final", s_final))

    def s_chan(n, t):
        fn = ["<b>* τ Кендалла</b> — узгодженість двох рейтингів: 1 — порядок каналів однаковий. <b>Інтервал</b> — 90 % межі, у яких лежить оцінка "
              "з урахуванням обсягу даних каналу."]
        rt, H = lay((), fn)
        ih = H
        iw = round(ih * 3606 / 2535)
        inner = (img(FIG / "4_channels_sqi_e.png", iw, ih, left=0, top=0)
                 + box(table(["Факт (27 каналів: 14 — білий список ІМІ, 6 — переліки, 7 — без мітки)", "Число"],
                             [["медіана SQI-E: білий список ІМІ / без мітки / переліки СБУ/РНБО", "<b>86,3 / 75,6 / 37,4</b>"],
                              ["три найнижчі місця рейтингу", "усі — канали переліків (22,9–31,0)"],
                              ["дванадцять найвищих місць", "усі — білий список ІМІ (82,3–89,2)"],
                              ["пари «канал ІМІ — канал переліків», у яких канал ІМІ вищий", "<b>80 з 84</b> (AUC 0,952)"],
                              ["порядок каналів проти рейтингу без поправок", "τ Кендалла* 0,926 — поправки рейтинг не перевертають"],
                              ["інші детектори й параметри згладжування", "AUC 0,941–0,952 — висновок той самий"],
                              ["винятки (4 пари з 84)", "textyorgua (ІМІ; 31,7; лише 67 постів) — цитує пропаганду для розбору; "
                                                        "nabludatels (переліки; 79,8)"]], [52, 48], 17.5, hl=[0, 3]),
                       iw + 40, 0, XW - iw - 40))
        return slide("channels", 4, "Індекс · рейтинг каналів", "SQI-E розділяє канали переліків і білого списку",
                     pre("остаточний індекс SQI-E.", "як він розставляє 27 каналів корпусу і чи узгоджується це з незалежними еталонами?"), inner,
                     "встановлено: SQI-E відтворює поділ на еталонні групи, яких не бачив ні під час навчання, ні під час побудови: у 80 з 84 пар канал білого списку "
                     "має вищий індекс, ніж канал переліків (медіани 86,3 проти 37,4). Виняток textyorgua показує межу методу: цитування пропаганди для розбору "
                     "детектор сприймає як власну подачу. "
                     "Індекс є — лишається довести його до робочої системи.",
                     n, t, [], "Рейтинг 27 каналів з інтервалами. Три найнижчі місця — канали з переліків, дванадцять найвищих — білий список. Медіана індексу: білий список 86, переліки 37. У 80 з 84 пар канал білого списку вищий за канал переліків. "
                     "Поправки не перевертають рейтинг, вони прибирають штраф за мову. Виняток — канал Texty: він цитує пропаганду для розбору, "
                     "і детектор сприймає це як власну подачу. Це чесна межа методу.", rt=rt, fn=fn)
    L.append(("channels", s_chan))

    # ---------------- ЗАСТОСУНОК
    def s24(n, t):
        keys = ["fastapi", "blazor"]
        fn = ["<b>* bf16</b> — зберігання ваг моделі 16-бітовими числами замість 32-бітових: удвічі менше пам'яті майже без зміни рішень; "
              "8-бітове стиснення економніше, але змінює рішення детектора."]
        rt, H = lay(keys, fn)
        ih = H
        iw = round(ih * 3921 / 2149)
        inner = (img(FIG / "3_offline_online.png", iw, ih, left=0, top=0)
                 + box(table(["Показник", "Значення"], [["обробка поста на відеокарті", "≈ 0,35 с"],
                                                        ["сервер без відеокарти, bf16*: збіг рішень", "<b>99,3 %</b>"],
                                                        ["сервер без відеокарти, bf16*: час", "1,81 с на текст"],
                                                        ["8-бітове стиснення: збіг рішень", "36,5 % — відкинуто"]], [66, 34], 19.5)
                       + '<div style="height:10px"></div>'
                       + bullets(["збір Telegram кожні 5 хв, сайтів і спростувань — кожні 30 хв;", "сервіс моделей — FastAPI [1]; застосунок — .NET 10, Blazor [2];",
                                  "у конвеєрі лише власні навчені моделі, без LLM."], 20, 8), iw + 36, 0, XW - iw - 36))
        return slide("system", 5, "Застосунок · архітектура", "Дві частини: офлайн-навчання і живий конвеєр",
                     pre("перевірений індекс і навчені моделі.", "як вони працюють на потоці нових публікацій і чи потрібна для цього відеокарта?"), inner,
                     "встановлено: моделі навчаються офлайн, а живий конвеєр застосовує їх до нових постів кожні 5 хвилин. Сервер без відеокарти відтворює рішення "
                     "GPU-версії в 99,3 % випадків за 1,81 с на текст, тож систему можна розгорнути дешево. Як результати бачить користувач — у застосунку.",
                     n, t, keys, "Система має дві частини: офлайн-навчання і живий конвеєр. Збір кожні п'ять хвилин, обробка поста — третина секунди на відеокарті. "
                     "Для сервера без відеокарти перевірено стиснення: вісім біт ламає рішення, шістнадцять — відтворює їх у 99,3 % випадків.", rt=rt, fn=fn)
    L.append(("system", s24))

    def s25(n, t):
        rows = [["1–2 · " + sq("M1"), "оцінка поста <b>0,848</b>: навантажена лексика 0,848; страх, невизначеність, сумнів 0,302"],
                ["3 · " + sq("M3"), "30 постів 16 каналів; інші джерела: російською — у середньому 0,261, українською — 0,085"],
                ["4 · поправка на подію", "база з рівною вагою мов 0,173 → надлишкова маніпулятивність поста <b>+0,673</b>"],
                ["5 · індекс джерела", "<b>SQI-E 43,9</b> [42,3; 45,5] за 900 постами; без поправок — 42,8"],
                ["6 · " + sq("M2"), "2 фрагменти з навантаженою лексикою"],
                ["6 · " + sq("M4"), "негативний тон щодо Президента й ОП (0,817) і США (0,683); наративів не виявлено"],
                ["6 · " + sq("M5"), "збігів зі спростуваннями немає"]]
        rt, H = lay((), ())
        inner = (para("Пост каналу «ЗеРада» (переліки СБУ/РНБО), 23.09.2026, російською: про відмову припинити удари по НПЗ РФ.", 19.5, INK2, "margin-bottom:10px")
                 + table(["Блок конвеєра", "Що видає"], rows, [24, 76], 20.5, hl=[2, 3]))
        return slide("example", 6, "Запасний слайд · наскрізний приклад", "Що видає кожен блок для одного реального поста",
                     "<b>Питання:</b> що видає кожен блок для однієї публікації і як із цього складається оцінка джерела?", inner,
                     "пост маніпулятивніший за інші джерела на тій самій новині на 0,673 — це його надлишкова маніпулятивність; з таких надлишків складається "
                     "SQI-E джерела: 43,9 зі 100, інтервал вузький, бо постів 900. Без рівної ваги мов база складалася б переважно з російськомовних постів (0,261), "
                     "і надлишок був би меншим. Так це виглядає в застосунку.",
                     n, t, [], "Наскрізний приклад — один реальний пост. Детектор: 0,848, навантажена лексика. Подія: 30 постів 16 каналів. "
                     "База порівняння 0,173, надлишок поста 0,673. Джерело: 43,9 зі 100. Далі пояснення: два фрагменти, мішені з негативним тоном, спростувань немає.",
                     rt=rt, blk=(1, 2, 3, 4, 5, 6))
    L.append(("example", s25))

    def s26(n, t):
        def shot(path, left, cap):
            return (img(path, 820, 432, left=left, top=0)
                    + f'<div style="position:absolute;left:{left}px;top:0;width:820px;height:432px;border:1px solid {LINE}"></div>'
                    + f'<p style="position:absolute;left:{left}px;top:440px;width:820px;text-align:center;font-size:21px;'
                      f'line-height:28px;color:{INK2};font-style:italic">{cap}</p>')
        inner = (shot(IMGD / "scr_news_crop.png", 0, "а) сторінка поста каналу «ЗеРада»: висновок, рівень ознак, підсвітка, мішені")
                 + shot(IMGD / "scr_sources_crop.png", 876, "б) рейтинг джерел: індекс, еталонна група, роль у поширенні"))
        return slide("screens", 5, "Застосунок · інтерфейс", "Застосунок пояснює оцінку, а не лише ставить бал",
                     pre("живий конвеєр, що обробляє нові публікації.", "у якому вигляді їх бачать читач і аналітик?"), inner,
                     "на сторінці поста видно виходи всіх моделей: техніки, 2 підсвічені фрагменти, мішені з тоном, оцінка джерела з інтервалом. "
                     "Рішення лишається за людиною — застосунок пояснює, а не виносить вердикт «правда / неправда». "
                     "Лишається перевірити, чи переноситься метод з Telegram на онлайн-видання.",
                     n, t, [], "Знімки робочого застосунку: сторінка поста і рейтинг джерел.")
    L.append(("screens", s26))

    def s_sites(n, t):
        fn = ["<b>* micro-F1</b> — F1 за всіма рішеннями «техніка є / немає» разом. <b>M1′</b> — детектор, донавчений на 1 000 абзаців статей "
              "(правило розмітки: технікою є лише власна маніпуляція автора, а не цитата). <b>p</b> — ймовірність отримати такий результат випадково."]
        rt, H = lay((), fn)
        nx = lambda x: f'<span class="nx">{x}</span>'
        rows = [["1. Чи придатний детектор постів для статей без змін?", "оцінено ним 198 абзаців статей з мітками",
                 "хибні спрацювання 26,6 %; micro-F1* 0,164", "без адаптації детектор непридатний: журналістський текст із цитатами він відносить до маніпулятивного"],
                ["2. Чи усуває це донавчання на статтях?", f"детектор донавчено на 1 000 абзаців статей — модель {nx('M1′')}*",
                 "хибні спрацювання <b>3,3 %</b>; micro-F1* <b>0,368</b>", "донавчання усуває хибні спрацювання й значуще підвищує якість (докладно — наступний слайд)"],
                ["3. Чи придатна модель статей для постів?", f"{nx('M1′')} перевірено на контрольних постах Telegram",
                 "micro-F1* −0,062 за допуску 0,05", f"зниження перевищує допуск: для постів збережено {nx('M1')}, {nx('M1′')} застосовано лише до статей"],
                ["4. Чи розрізняє індекс сайтів еталонні групи?", "обчислено індекс 22 сайтів (84 456 статей): 2 санкційні проти 17 з білого списку ІМІ",
                 "AUC 0,794; p* = 0,117", "напрям розрізнення правильний, але статистично не значущий: санкційних сайтів лише два"]]
        appr = note("<b>Апробація:</b> живий режим (збір і повна обробка власними моделями); розгортання на сервері без відеокарти; тези доповіді на "
                    "XV Міжнародній науково-практичній конференції «Проблеми інформатики та комп'ютерної техніки» (ПІКТ-2026, Чернівці, 12–15.11.2026).", 19)
        inner = table(["Питання", "Що зроблено", "Результат", "Трактування"], rows, [23, 25, 19, 33], 18) + '<div style="height:12px"></div>' + appr
        return slide("sites", 5, "Застосунок · перенесення й апробація", "Перенесення на онлайн-видання й апробація",
                     pre("систему для Telegram-каналів.", "чи працює той самий конвеєр на статтях онлайн-видань і де систему апробовано?"), inner,
                     "встановлено: перенесення «як є» не працює — детектор постів хибно тривожить на 26,6 % нейтральних абзаців; окрема модель статей знижує це до 3,3 %. "
                     "Індекс сайтів розрізняє групи (AUC 0,794), але за двох санкційних сайтів це не значуще. Отже, метод переноситься на новий жанр "
                     "за умови донавчання детектора; як його донавчено і що отримано — далі.",
                     n, t, [], "Перенесення на сайти. Детектор постів на статтях хибно тривожить у чверті випадків, тому зроблено окрему модель статей — три відсотки. "
                     "Індекс сайтів розрізняє санкційні й білий список з AUC 0,794, але санкційних сайтів лише два — це орієнтир. "
                     "Систему апробовано в живому режимі, на сервері без відеокарти й на конференції ПІКТ-2026.", rt=rt, fn=fn)
    L.append(("sites", s_sites))

    def s_art(n, t):
        fn = ["<b>* micro-F1</b> — F1 за всіма рішеннями «техніка є / немає» разом; <b>macro-F1</b> — середнє F1 за 10 техніками. "
              "<b>** різниця</b> «після − до» з 95 % інтервалом (бутстреп); значуща, якщо інтервал не містить нуля.",
              "<b>*** правило рішення</b> (записано до підрахунку): модель приймається, якщо на статтях якість зростає або хибних спрацювань менше на 10 в. п., "
              "на постах micro-F1 падає не більше ніж на 0,05, на тесті UNLP — не більше ніж на 0,01."]
        rt, H = lay((), fn)
        nx = lambda x: f'<span class="nx">{x}</span>'
        head = (f'<div style="border:3px solid {INK};background:{SOFT};padding:6px 16px">'
                f'<p style="font-size:21px;line-height:27px"><b>Мета:</b> отримати детектор, придатний для статей онлайн-видань. '
                f'<b>Модель:</b> {nx("M1′")} — та сама Gemma 2-2B + LoRA (ранг 16, 3 епохи, 5 фолдів), другий адаптер на тій самій основі. '
                f'<b>Що зроблено:</b> до навчальних даних {nx("M1")} (3 822 пости UNLP 2025 і їх переклади) додано 1 000 абзаців статей з мітками Claude '
                f'за правилом «технікою є лише власна маніпуляція автора, а не цитата» (з технікою — 57 абзаців, 5,7 %); перевірено на 198 відкладених абзацах, '
                f'100 контрольних постах і закритому тесті UNLP 2025.</p></div><div style="height:10px"></div>')
        rows = [["статті: хибні спрацювання на нейтральних абзацах", "26,6 %", gfr("3,3 %"), "−23,3 в. п.", "журналістський стиль більше не відноситься до маніпулятивного"],
                ["статті: частка абзаців з технікою (в еталоні 7,1 %)", "29,3 %", "6,6 %", "—", "частка виявленого відповідає еталонній розмітці"],
                ["статті: micro-F1* технік", "0,164", gfr("0,368"), "+0,204 [0,049; 0,352]", "якість на статтях зросла значуще"],
                ["закритий тест UNLP 2025: macro-F1*", "0,464", "0,484", "+0,020 [0,008; 0,031]", "якість на еталоні постів не втрачено — зросла значуще"],
                ["контрольні пости Telegram: micro-F1*", "0,420", "0,358", "−0,062 [−0,125; 0,005]", "зниження перевищує допуск 0,05*** — для постів модель не прийнято"],
                ["мовний розрив хибних спрацювань ru − uk (UNLP)", "7,4 в. п.", "9,7 в. п.", "+2,3 в. п.", f"мовне зміщення дещо зросло — ще одна підстава лишити для постів {nx('M1')}"]]
        inner = head + table(["Що виміряно", f"До: {nx('M1')}", f"Після: {nx('M1′')}", "Різниця**", "Трактування"], rows, [29, 9, 10, 17, 35], 16.5)
        return slide("art", 5, "Застосунок · донавчання детектора на статтях", "Модель статей M1′: донавчання на 1 000 абзаців",
                     pre("детектор постів, непридатний для статей без змін.", "як донавчити детектор для статей і чи не втрачає він при цьому якість?"), inner,
                     "встановлено: донавчання на 1 000 абзаців статей знижує частку хибних спрацювань з 26,6 до 3,3 % і значуще підвищує якість на статтях "
                     "(micro-F1 0,164 → 0,368) без втрати якості на еталоні UNLP 2025 (macro-F1 0,484). На постах якість знижується понад допуск, "
                     "а мовний розрив зростає, тому модель застосовано лише до статей: нею переоцінено всі 84 456 статей.",
                     n, t, [], "Як донавчено детектор для статей. Основа та сама — Gemma з LoRA; до навчальних даних додано тисячу абзаців статей, розмічених за правилом: "
                     "технікою є лише власна маніпуляція автора, а не цитата. Хибні спрацювання на статтях упали з 27 до 3 відсотків, якість зросла більш ніж удвічі, "
                     "на еталоні змагання якість не втрачено. На постах модель трохи гірша за допуск, тому для постів лишається основний детектор, а ця модель — лише для статей.",
                     rt=rt, fn=fn)
    L.append(("art", s_art))

    # ---------------- ВИСНОВКИ
    def s27(n, t):
        keys = ["kaushik2020", "nogara2025"]
        fn = ["<b>* вперше</b> — у межах переглянутих робіт (ACL Anthology, arXiv, станом на 09.11.2026; слайд 6)."]
        rt, H = lay(keys, fn)
        rows = [["Вперше*", "запропоновано метод SQI-E оцінки надійності джерела: корекція мови детектора, поправка на подію з рівною вагою мов, агрегація з 90 % інтервалом (AUC 0,929 → 0,952, ефект мови 0,131 → 0,048)"],
                ["Вперше*", "застосовано тест перекладу до детекторів маніпуляцій українською й російською: зміщення підтверджено двома перекладачами, природними парами й у трьох архітектурах"],
                ["Дістало подальший розвиток", "донавчання на перекладах [1]: мовне зміщення зменшено без значущої втрати якості у трьох моделях — техніки, фрагменти, мішень і тон"],
                ["Удосконалено", "протокол перевірки автоматичних оцінювачів медіа: хибні спрацювання за мовою, тест перекладу [2], природні пари, незалежна міра тематики — без нової розмітки"],
                ["Практичне значення", "робоча система «ПРИЗМА» для фактчекерів і медіааналітиків: живий конвеєр на власних моделях, працює на сервері без відеокарти"],
                ["Межі застосування", "україно- й російськомовні Telegram-канали й сайти 2026 р.; мова майже збігається з групою каналів; розмітка мовною моделлю з одним перевіряльником; детектор не відрізняє цитату від власної подачі"]]
        inner = table(["", "Зміст"], rows, [17, 83], 19, hl=[0, 1])
        return slide("novelty", 6, "Висновки · новизна і практичне значення", "Наукова новизна, практичне значення і межі застосування",
                     pre("перевірений метод і робочу систему.", "що з цього нове порівняно з наявними підходами (слайд 6) і де межі цих тверджень?"), inner,
                     "окремі складові відомі [1; 2]; нове — їх поєднання на рівні джерела, тест мовного зміщення для детекторів маніпуляцій двома мовами "
                     "і доказ, що корекція детектора змінює рейтинг джерел. Висновки встановлено для двомовного українського сегмента 2026 р.; "
                     "для інших мов і платформ їх перевіряють тим самим протоколом без нової розмітки.",
                     n, t, keys, "Наукова новизна: вперше запропоновано метод SQI-E і застосовано тест перекладу до детекторів маніпуляцій українською й російською; "
                     "дістало подальший розвиток донавчання на перекладах; удосконалено протокол перевірки оцінювачів медіа. Практичне значення — робоча система. "
                     "Межі: один двомовний сегмент і період, мова майже збігається з групою каналів.", rt=rt, fn=fn)
    L.append(("novelty", s27))

    def s28(n, t):
        rows = [["мова майже збігається з групою каналів", "регресія з обома ефектами; розклад у двомовних каналах", "ефект групи оцінено переважно між мовами"],
                ["переклад NLLB і в навчанні, і в тесті", "перевірка перекладачем M2M-100 і природними парами", "залишкове зміщення: природні пари +0,030"],
                ["розмітка мовною моделлю", "сліпа перевірка автора, згода за кожним полем", "один перевіряльник"],
                ["21 канал з еталоном, 2 санкційні сайти", "бутстреп за каналами, перестановочні тести", "широкі інтервали ефектів"],
                ["детектор не відрізняє цитату від власної подачі; жанр і довжина тексту", "окрема модель статей, правило «лише власна маніпуляція»", "аналітичні канали оцінено занижено"],
                ["один корпус і період (2026 р.)", "перенесення на 22 сайти", "інші мови й платформи не перевірено"]]
        inner = table(["Обмеження", "Що зроблено", "Що лишається"], rows, [38, 34, 28], 22)
        return slide("limits", 6, "Запасний слайд · обмеження", "Межі висновків: шість обмежень",
                     "<b>Питання:</b> для яких умов висновки доведено, а де вони лишаються припущенням?", inner,
                     "висновки встановлено для україно- й російськомовного Telegram і новинних сайтів 2026 р. Для інших мов і платформ вони є передбаченням, "
                     "яке перевіряється тим самим протоколом без нової розмітки. Головне невирішене — розділити ефекти мови й групи на більшій кількості двомовних джерел.",
                     n, t, [], "Запасний слайд. Обмеження: збіг мови з групою, один перекладач у навчанні, розмітка мовною моделлю, малі групи, цитування, один період.")
    L.append(("limits", s28))

    def s29(n, t):
        rows = [["1", "<b>Проаналізовано</b> методи оцінювання джерел; визначено три чинники, що спотворюють рейтинг (обсяг, мова, подія), і сформульовано шість гіпотез із критеріями, записаними до експериментів."],
                ["2", "<b>Зібрано</b> корпус: 28 Telegram-каналів (≈ 95 тис. постів), 22 онлайн-видання (84 456 статей), 13 251 матеріал фактчекерів; навчальні мітки отримано під сліпою перевіркою автора."],
                ["3", "<b>Навчено</b> нейромережеві моделі: детектор технік — macro-F1 0,464 (рівень 3-го місця UNLP 2025), модель фрагментів — char-F1 0,619 (рівень 2-го місця); моделі мішеней і спростувань — для пояснення."],
                ["4", "<b>Розроблено</b> індекс надійності джерела SQI-E: корекція мови детектора, поправка на подію, згладжування з 90 % інтервалом."],
                ["5", "<b>Експериментально встановлено</b>: рейтинг зміщує мова, а не тематика подій — три мовні гіпотези підтверджено (третю частково), три гіпотези про подію — ні; з поправками AUC 0,929 → 0,952, ефект мови 0,131 → 0,048."],
                ["6", "<b>Реалізовано</b> систему «ПРИЗМА»: обробка нових публікацій кожні 5 хв; сервер без відеокарти відтворює 99,3 % рішень; метод перенесено на статті онлайн-видань."]]
        inner = table(["№", "Висновок (за задачами, слайд 5)"], rows, [5, 95], 20.5)
        return slide("concl", 6, "Висновки", "Висновки",
                     pre("результати, новизну й межі.", "чи виконано шість задач і чи досягнуто мету на обох рівнях — публікації й джерела?"), inner,
                     "мету досягнуто на обох рівнях: у публікації система показує техніки та їх місце в тексті на рівні 2–3-го місця UNLP 2025, а оцінка джерела SQI-E "
                     "майже не залежить від мови публікацій (ефект мови 0,131 → 0,048 при зростанні AUC до 0,952).",
                     n, t, [], "Висновки: усі шість задач виконано. Мету досягнуто на обох рівнях — публікації і джерела. "
                     "Головний змістовий висновок: рейтинг у двомовному просторі зміщує мова, а не тематика, і це зміщення можна виміряти й прибрати.")
    L.append(("concl", s29))

    def thanks(n, t):
        return plain("thanks", f'''
<h1 style="position:absolute;left:{X0}px;top:400px;width:{XW}px;text-align:center;font-family:{SERIF};font-size:84px;line-height:100px;font-weight:700;color:{INK}">Дякую за увагу</h1>
<div style="position:absolute;left:760px;top:530px;width:400px;height:2px;background:{INK}"></div>
<p style="position:absolute;left:{X0}px;top:570px;width:{XW}px;text-align:center;font-size:30px;line-height:40px;color:{INK2}">Томка Юрій Ярославович · керівник Фриз Михайло Євгенович</p>
<p style="position:absolute;left:{X0}px;top:620px;width:{XW}px;text-align:center;font-size:26px;line-height:36px;color:{MUTE}">Система «ПРИЗМА» · ТНТУ ім. І. Пулюя · 2026</p>''',
                     n, t, "Дякую за увагу. Готовий відповісти на запитання.")
    L.append(("thanks", thanks))

    # ---------------- ЗАПАСНІ СЛАЙДИ (після «Дякую за увагу», для відповідей на запитання)
    def s23(n, t):
        rows = [["Qwen3-14B як розмітник", "згода з автором: політичність 0,38, мішень і тон 0,55, наратив −0,62", "мітки ставила Claude під сліпою перевіркою автора"],
                ["Ансамбль трьох детекторів", "+0,007 macro-F1, не значуще", "у системі одна модель Gemma"],
                ["Gemma 2-27B (1-ше місце UNLP 2025)", "не вміщується в 12 ГБ відеопам'яті", "Gemma 2-2B + LoRA, рівень 3-го місця"],
                ["Модель статей M1′ для постів", "погіршила пости на 0,062 micro-F1 (допуск 0,05)", "M1′ лише для статей"],
                ["8-бітове стиснення для сервера", "збіг рішень лише 36,5 %", "формат bf16: збіг 99,3 %"],
                ["Сигнал замовчування в індексі", "після контролю мови AUC 0,845 проти 0,952 без нього", "не включено в індекс"]]
        inner = table(["Що пробували", "Чому відкинуто", "Що натомість"], rows, [28, 40, 32], 19)
        return slide("rejected", 6, "Запасний слайд · відкинуті рішення", "Що не спрацювало — і що обрано натомість",
                     "<b>Питання:</b> які рішення не пройшли перевірку і за якими правилами їх відкинуто?", inner,
                     "шість рішень відкинуто за правилами, зафіксованими до вимірювань, а не «на око». "
                     "Кожне відкидання дало обґрунтовану альтернативу, яка й працює в системі.",
                     n, t, [], "Запасний слайд: шість рішень, відкинутих за заздалегідь заданими правилами.")
    L.append(("rejected", s23))

    def s17(n, t):
        rows = [[sq("M1"), "3 822 пости + 3 822 переклади", "5 × 3 епохи, LoRA, Платт", "≈ 40 хв на фолд", "macro-F1 0,464", "TF-IDF 0,402; XLM-R 0,439"],
                ["M1′", "1 000 абзаців статей", "5 × 3 епохи", "н/д", "хибні спрацювання на статтях 3,3 %", "M1: 26,6 %"],
                [sq("M2"), "розмітка UNLP + переклади", "5 × 3 епохи, поріг 0,35", "н/д", "char-F1 0,619", "2-ге місце UNLP 0,605"],
                [sq("M3"), "76 020 постів", "без навчання; поріг 0,92", "—", "7 542 багатоджерельні події", "—"],
                [sq("M4"), "1 136 постів + переклади", "5 фолдів, ансамбль", "40 хв", "α з автором 0,59–0,81", "—"],
                [sq("M5"), "1 661 пара", "5 × 4 епохи", "162,9 хв", "точність 0,821, повнота 0,25", "правило: 0,611 і 0,12"]]
        inner = (table(["Модель", "Дані", "Навчання", "Час", "Результат", "Базова лінія"], rows, [18, 19, 18, 10, 19, 16], 17)
                 + '<div style="height:12px"></div>'
                 + note("<b>Протокол для всіх моделей:</b> 5 фолдів; пороги, калібрування й кількість епох — лише за прогнозами поза фолдом; закритий тест — один раз; "
                        "кожен запуск має назву, зерно 2026 і звіт метрик; відеокарта RTX 5070, 12 ГБ.", 17))
        return slide("training", 6, "Запасний слайд · навчання моделей", "Навчання моделей: дані, протокол, результат",
                     "<b>Питання:</b> як навчали кожну модель і з чим порівнювали результат?", inner,
                     "п'ять нейромереж навчено на одній відеокарті за єдиним протоколом, що виключає підгонку під тест; модель подій M3 навчання не потребує. "
                     "Моделі з базовою лінією її перевершили; для M1′ і M2 час навчання у звітах не зафіксовано.",
                     n, t, [], "Запасний слайд: зведена таблиця навчання — дані, налаштування, час і результат проти базової лінії.")
    L.append(("training", s17))

    ORDER = ["cover", "problem", "rating", "bias", "goal", "gap", "hyp", "idx", "stages", "corpus", "datasets", "choice",
             "m1", "h3", "h4", "m3", "h1", "h26", "h5", "m2", "m4", "m5", "final", "channels",
             "system", "screens", "sites", "art", "novelty", "concl", "thanks", "verdicts", "example", "limits", "rejected", "training"]
    assert sorted(x[0] for x in L) == sorted(ORDER), set(x[0] for x in L) ^ set(ORDER)
    L.sort(key=lambda x: ORDER.index(x[0]))
    total = len(L)
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.html"):
        f.unlink()
    order, titles = [], []
    for k, (sid, fn) in enumerate(L, 1):
        html = fn(k, total)
        html = expand_hyp(html)
        # нерозривні пробіли в числах і перед одиницями (поза описами джерел, де вони не шкодять)
        html = re.sub(r"(?<=\d) (?=\d{3}\b)", "&nbsp;", html)
        html = re.sub(r"(?<=\d) (?=(%|хв|в\. п\.|тис\.|млн|млрд|ГБ|постів|статей|каналів))", "&nbsp;", html)
        (OUT / f"{k:02d}_{sid}.html").write_text(html, encoding="utf-8")
        order.append(f"{k:02d}_{sid}")
        m = re.search(r"<h2[^>]*>(.*?)</h2>", html, re.S)
        titles.append(re.sub(r"<[^>]+>|&nbsp;", " ", m.group(1)).strip() if m else {"cover": "Титульний слайд", "thanks": "Дякую за увагу"}[sid])
    (HERE / "deck.json").write_text(json.dumps({"title": "ПРИЗМА — захист кваліфікаційної роботи", "order": order},
                                               ensure_ascii=False, indent=1), encoding="utf-8")
    # перелік слайдів для п. 5 бланка завдання — генерується з заголовків, щоб не розходився з презентацією
    main = titles[:ORDER.index("thanks") + 1]
    (HERE / "slides_list.md").write_text(
        "# Перелік слайдів (для п. 5 бланка завдання «Перелік графічного матеріалу»)\n\n"
        "Генерується `build_deck.py` із заголовків слайдів; запасні слайди (після «Дякую за увагу») у перелік не входять.\n\n"
        + " ".join(f"{i} {x}." for i, x in enumerate(main, 1)) + "\n\n"
        + "\n".join(f"{i}. {x}" for i, x in enumerate(main, 1)) + "\n\n## Запасні слайди\n\n"
        + "\n".join(f"{i}. {x}" for i, x in enumerate(titles[len(main):], len(main) + 1)) + "\n", encoding="utf-8")
    print("слайдів:", total)


if __name__ == "__main__":
    build()

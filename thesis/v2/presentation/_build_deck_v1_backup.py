"""Презентація до захисту (записка v2): генератор 30 слайдів 1920×1080 з однієї сітки.

Вимоги — thesis/notes/07_v2_vymohy_z_prezentatsii.md (бриф ФАКТУМ + рішення автора 09.11.2026): біло-чорні тони,
кольорові лише рисунки; на кожному слайді — смуга з 8 кроків, рядок розділу, заголовок-твердження, блок «Головне:»,
джерела з номерами, «N / усього», нотатки доповідача; математика — декларативно. Числа — з записки v2 (звірені зі звітами).
Запуск: python build_deck.py → slides/*.html; далі render_check.py (перевірка й PNG), export_pptx.py, export_html.py.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FIG = ROOT / "thesis" / "figures" / "v2" / "slides"
SHOT = ROOT / "thesis" / "figures" / "v2" / "ch3"
OUT = HERE / "slides"

INK, INK2, MUTE, LINE, SOFT = "#111111", "#3f3f3f", "#767676", "#cfcfcf", "#f2f2f2"
SERIF = "Georgia, 'Times New Roman', serif"
SANS = "Calibri, Arial, sans-serif"
STEPS = ["Проблема", "Задум", "Дані", "Моделі", "Індекс", "Результати", "Застосунок", "Висновки"]
M = {"M1": "#2a78d6", "M2": "#6250d6", "M3": "#1a9e6e", "M4": "#e0662e", "M5": "#c8364a"}
X0, XW = 112, 1696                      # ліве поле і ширина робочої зони
K = 1.22                                # масштаб кегля тіла слайда (заповнення простору)


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;") if "<" not in s else s


def nav(step):
    cells = []
    for k, name in enumerate(STEPS):
        if k == step:
            st = f"background:{INK};color:#ffffff;font-weight:700"
        elif k < step:
            st = f"background:#e4e4e4;color:{INK2}"
        else:
            st = f"background:#ffffff;color:{MUTE};border:1px solid {LINE}"
        cells.append(f'<p style="flex:1;font-size:21px;line-height:36px;height:38px;text-align:center;{st}">{name}</p>')
    return (f'<div style="position:absolute;left:{X0}px;top:34px;width:{XW}px;height:38px;display:flex;gap:6px">'
            + "".join(cells) + "</div>")


def header(section, title):
    return (f'<p style="position:absolute;left:{X0}px;top:100px;width:{XW}px;font-size:22px;letter-spacing:2px;'
            f'text-transform:uppercase;color:{MUTE};font-weight:700">{section}</p>'
            f'<h2 style="position:absolute;left:{X0}px;top:132px;width:{XW}px;font-family:{SERIF};font-size:50px;'
            f'font-weight:700;line-height:62px;color:{INK};white-space:nowrap">{title}</h2>'
            f'<div style="position:absolute;left:{X0}px;top:206px;width:{XW}px;height:2px;background:{INK}"></div>')


def key(text, top=872):
    return (f'<div style="position:absolute;left:{X0}px;top:{top}px;width:{XW}px;height:{1000 - 28 - top}px;'
            f'background:{SOFT};border-left:8px solid {INK};display:flex;align-items:center">'
            f'<p style="font-size:26px;line-height:34px;color:{INK};padding:0 28px">'
            f'<b>Головне:</b> {text}</p></div>')


def footer(n, total, sources=()):
    src = "; ".join(f"[{i}] {s}" for i, s in enumerate(sources, 1))
    return (f'<p style="position:absolute;left:{X0}px;top:990px;width:1480px;font-size:17px;line-height:22px;'
            f'color:{MUTE}">{src}</p>'
            f'<p style="position:absolute;left:{X0 + XW - 160}px;top:1000px;width:160px;text-align:right;font-size:20px;'
            f'color:{MUTE}">{n} / {total}</p>')


def body(html, top=232, height=620, left=X0, width=XW):
    return (f'<div style="position:absolute;left:{left}px;top:{top}px;width:{width}px;height:{height}px">'
            f'{html}</div>')


def img(path, w, h, left=0, top=0):
    return (f'<img src="{Path(path).as_uri()}" style="position:absolute;left:{left}px;top:{top}px;width:{w}px;'
            f'height:{h}px;object-fit:contain">')


def para(text, size=26, color=INK, lh=1.3, extra=""):
    size = round(size * K)
    return f'<p style="font-size:{size}px;line-height:{round(size * lh)}px;color:{color};{extra}">{text}</p>'


def bullets(items, size=26, gap=14):
    size = round(size * K)
    return (f'<div style="display:flex;flex-direction:column;gap:{gap}px">'
            + "".join(f'<p style="font-size:{size}px;line-height:{round(size * 1.3)}px;color:{INK};padding-left:26px;'
                      f'text-indent:-26px">–&nbsp;&nbsp;{t}</p>' for t in items) + "</div>")


def table(head, rows, widths, size=23, hl=None):
    size = round(size * K)
    th = "".join(f'<th style="width:{w}%;font-size:{size}px;line-height:{round(size * 1.25)}px;padding:12px 14px;'
                 f'text-align:left;background:{INK};color:#ffffff;font-weight:700">{h}</th>' for h, w in zip(head, widths))
    trs = []
    for k, r in enumerate(rows):
        bg = "#e9eef6" if hl is not None and k in (hl if isinstance(hl, (list, tuple, set)) else [hl]) else (
            SOFT if k % 2 else "#ffffff")
        tds = "".join(f'<td style="font-size:{size}px;line-height:{round(size * 1.25)}px;padding:11px 14px;'
                      f'border-bottom:1px solid {LINE};background:{bg};color:{INK}">{c}</td>' for c in r)
        trs.append(f"<tr>{tds}</tr>")
    return f'<table style="width:100%;border-collapse:collapse"><tr>{th}</tr>{"".join(trs)}</table>'


def card(value, label, w, h=190, left=0, top=0):
    return (f'<div style="position:absolute;left:{left}px;top:{top}px;width:{w}px;height:{h}px;border:2px solid {INK};'
            f'padding:18px 22px;display:flex;flex-direction:column;justify-content:center;gap:8px">'
            f'<p style="font-family:{SERIF};font-size:54px;line-height:60px;font-weight:700;color:{INK}">{value}</p>'
            f'<p style="font-size:{round(23 * K)}px;line-height:{round(29 * K)}px;color:{INK2}">{label}</p></div>')


def chain(active):
    """Міні-ланцюжок моделей: поточна — кольорова, решта — контур."""
    parts = [f'<p style="font-size:22px;line-height:34px;color:{MUTE}">Публікація&nbsp;→</p>']
    names = {"M1": "техніки", "M2": "фрагменти", "M3": "події", "M4": "політичний шар", "M5": "спростування"}
    for k, n in names.items():
        if k == active:
            parts.append(f'<p style="font-size:22px;line-height:34px;padding:0 12px;background:{M[k]};color:#ffffff;'
                         f'font-weight:700">{k} · {n}</p>')
        else:
            parts.append(f'<p style="font-size:22px;line-height:34px;padding:0 12px;border:1px solid {LINE};'
                         f'color:{MUTE}">{k} · {n}</p>')
    parts.append(f'<p style="font-size:22px;line-height:34px;color:{MUTE}">→&nbsp;SQI-E</p>')
    return (f'<div style="position:absolute;left:0;top:0;width:{XW}px;height:36px;display:flex;gap:10px;'
            f'align-items:center">' + "".join(parts) + "</div>")


def legend_box(text, size=22):
    size = round(size * K)
    return (f'<p style="font-size:{size}px;line-height:{round(size * 1.35)}px;color:{INK2};background:{SOFT};'
            f'padding:10px 16px">{text}</p>')


def slide(sid, step, section, title, inner, keytext, n, total, sources=(), notes="", keytop=872):
    html = [f'<section id="{sid}" style="background:#FFFFFF;color:{INK};font-family:{SANS};position:relative;'
            f'width:1920px;height:1080px;overflow:hidden">']
    if step is not None:
        html.append(nav(step))
    html.append(header(section, title))
    html.append(inner)
    if keytext:
        html.append(key(keytext, keytop))
    html.append(footer(n, total, sources))
    html.append(f"<aside>{notes}</aside></section>")
    return "\n".join(html)


# ================================================================== зміст
S = []


def add(*a, **k):
    S.append((a, k))


# 1 — титул (окрема верстка)
def cover(n, total):
    return f'''<section id="cover" style="background:#FFFFFF;color:{INK};font-family:{SANS};position:relative;width:1920px;height:1080px;overflow:hidden">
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
<p style="position:absolute;left:{X0}px;top:960px;width:{XW}px;text-align:center;font-size:24px;color:{MUTE}">Тернопіль — 2026</p>
<p style="position:absolute;left:{X0 + XW - 160}px;top:1000px;width:160px;text-align:right;font-size:20px;color:{MUTE}">{n} / {total}</p>
<aside>Шановні члени комісії! Тема роботи — розроблення гібридного нейромережевого конвеєра для оцінювання надійності новинних джерел за ознаками маніпуляцій. Система має назву «ПРИЗМА», а головний результат — індекс SQI-E, тобто оцінка надійності джерела з поправкою на подію та мову.</aside>
</section>'''


def thanks(n, total):
    return f'''<section id="thanks" style="background:#FFFFFF;color:{INK};font-family:{SANS};position:relative;width:1920px;height:1080px;overflow:hidden">
<h1 style="position:absolute;left:{X0}px;top:400px;width:{XW}px;text-align:center;font-family:{SERIF};font-size:84px;line-height:100px;font-weight:700;color:{INK}">Дякую за увагу</h1>
<div style="position:absolute;left:760px;top:530px;width:400px;height:2px;background:{INK}"></div>
<p style="position:absolute;left:{X0}px;top:570px;width:{XW}px;text-align:center;font-size:30px;line-height:40px;color:{INK2}">Томка Юрій Ярославович · керівник Фриз Михайло Євгенович</p>
<p style="position:absolute;left:{X0}px;top:620px;width:{XW}px;text-align:center;font-size:26px;line-height:36px;color:{MUTE}">Система «ПРИЗМА» · ТНТУ ім. І. Пулюя · 2026</p>
<p style="position:absolute;left:{X0 + XW - 160}px;top:1000px;width:160px;text-align:right;font-size:20px;color:{MUTE}">{n} / {total}</p>
<aside>Дякую за увагу. Готовий відповісти на запитання.</aside>
</section>'''


def build():
    L = []   # (id, функція(n, total) -> html)

    L.append(("cover", cover))

    def s_aktual(n, t):
        cw = (XW - 3 * 32) // 4
        inner = body(
            card("505", "інцидентів FIMI, ≈ 38 000 каналів поширення (2024) [1]", cw, left=0)
            + card("52 %", "опитаних регулярно читають канали Telegram [2]", cw, left=cw + 32)
            + card("72 %", "мешканців великих міст отримують новини з Telegram [3]", cw, left=2 * (cw + 32))
            + card("120 979", "публічних каналів Telegram у відкритому наборі [4]", cw, left=3 * (cw + 32))
            + f'<div style="position:absolute;left:0;top:216px;width:{XW}px">'
            + bullets(["ручний моніторинг фактчекерів дає глибокий вердикт щодо окремого матеріалу, але не покриває потоку;",
                       "автоматичні детектори маніпулятивних технік досягли придатної якості на рівні тексту (UNLP 2025: macro-F1 0,494) [5];",
                       "оцінка <b>джерела</b> як середнє оцінок його публікацій змішує поведінку джерела з тематикою подій і мовою;",
                       "у двомовному просторі мова корелює з типом джерела — рейтинг може систематично занижувати одну мовну спільноту."], 26)
            + "</div>")
        return slide("aktual", 0, "Розділ 1 · актуальність", "Потік маніпуляцій більший, ніж може перевірити людина", inner,
                     "автоматизація потрібна не замість фактчекера, а для пріоритизації потоку й порівняльної оцінки джерел; "
                     "така оцінка має бути не лише точною, а й неупередженою щодо мови та тематики.", n, t,
                     ["EEAS, 2025 — 3-й звіт про FIMI", "«Рейтинг», 2025", "Internews, 2025", "La Morgia et al., 2025 — набір каналів",
                      "Kyslyi et al., 2025 — UNLP 2025"],
                     "Масштаб проблеми: сотні операцій впливу і десятки тисяч каналів, при цьому Telegram — головне джерело новин. Ручна перевірка не встигає. Детектори окремих текстів уже працюють добре, але коли з них роблять рейтинг джерела, туди потрапляють тематика й мова.")
    L.append(("aktual", s_aktual))

    def s_mix(n, t):
        inner = body(img(FIG / "1_rating_mixture.png", 1040, 430, left=0, top=10)
                     + f'<div style="position:absolute;left:1060px;top:0;width:636px">'
                     + para("Чому сирий рейтинг зміщений:", 26, extra="font-weight:700;margin-bottom:12px")
                     + bullets(["<b>подія:</b> про обстріли пишуть емоційніше, ніж про погоду — джерело «важких» новин виглядає гірше;",
                                "<b>мова:</b> у навчальних даних UNLP 2025 маніпулятивні 61,9 % українськомовних і 75,5 % російськомовних постів [1] — детектор засвоює мову як ознаку;",
                                "<b>обсяг:</b> у малого джерела оцінка випадкова."], 25, 12)
                     + "</div>"
                     + f'<div style="position:absolute;left:0;top:480px;width:1040px">'
                     + legend_box("<b>Позначення:</b> «детектор» — нейромережа, що оцінює ймовірність маніпулятивних технік у тексті; "
                                  "«сирий рейтинг» — середнє цих оцінок за всіма публікаціями джерела.") + "</div>")
        return slide("mix", 0, "Розділ 1 · проблема", "Сирий рейтинг джерела змішує поведінку з подією і мовою", inner,
                     "згладжування прибирає лише шум обсягу; склад подій і мова переходять у рейтинг без змін — їх треба усувати окремо.",
                     n, t, ["Kyslyi et al., 2025 — частки міток за мовами, табл. 1"],
                     "Сирий рейтинг — це сума чотирьох складових. Нас цікавить лише поведінка джерела. Склад подій, мова і випадковий шум — завади. Мова особливо небезпечна: у навчальних даних російськомовних маніпулятивних текстів більше, і детектор вчиться вважати саму мову ознакою маніпуляції.")
    L.append(("mix", s_mix))

    def s_meta(n, t):
        left = (para("<b>Мета</b> — розробити гібридний нейромережевий конвеєр і метод оцінювання надійності новинних джерел, "
                     "у якому поведінку джерела відокремлено від складу подій, мови публікацій та обсягу даних.", 26)
                + '<div style="height:18px"></div>'
                + para("<b>Об'єкт</b> — процес автоматизованого виявлення маніпулятивного впливу в новинах і оцінювання надійності джерел.", 25)
                + '<div style="height:12px"></div>'
                + para("<b>Предмет</b> — методи й нейромережеві моделі виявлення маніпулятивних технік та агрегації оцінок до рівня джерела з поправкою на подію й мову.", 25)
                + '<div style="height:18px"></div>'
                + legend_box("<b>SQI-E</b> (Source Quality Index — Event- and Language-Adjusted) — індекс якості джерела 0–100 "
                             "з поправкою на подію та мову; <b>SQI</b> — той самий індекс без поправок."))
        rows = [["1", "Проаналізувати проблему й методи, сформулювати вимоги", "1"],
                ["2", "Побудувати модель оцінки джерела й метод SQI-E, обґрунтувати датасети й моделі", "2"],
                ["3", "Розробити тест мовного ярлика детектора і спосіб корекції", "2, 3"],
                ["4", "Зібрати корпус, розмітити, навчити моделі M1–M5", "3"],
                ["5", "Реалізувати систему з живим режимом", "3"],
                ["6", "Перевірити гіпотези H1–H6 і апробувати систему", "3"]]
        inner = body(f'<div style="position:absolute;left:0;top:0;width:760px">{left}</div>'
                     f'<div style="position:absolute;left:820px;top:0;width:876px">'
                     + table(["№", "Задача", "Розділ"], rows, [7, 78, 15], 23) + "</div>")
        return slide("meta", 0, "Вступ · мета, об'єкт, предмет, задачі", "Мета — оцінка джерела без зміщень за подією і мовою", inner,
                     "шість задач ведуть від аналізу проблеми через математичну модель і навчання моделей до перевірки гіпотез і робочої системи.",
                     n, t, [], "Мета роботи — отримати оцінку джерела, яка відображає саме його поведінку. Для цього поставлено шість задач; праворуч видно, у якому розділі розв'язано кожну. SQI-E — індекс якості джерела з поправкою на подію та мову.")
    L.append(("meta", s_meta))

    def s_hyp(n, t):
        rows = [["H1", "Сирий рейтинг штрафує джерела з «важкою» тематикою", "від'ємний зв'язок, інтервал без 0", "бутстреп [1], [2]"],
                ["H2", "Сама поправка на подію покращує розрізнення груп", "приріст AUC > 0", "AUC [3]"],
                ["H3", "Детектор має мовний ярлик", "зсув під перекладом ≠ 0, протилежні знаки для uk→ru і ru→uk", "контрфактичні пари [4]"],
                ["H4", "Донавчання на перекладах зменшує ярлик без втрати якості", "ярлик ↓; macro-F1 падає ≤ 0,01", "межа неменшовартісності [5]"],
                ["H5", "Після поправок ефект мови зникає, ефект групи лишається", "інтервал мови містить 0; група > 0", "бутстреп за каналами [1]"],
                ["H6", "Вибірковість висвітлення — додатковий сигнал", "приріст AUC > 0", "AUC [3]"]]
        inner = body(table(["Код", "Гіпотеза", "Критерій підтвердження", "Обґрунтування"], rows, [7, 41, 32, 20], 22)
                     + f'<div style="margin-top:26px;width:{XW}px">'
                     + legend_box("<b>Позначення:</b> <b>AUC</b> — імовірність, що джерело з білого списку ІМІ отримає вищу оцінку, ніж канал з переліків СБУ/РНБО "
                                  "(0,5 — вгадування, 1 — ідеально); <b>інтервал</b> — 90 % довірчий інтервал бутстрепу; <b>macro-F1</b> — якість виявлення технік з рівною вагою класів.")
                     + "</div>")
        return slide("hyp", 0, "Розділ 1 · гіпотези", "Шість гіпотез із критеріями, зафіксованими до експериментів", inner,
                     "кожен критерій має джерело обґрунтування й перевіряється інтервалом, а не точковим значенням; критерії H2–H6 записано до експериментів (13.10.2026).",
                     n, t, ["Efron, Tibshirani, 1993", "Dror et al., 2018", "Hosmer, Lemeshow, 2013", "Kaushik et al., 2020", "Piaggio et al., 2012"],
                     "Гіпотези сформульовано заздалегідь, а критерії обґрунтовано джерелами: бутстреп-інтервали, шкала AUC, межа неменшовартісності для H4. Допуск 0,01 менший за розрив між 2-м і 3-м місцями UNLP 2025.")
    L.append(("hyp", s_hyp))

    def s_gap(n, t):
        inner = body(img(FIG / "1_positioning.png", 1020, 470, left=0, top=0)
                     + f'<div style="position:absolute;left:1060px;top:0;width:636px">'
                     + para("Наукова прогалина: не знайдено", 26, extra="font-weight:700;margin-bottom:12px")
                     + bullets(["<b>П1</b> — агрегації оцінок детектора до рівня джерела з контролем подій і мови та інтервалами;",
                                "<b>П2</b> — перевірки детекторів маніпуляцій на мовну інваріантність тестом перекладу й природними парами;",
                                "<b>П3</b> — доказу, що усунення мовного ярлика змінює рейтинг джерел."], 25, 12) + "</div>")
        return slide("gap", 0, "Розділ 1 · аналіз публікацій", "Контроль події й мови на рівні джерела ніхто не поєднав", inner,
                     "роботи рівня публікації не стикаються зі складом подій, а роботи рівня джерела не контролюють ні подію, ні мову — ця робота закриває обидва виміри.",
                     n, t, ["Kaushik et al., 2020", "Mor-Lan et al., 2025", "Baly et al., 2018, 2020", "Yang, Menczer, 2025"],
                     "Порівняння робіт за вимогами до вимірювання показує прогалину: контроль події й мови на рівні джерела одночасно не виконано в жодній роботі.")
    L.append(("gap", s_gap))

    def s_path(n, t):
        inner = body(img(FIG / "2_post_path.png", 1150, 620, left=0, top=0)
                     + f'<div style="position:absolute;left:1200px;top:10px;width:496px">'
                     + bullets(["<b>M1</b> — визначає 10 технік маніпуляції;",
                                "<b>M3</b> — знаходить подію й інші джерела на ній;",
                                "поправка на подію і агрегація дають <b>SQI-E</b>;",
                                "<b>M2, M4, M5</b> і модуль фото пояснюють користувачу, <i>чому</i> пост маніпулятивний."], 25, 14)
                     + "</div>")
        return slide("path", 1, "Розділ 2 · концепція", "Кожна публікація проходить п'ять нейромереж", inner,
                     "в оцінку джерела входять лише M1 і M3; решта моделей дає пояснення на сторінці новини і не впливає на рейтинг — це спрощує перевірку методу.",
                     n, t, [], "Шлях однієї публікації. Ліворуч — те, що впливає на оцінку джерела: детектор технік M1 і модель подій M3. Праворуч — пояснення для користувача: фрагменти, мішені й тон, спростування, повтори фото.")
    L.append(("path", s_path))

    def s_stages(n, t):
        steps = [("1", "Аналіз і постановка", "методи 2019–2026, вимоги, гіпотези"),
                 ("2", "Модель SQI-E", "засоби проти зміщень за обсягом, подією, мовою"),
                 ("3", "Корпус і розмітка", "28 каналів, 22 сайти; мітки Claude + перевірка автора"),
                 ("4", "Навчання M1–M5", "5 фолдів, базові лінії, калібрування"),
                 ("5", "Перевірка H1–H6", "тест перекладу, природні пари, AUC"),
                 ("6", "Система й апробація", "живий конвеєр, сервер на CPU, ПІКТ-2026")]
        w = (XW - 5 * 24) // 6
        cards = ""
        for k, (num, a, b) in enumerate(steps):
            x = k * (w + 24)
            cards += (f'<div style="position:absolute;left:{x}px;top:40px;width:{w}px;height:300px;border:2px solid {INK};'
                      f'padding:20px;background:{"#ffffff" if k % 2 else SOFT}">'
                      f'<p style="font-family:{SERIF};font-size:56px;line-height:64px;font-weight:700;color:{INK}">{num}</p>'
                      f'<p style="font-size:26px;line-height:32px;font-weight:700;color:{INK};margin-top:10px">{a}</p>'
                      f'<p style="font-size:22px;line-height:28px;color:{INK2};margin-top:10px">{b}</p></div>')
            if k < 5:
                cards += (f'<p style="position:absolute;left:{x + w}px;top:166px;width:24px;text-align:center;font-size:30px;'
                          f'color:{INK}">›</p>')
        cards += (f'<div style="position:absolute;left:0;top:390px;width:{XW}px">'
                  + table(["Розділ записки", "Що містить"], [["1 Аналітичний", "проблема, методи, прогалина, гіпотези (етап 1)"],
                                                           ["2 Теоретичний", "модель SQI-E, датасети, вибір моделей, протокол (етап 2)"],
                                                           ["3 Практичний", "навчання, перевірка гіпотез, система (етапи 3–6)"]], [24, 76], 23)
                  + "</div>")
        return slide("stages", 1, "Розділ 2 · етапи роботи", "Робота пройшла шість етапів — від аналізу до системи", body(cards),
                     "кожен етап має перевірюваний результат: гіпотези з критеріями, формула індексу, корпус, навчені моделі, вердикти, робоча система.",
                     n, t, [], "Етапи роботи: аналіз і постановка задачі, математична модель, збір корпусу і розмітка, навчання моделей, перевірка гіпотез і нарешті система з апробацією.")
    L.append(("stages", s_stages))

    def s_choice(n, t):
        sq = lambda k: f'<span style="color:{M[k]};font-weight:700">■</span> {k}'
        rows = [[sq("M1") + " техніки", "Gemma 2-2B + LoRA", "класифікатор, 2,6 млрд", "TF-IDF, XLM-R-large, Gemma 2-27B", "клас лідерів UNLP; 27B не вміщується в 12 ГБ"],
                [sq("M2") + " фрагменти", "XLM-R-large", "токенний класифікатор, 550 млн", "генеративна LLM", "розмітка послідовності, поріг за даними"],
                [sq("M3") + " події", "multilingual-e5-base", "бі-енкодер, 278 млн", "HDBSCAN, BERTopic", "спільний простір мов, потокова обробка"],
                [sq("M4") + " політичний шар", "XLM-R-large", "багатозадачний класифікатор", "окремі моделі, LLM", "спільне подання полів, менше пам'яті"],
                [sq("M5") + " спростування", "e5 + XLM-R-large", "бі-енкодер + крос-енкодер", "косинусна схожість, правило", "швидкий пошук + точна перевірка пари"],
                ["Оцінка джерела", "SQI-E", "статистична модель", "середнє, нейромережа на мітках", "інтервал і контроль зміщень"]]
        inner = body(table(["Модель", "Мережа", "Тип і розмір", "З чим порівнювали", "Чому обрано"], rows, [17, 18, 21, 21, 23], 18.5)
                     + f'<div style="margin-top:26px;width:{XW}px">'
                     + legend_box("<b>Позначення:</b> <b>класифікатор</b> — ймовірності класів для всього тексту; <b>токенний</b> — для кожного слова; "
                                  "<b>бі-енкодер</b> — текст → вектор для швидкого пошуку; <b>крос-енкодер</b> — читає пару текстів разом; "
                                  "<b>LoRA</b> — донавчання малими адаптерами замість усіх ваг.", 18.5) + "</div>")
        return slide("choice", 1, "Розділ 2 · вибір моделей", "Під кожну підзадачу — свій тип нейромережі", inner,
                     "моделі обрано за типом задачі, порівнянням з альтернативами й обмеженням однієї GPU на 12 ГБ; LLM використано лише для розмітки, а не в конвеєрі.",
                     n, t, [], "Для кожної задачі обрано свій тип мережі. Наприклад, для технік — Gemma 2-2B з LoRA: це клас переможців змагання UNLP, а модель-переможець на 27 млрд параметрів не вміщується в нашу відеокарту.")
    L.append(("choice", s_choice))

    def s_data(n, t):
        cw = (XW - 3 * 32) // 4
        inner = body(card("28", "каналів Telegram: 15 білий список ІМІ, 6 переліки СБУ/РНБО, 7 без мітки", cw, 190, 0)
                     + card("≈ 95 тис.", "постів (76 008 — для індексу), 51 897 фото", cw, 190, cw + 32)
                     + card("84 456", "статей 22 онлайн-видань", cw, 190, 2 * (cw + 32))
                     + card("13 251", "матеріалів фактчекерів і 8 887 мовних версій", cw, 190, 3 * (cw + 32))
                     + f'<div style="position:absolute;left:0;top:236px;width:{XW}px">'
                     + bullets(["збір — бібліотека Telethon з публічних каналів, 02–10.2026; сайти — RSS і карти сайтів, ≤ 20 статей на день;",
                                "фото — перцептивні хеші PDQ і розпізнавання тексту EasyOCR;",
                                "еталони ІМІ та СБУ/РНБО <b>не входять</b> ні в навчання, ні в побудову індексу — лише в перевірку;",
                                "головна загроза дизайну: канали з переліків майже повністю російськомовні — тому ефекти групи й мови розділяються окремо."], 25, 12)
                     + "</div>")
        return slide("data", 2, "Розділ 3 · корпус", "Корпус охоплює Telegram, сайти й архів фактчекерів", inner,
                     "три власні корпуси й зовнішній еталон UNLP 2025 дають і навчальні дані для моделей, і незалежну перевірку індексу.",
                     n, t, [], "Зібрано 28 каналів Telegram, майже 95 тисяч постів, понад 51 тисячу фото, 84 тисячі статей 22 сайтів і архів фактчекерів. Еталонні групи не використовуються в навчанні — лише для перевірки.")
    L.append(("data", s_data))

    def s_sets(n, t):
        rows = [["UNLP 2025", "9 557 постів (навч. 3 822; тест 3 824)", "техніки, фрагменти (Texty.org.ua)", "M1, M2"],
                ["Переклади UNLP", "навчальні пости іншою мовою", "мітки оригіналу (NLLB-200)", "M1, M2, M4"],
                ["Політичні пости", "1 136", "Claude; α з автором 0,91 / 0,72 / 0,78", "M4"],
                ["Абзаци статей", "1 000 + 200", "Claude; κ з автором 0,52 → 1,0", "M1′"],
                ["Спростування", "1 661 пара (92 збіги)", "Claude; α з автором 0,72", "M5"]]
        inner = body(table(["Датасет", "Обсяг", "Мітки", "Модель"], rows, [20, 30, 36, 14], 23)
                     + f'<div style="margin-top:26px;width:{XW}px">'
                     + bullets(["людей-розмітників не було: мітки створювала мовна модель Claude за кодовою книгою (модель, версія, дата, промпт зафіксовані);",
                                "автор виконував <b>сліпу перевірку</b> вибірки; поріг придатності α ≥ 0,667 [1];",
                                "локальна Qwen3-14B як розмітник відкинута: α з автором 0,38 / 0,55 / −0,62."], 24, 10)
                     + legend_box("<b>Позначення:</b> <b>α Кріппендорфа</b>, <b>κ Коена</b> — згода двох розмітників з поправкою на випадковість (1 — повна згода).", 21)
                     + "</div>")
        return slide("sets", 2, "Розділ 3 · датасети й розмітка", "Мітки — від мовної моделі під сліпою перевіркою автора", inner,
                     "кожен датасет обрано під свою модель; там, де готових міток не було, розмітка мовною моделлю пройшла перевірку згоди з автором.",
                     n, t, ["Krippendorff, 2004"], "Основний еталон технік — UNLP 2025. Для нових задач мітки створювала мовна модель Claude, а я сліпо перевіряв вибірку. Локальну модель Qwen відкинуто через низьку згоду.")
    L.append(("sets", s_sets))

    def s_m1(n, t):
        inner = body(chain("M1")
                     + f'<div style="position:absolute;left:0;top:60px;width:640px">'
                     + para("<b>Навчання:</b> Gemma 2-2B + LoRA (ранг 16), 3 822 пости UNLP, 5 фолдів × 3 епохи, "
                            "швидкість 1·10⁻⁴; пороги й калібрування Платта — за прогнозами поза фолдом.", 24)
                     + '<div style="height:14px"></div>'
                     + table(["Модель", "macro-F1"], [["TF-IDF + LR (база)", "0,402"], ["XLM-R-large", "0,439"],
                                                      ["Gemma 2-2B + LoRA", "<b>0,468</b>"], ["+ переклади (основна)", "0,464"]], [70, 30], 23, hl=2)
                     + '<div style="height:14px"></div>'
                     + legend_box("<b>macro-F1</b> — середня за 10 техніками F1 (баланс точності й повноти) з рівною вагою рідкісних технік.", 21)
                     + "</div>"
                     + img(FIG / "4_leaderboard_ours.png", 1000, 540, left=696, top=60))
        return slide("m1", 3, "Розділ 3 · модель M1", "M1: рівень 3-го місця UNLP 2025 на одній відеокарті", inner,
                     "Gemma 2-2B з LoRA досягає 0,468 [0,455; 0,481] — між 2-м і 3-м місцем змагання — і випереджає базові лінії; переможцю потрібна модель у 13 разів більша.",
                     n, t, ["Kyslyi et al., 2025 — таблиця лідерів"], "Детектор технік M1. Порівнювали три класи моделей: TF-IDF, XLM-R і Gemma з LoRA. Кожен крок складності окупився. Ансамбль додає лише 0,007 і незначуще, тому в системі одна модель.")
    L.append(("m1", s_m1))

    def s_m2(n, t):
        frag = (f'<p style="font-size:24px;line-height:36px;color:{INK};border:1px solid {LINE};padding:16px 20px">'
                f'…<span style="background:#ddd8f7;border-bottom:3px solid {M["M2"]}">Вот такой "слон" – послал Трампа, эскалация должна продолжаться</span>… '
                f'<span style="background:#ddd8f7;border-bottom:3px solid {M["M2"]}">Плюс сегодня Зе опять переобулся…</span></p>')
        inner = body(chain("M2")
                     + f'<div style="position:absolute;left:0;top:60px;width:820px">'
                     + para("<b>Навчання:</b> XLM-R-large, мітка «маніпулятивний / ні» для кожного токена; 5 фолдів × 3 епохи, "
                            "швидкість 2·10⁻⁵, поріг 0,35 — за прогнозами поза фолдом.", 24)
                     + '<div style="height:16px"></div>'
                     + table(["Показник", "Значення"], [["char-F1 на тесті Private", "<b>0,624</b>"], ["2-ге місце UNLP 2025", "0,605"],
                                                        ["1-ше місце UNLP 2025", "0,641"], ["з донавчанням на перекладах", "0,619"]], [65, 35], 23, hl=0)
                     + "</div>"
                     + f'<div style="position:absolute;left:880px;top:60px;width:816px">'
                     + para("Приклад: фрагменти, підсвічені M2 у реальному пості (навантажена лексика)", 22, INK2, extra="margin-bottom:10px")
                     + frag + '<div style="height:16px"></div>'
                     + legend_box("<b>char-F1</b> — збіг підсвічених моделлю символів з еталонною розміткою (0–1).", 21) + "</div>")
        return slide("m2", 3, "Розділ 3 · модель M2", "M2 підсвічує фрагменти на рівні 2-го місця змагання", inner,
                     "користувач бачить не лише оцінку, а й місце маніпуляції в тексті; якість 0,624 вища за 2-ге місце UNLP 2025 (0,605).",
                     n, t, ["Kyslyi et al., 2025"], "Модель фрагментів M2 позначає конкретні слова з технікою. Якість — 0,624, вище за друге місце змагання. Праворуч реальний приклад.")
    L.append(("m2", s_m2))

    def s_m3(n, t):
        inner = body(chain("M3")
                     + f'<div style="position:absolute;left:0;top:60px;width:820px">'
                     + para("<b>Як працює:</b> multilingual-e5-base перетворює пост на вектор у спільному для мов просторі; "
                            "пост приєднується до події, якщо схожість із нею ≥ 0,92 у вікні 48 год. Навчання не потрібне.", 24)
                     + '<div style="height:16px"></div>'
                     + table(["Результат", "Значення"], [["подій", "37 560"], ["багатоджерельних подій", "7 542"],
                                                         ["постів у багатоджерельних подіях", "57,6 %"]], [65, 35], 23)
                     + "</div>"
                     + f'<div style="position:absolute;left:880px;top:60px;width:816px">'
                     + para("Приклад події: 30 постів 16 каналів", 25, extra="font-weight:700;margin-bottom:10px")
                     + table(["Інші джерела події", "Постів", "Середня оцінка"], [["російською", "16", "0,261"], ["українською", "11", "0,085"],
                                                                               ["база з рівною вагою мов", "—", "<b>0,173</b>"]], [50, 20, 30], 23, hl=2)
                     + '<div style="height:12px"></div>'
                     + para("Без балансування база порівняння була б «російськомовною» і занижувала надлишок поста.", 22, INK2)
                     + "</div>")
        return slide("m3", 3, "Розділ 3 · модель M3", "M3 групує пости різних каналів у події", inner,
                     "подія — основа поправки: пост порівнюється з іншими джерелами на тій самій новині, а мови в базі порівняння мають рівну вагу.",
                     n, t, [], "Модель подій M3 об'єднує пости різних каналів про ту саму новину. Приклад показує, навіщо мовне балансування: російськомовні пости події мають середню оцінку втричі вищу за українськомовні.")
    L.append(("m3", s_m3))

    def s_m4(n, t):
        inner = body(chain("M4")
                     + f'<div style="position:absolute;left:0;top:60px;width:820px">'
                     + para("<b>Навчання:</b> XLM-R-large з багатозадачною головою, 1 136 постів з мітками Claude + переклади, "
                            "5 фолдів (до 8 епох), ансамбль фолдів; ≈ 40 хв.", 24)
                     + '<div style="height:16px"></div>'
                     + table(["Поле", "α M4 з автором", "α Claude з автором"], [["політичність", "0,812", "0,91"], ["наратив", "0,640", "0,78"],
                                                                             ["мішень і тон", "0,590", "0,72"]], [40, 30, 30], 23)
                     + "</div>"
                     + f'<div style="position:absolute;left:880px;top:60px;width:816px">'
                     + bullets(["визначає, чи пост політичний (поріг 0,7; AUC 0,943), про кого він і з яким тоном, які наративи використано;",
                                "<b>не класифікує політичну орієнтацію</b> — лише спостережувані ознаки тексту;",
                                "мовний ярлик (у російській версії новини — негативніше до Президента) донавчання на перекладах прибрало: +0,019 → 0,000."], 24, 12)
                     + "</div>")
        return slide("m4", 3, "Розділ 3 · модель M4", "M4 визначає мішень, тон і наратив політичних постів", inner,
                     "політичний шар — надбудова для пояснень; його згода з автором близька до згоди самого розмітника, а мовне зміщення усунуто тим самим прийомом.",
                     n, t, [], "Політичний шар M4 працює лише для політичних постів: мішень, тон, наратив. Згода з автором — 0,59–0,81.")
    L.append(("m4", s_m4))

    def s_m5(n, t):
        inner = body(chain("M5")
                     + f'<div style="position:absolute;left:0;top:60px;width:820px">'
                     + para("<b>Навчання:</b> e5 знаходить 10 кандидатів серед спростувань, крос-енкодер XLM-R-large перевіряє пару; "
                            "1 661 пара, 5 фолдів × 4 епохи, 162,9 хв.", 24)
                     + '<div style="height:16px"></div>'
                     + table(["Метод", "Точність", "Повнота"], [["правило «лексика + e5»", "0,611", "0,12"], ["<b>M5</b>", "<b>0,821</b>", "<b>0,25</b>"],
                                                               ["M5, сліпа перевірка автора", "0,957", "0,759"]], [52, 24, 24], 23, hl=1)
                     + "</div>"
                     + f'<div style="position:absolute;left:880px;top:60px;width:816px">'
                     + bullets(["векторна схожість знаходить тему, але не те саме твердження: PR-AUC e5 лише 0,042, моделі — 0,369;",
                                "у корпусі знайдено 234 збіги публікацій зі спростуваннями фактчекерів;",
                                "позицію «повторює / спростовує» визначає словник маркерів."], 24, 12)
                     + legend_box("<b>Точність</b> — частка правильних серед знайдених; <b>повнота</b> — частка знайдених серед правильних; <b>PR-AUC</b> — площа під кривою «точність – повнота».", 21)
                     + "</div>")
        return slide("m5", 3, "Розділ 3 · модель M5", "M5 удвічі підвищує повноту пошуку спростувань", inner,
                     "крос-енкодер знаходить удвічі більше збігів, ніж правило, і з вищою точністю; кандидатів дешево відбирає бі-енкодер.",
                     n, t, [], "Модель збігів зі спростуваннями M5: бі-енкодер швидко знаходить кандидатів, крос-енкодер точно перевіряє пару.")
    L.append(("m5", s_m5))

    def s_train(n, t):
        sq = lambda k: f'<span style="color:{M[k]};font-weight:700">■</span> {k}'
        rows = [[sq("M1"), "3 822 пости UNLP + переклади", "5 × 3 епохи, LoRA, Платт", "≈ 40 хв/фолд", "macro-F1 0,464", "TF-IDF 0,402"],
                ["M1′", "1 000 абзаців статей", "5 × 3 епохи", "—", "FPR статей 3,3 %", "M1: 26,6 %"],
                [sq("M2"), "розмітка символів UNLP + переклади", "5 × 3 епохи, поріг 0,35", "—", "char-F1 0,619", "2-ге місце 0,605"],
                [sq("M3"), "76 020 постів", "без навчання, поріг 0,92", "—", "7 542 багатоджерельні події", "—"],
                [sq("M4"), "1 136 постів + переклади", "5 фолдів, ансамбль", "40 хв", "α 0,59–0,81", "Qwen3 α 0,38"],
                [sq("M5"), "1 661 пара", "5 × 4 епохи", "162,9 хв", "точність 0,821, повнота 0,25", "правило 0,611 / 0,12"]]
        inner = body(table(["Модель", "Дані", "Навчання", "Час", "Результат", "Базова лінія"], rows, [10, 24, 20, 12, 18, 16], 22)
                     + f'<div style="margin-top:26px;width:{XW}px">'
                     + legend_box("<b>Протокол для всіх моделей:</b> 5 фолдів; пороги, калібрування й кількість епох — лише за прогнозами поза фолдом; "
                                  "закритий тест — один раз; кожен запуск має назву, зерно 2026 і звіт метрик. GPU — RTX 5070, 12 ГБ.") + "</div>")
        return slide("trainsum", 3, "Розділ 3 · навчання", "Кожна модель перевершила свою базову лінію", inner,
                     "єдиний протокол навчання виключає підгонку під тест; усі шість моделей навчено на одній відеокарті 12 ГБ.",
                     n, t, [], "Зведена таблиця навчання: дані, налаштування, час і результат проти базової лінії для кожної моделі.")
    L.append(("trainsum", s_train))

    def s_sqie(n, t):
        steps = [("1", "Поправка на подію", "оцінка поста мінус середнє інших джерел на тій самій події; мови в базі — з рівною вагою"),
                 ("2", "Корекція ярлика", "детектор донавчено на перекладах кожного навчального тексту, тож мова перестає бути ознакою"),
                 ("3", "Агрегація", "зважене середнє з урахуванням давності (30 діб) і обсягу; 90 % інтервал невизначеності")]
        w = (XW - 2 * 40) // 3
        cards = ""
        for k, (num, a, b) in enumerate(steps):
            cards += (f'<div style="position:absolute;left:{k * (w + 40)}px;top:0;width:{w}px;height:300px;border:2px solid {INK};padding:24px">'
                      f'<p style="font-family:{SERIF};font-size:56px;line-height:62px;font-weight:700">{num}</p>'
                      f'<p style="font-size:28px;line-height:34px;font-weight:700;margin-top:8px">{a}</p>'
                      f'<p style="font-size:24px;line-height:31px;color:{INK2};margin-top:10px">{b}</p></div>')
        cards += (f'<div style="position:absolute;left:0;top:340px;width:{XW}px;border:2px solid {INK};background:{SOFT};padding:22px 28px">'
                  f'<p style="font-family:{SERIF};font-size:36px;line-height:46px;text-align:center">SQI-E = 100 × (1 − згладжений середній '
                  f'<i>надлишковий</i> сигнал джерела)</p>'
                  f'<p style="font-size:23px;line-height:30px;text-align:center;color:{INK2};margin-top:8px">'
                  f'0 — найменш надійне, 100 — найбільш надійне; інтервал показує, наскільки оцінці можна довіряти</p></div>')
        return slide("sqie", 4, "Розділ 2 · індекс SQI-E", "SQI-E прибирає з рейтингу подію, мову і шум обсягу", body(cards),
                     "кожен крок усуває одне джерело зміщення: подію — порівняння на тій самій новині, мову — корекція детектора, шум — згладжування з інтервалом.",
                     n, t, [], "Індекс SQI-E — три кроки. Спершу порівнюємо пост з іншими джерелами на тій самій події. Потім використовуємо детектор, донавчений на перекладах. Наприкінці усереднюємо з урахуванням давності й обсягу та даємо інтервал.")
    L.append(("sqie", s_sqie))

    def s_h3(n, t):
        inner = body(img(FIG / "4_h3_translation_test.png", 1000, 600, left=0, top=0)
                     + f'<div style="position:absolute;left:1060px;top:0;width:636px">'
                     + bullets(["переклад на російську <b>підвищує</b> оцінку (+0,096 NLLB, +0,090 M2M-100), на українську — <b>знижує</b>;",
                                "нейтральні тексти помилково «маніпулятивні»: <b>45,0 %</b> російських проти <b>20,6 %</b> українських;",
                                "природні пари (та сама новина двома мовами): +0,083;",
                                "ярлик мають усі три архітектури: TF-IDF, XLM-R, Gemma."], 24, 12)
                     + legend_box("<b>Δk₁</b> — зміна оцінки детектора після перекладу; протилежні знаки виключають шум перекладача.", 21)
                     + "</div>")
        return slide("h3", 5, "Розділ 3 · гіпотеза H3", "H3 підтверджено: детектор має мовний ярлик", inner,
                     "зміна мови за того самого змісту змінює оцінку, і цей ефект відтворюється двома перекладачами й на природних парах — це властивість детектора, а не перекладу.",
                     n, t, [], "Перевірка H3. Перекладаємо той самий текст і дивимося, як змінюється оцінка. Російська версія завжди «маніпулятивніша». На нейтральних текстах детектор помиляється для російської вдвічі частіше.")
    L.append(("h3", s_h3))

    def s_h4(n, t):
        inner = body(img(FIG / "4_fpr_by_language.png", 780, 560, left=0, top=0)
                     + f'<div style="position:absolute;left:820px;top:0;width:876px">'
                     + para("<b>Корекція:</b> кожен навчальний пост перекладено іншою мовою з тією самою міткою (3 822 переклади) і модель донавчено.", 24)
                     + '<div style="height:14px"></div>'
                     + table(["Показник", "До", "Після"], [["розрив FPR ru − uk", "24,4 в. п.", "<b>7,4 в. п.</b>"],
                                                          ["природні пари", "+0,083", "<b>+0,030</b>"],
                                                          ["зсув під M2M-100 (не бачила)", "0,068", "<b>0,034</b>"],
                                                          ["macro-F1 Private", "0,468", "0,464"]], [52, 24, 24], 23)
                     + '<div style="height:12px"></div>'
                     + para("Зміна якості −0,004 [−0,017; 0,008] статистично не значуща.", 23, INK2) + "</div>")
        return slide("h4", 5, "Розділ 3 · гіпотеза H4", "H4 підтверджено: ярлик прибрано без втрати якості", inner,
                     "розрив хибних спрацювань між мовами зменшився втричі, а перевірка іншим перекладачем показує, що модель перестала використовувати мову як ознаку.",
                     n, t, [], "Перевірка H4. Після донавчання на перекладах розрив хибних спрацювань впав з 24 до 7 відсоткових пунктів, а якість на тесті не змінилась статистично значуще.")
    L.append(("h4", s_h4))

    def s_h25(n, t):
        inner = body(img(FIG / "4_index_effects.png", 1100, 560, left=0, top=0)
                     + f'<div style="position:absolute;left:1150px;top:0;width:546px">'
                     + table(["Індекс", "AUC"], [["SQI (сирий)", "0,929"], ["лише поправка на подію", "0,917"], ["<b>SQI-E</b>", "<b>0,952</b>"]], [70, 30], 23, hl=2)
                     + '<div style="height:14px"></div>'
                     + bullets(["H2 ✗: сама поправка на подію AUC не підвищує;",
                                "H5 ◐: ефект мови 0,131 → 0,048, ефект групи 0,215 → 0,238;",
                                "у двомовних каналах мовна частка 0,047 → 0,005."], 23, 10) + "</div>")
        return slide("h25", 5, "Розділ 3 · гіпотези H2 і H5", "SQI-E краще розрізняє еталонні групи: AUC 0,952", inner,
                     "головний засіб — корекція мовного ярлика: вона зменшує ефект мови і водночас посилює розрізнення білого списку ІМІ та переліків СБУ/РНБО.",
                     n, t, [], "H2 не підтверджено: сама поправка на подію не допомагає, бо тематичного зміщення мало. H5 підтверджено частково: ефект мови впав майже втричі, а розрізнення груп зросло до 0,952.")
    L.append(("h25", s_h25))

    def s_ch(n, t):
        inner = body(img(FIG / "4_channels_sqi_e.png", 860, 620, left=0, top=0)
                     + f'<div style="position:absolute;left:920px;top:0;width:776px">'
                     + bullets(["канали з переліків — у нижній частині шкали, канали ІМІ — у верхній;",
                                "рейтинг після поправок узгоджується з сирим (τ Кендалла 0,926), але усуває мовний перекіс;",
                                "ширина інтервалу показує достатність даних: textyorgua має лише 67 постів;",
                                "винятки мають пояснення: аналітичний канал цитує пропаганду для розбору."], 24, 12)
                     + legend_box("<b>τ Кендалла</b> — узгодженість двох рейтингів (1 — однаковий порядок).", 21) + "</div>")
        return slide("channels", 5, "Розділ 3 · результати", "SQI-E 27 каналів з інтервалами невизначеності", inner,
                     "індекс дає не лише бал, а й межі довіри до нього; еталонні групи розходяться по шкалі, хоча їх не використовували при побудові оцінки.",
                     n, t, [], "Оцінки всіх 27 каналів з інтервалами. Канали з переліків — унизу, канали білого списку — вгорі.")
    L.append(("channels", s_ch))

    def s_hypres(n, t):
        rows = [["H1", "тематика штрафує сирий рейтинг", "воєнні пости −0,014 [−0,029; 0,000]", "✗ не підтверджено"],
                ["H2", "поправка на подію підвищує AUC", "0,929 → 0,917", "✗ не підтверджено"],
                ["H3", "детектор має мовний ярлик", "+0,096 / −0,070; FPR 45,0 % / 20,6 %", "<b>✓ підтверджено</b>"],
                ["H4", "переклади прибирають ярлик без втрати якості", "FPR-розрив 24,4 → 7,4 в. п.; −0,004 н. з.", "<b>✓ підтверджено</b>"],
                ["H5", "ефект мови зникає, групи — лишається", "мова 0,131 → 0,048; у каналах 0,005", "◐ частково"],
                ["H6", "вибірковість — додатковий сигнал", "з контролем мови AUC 0,631", "✗ не підтверджено"]]
        inner = body(table(["", "Гіпотеза", "Результат", "Вердикт"], rows, [6, 38, 36, 20], 23, hl=[2, 3]))
        return slide("hypres", 5, "Розділ 3 · підсумок гіпотез", "Головний конфаундер рейтингу — мова, а не тематика", inner,
                     "негативні результати H1, H2, H6 — теж знахідки: зміщення може ховатися в мірі конфаундера і навіть у допоміжній моделі подій.",
                     n, t, [], "Підсумок: H3 і H4 підтверджено, H5 частково, H1, H2, H6 — ні. Найважливіше: зміщує рейтинг джерел мова, а не тематика.")
    L.append(("hypres", s_hypres))

    def s_arch(n, t):
        inner = body(img(FIG / "3_offline_online.png", 1000, 615, left=0, top=0)
                     + f'<div style="position:absolute;left:1060px;top:0;width:636px">'
                     + table(["Показник", "Значення"], [["обробка поста, GPU", "≈ 0,35 с"], ["CPU-сервер, bf16: збіг з GPU", "99,3 %"],
                                                        ["CPU, bf16: час на текст", "1,81 с"], ["int8 (відкинуто)", "збіг 36,5 %"]], [62, 38], 23)
                     + '<div style="height:14px"></div>'
                     + bullets(["збір Telegram кожні 5 хв, сайтів і спростувань — 30 хв;",
                                "сервіс моделей — FastAPI; застосунок — .NET 10, Blazor;",
                                "LLM у конвеєрі немає — лише власні моделі."], 23, 10) + "</div>")
        return slide("arch", 6, "Розділ 3 · програмна система", "Дві частини: офлайн-навчання й живий конвеєр", inner,
                     "моделі навчаються офлайн, а живий конвеєр застосовує їх до нових публікацій; сервер без відеокарти відтворює рішення GPU-версії в 99,3 % випадків.",
                     n, t, [], "Система має дві частини: офлайн — дослідження й навчання, онлайн — збір кожні 5 хвилин, обробка моделями і застосунок. Сервер працює без відеокарти.")
    L.append(("arch", s_arch))

    def s_ex(n, t):
        sq = lambda k: f'<span style="color:{M[k]};font-weight:700">■</span> {k}'
        rows = [[sq("M1"), "оцінка 0,848: навантажена лексика 0,848, FUD 0,302"],
                [sq("M2"), "2 фрагменти з навантаженою лексикою"],
                [sq("M3"), "подія: 30 постів 16 каналів обома мовами"],
                ["Поправка", "база з рівною вагою мов 0,173 → надлишок поста +0,673"],
                [sq("M4"), "мішені з негативним тоном: Президент (0,817), США (0,683)"],
                [sq("M5"), "збігів зі спростуваннями немає"],
                ["Джерело", "SQI-E 43,9 [42,3; 45,5] за 900 постами"]]
        inner = body(para("Пост каналу «ЗеРада» (переліки СБУ/РНБО), 23.09.2026, російською: про відмову припинити удари по НПЗ РФ.", 24, INK2, extra="margin-bottom:14px")
                     + table(["Крок", "Що видає"], rows, [18, 82], 23, hl=[3, 6]))
        return slide("example", 6, "Розділ 3 · наскрізний приклад", "Що бачить кожна модель в одному реальному пості", inner,
                     "конвеєр перетворює текст на зрозуміле пояснення: які техніки, де саме в тексті, кого стосується і наскільки надійне джерело загалом.",
                     n, t, [], "Наскрізний приклад реального поста. Кожна модель додає свою частину пояснення, а поправка на подію показує, наскільки цей пост маніпулятивніший за інші джерела на тій самій новині.")
    L.append(("example", s_ex))

    def s_screen(n, t):
        IMG = HERE / "img"
        def shot(path, left, cap):
            return (img(path, 820, 585, left=left, top=0)
                    + f'<div style="position:absolute;left:{left}px;top:0;width:820px;height:585px;border:1px solid {LINE}"></div>'
                    + f'<p style="position:absolute;left:{left}px;top:594px;width:820px;text-align:center;font-size:23px;'
                      f'line-height:30px;color:{INK2};font-style:italic">{cap}</p>')
        inner = body(shot(IMG / "scr_news_crop.png", 0, "а) сторінка новини: оцінка, підсвітка, 10 технік, мішені")
                     + shot(IMG / "scr_sources_crop.png", 876, "б) рейтинг джерел: SQI, еталон, роль у каскадах"))
        return slide("screen", 6, "Розділ 3 · застосунок", "Застосунок пояснює оцінку, а не лише ставить бал", inner,
                     "на сторінці поста з прикладу видно ті самі виходи моделей — 3 техніки, 2 підсвічені фрагменти, мішені з тоном; рейтинг джерел показує SQI з еталоном.",
                     n, t, [], "Знімки робочого застосунку. Ліворуч — сторінка того самого поста з наскрізного прикладу: короткий висновок, рівень ознак маніпуляції, підсвічені фрагменти й мішені. Праворуч — рейтинг джерел з індексом і еталонною групою.")
    L.append(("screen", s_screen))

    def s_nov(n, t):
        rows = [["Вперше", "метод SQI-E: поправка на подію з мовно-збалансованою базою + корекція ярлика + агрегація з інтервалом (AUC 0,929 → 0,952)"],
                ["Вперше", "тест мовного ярлика детекторів маніпуляцій: два перекладачі, ідентифікація знаком, природні пари; механізм «тіні» мови"],
                ["Подальший розвиток", "контрфактичне донавчання на перекладах: ярлик усунено без втрати якості, рейтинг джерел змінено (розрив FPR 24,4 → 7,4 в. п.)"],
                ["Удосконалено", "протокол аудиту автоматичних оцінювачів медіа: зміщення в мірі конфаундера й у допоміжних моделях"]]
        inner = body(table(["Ступінь новизни", "Результат"], rows, [20, 80], 23)
                     + f'<div style="margin-top:26px;width:{XW}px">'
                     + para("<b>Практичне значення:</b> робоча система «ПРИЗМА» з живим конвеєром і власними моделями для фактчекерів і медіааналітиків; працює на сервері без GPU.", 24)
                     + "</div>")
        return slide("novelty", 7, "Вступ · новизна", "Наукова новизна — поєднання поправок і тест перекладу", inner,
                     "окремі складові відомі; нове — їх поєднання на рівні джерела і доказ, що корекція тексту змінює рейтинг джерел.",
                     n, t, [], "Наукова новизна: метод SQI-E, тест мовного ярлика, розвиток донавчання на перекладах і протокол аудиту.")
    L.append(("novelty", s_nov))

    def s_lim(n, t):
        rows = [["мова майже збігається з групою каналів", "регресія з обома ефектами; розклад у двомовних каналах", "ефект групи оцінено переважно між мовами"],
                ["переклад NLLB і в навчанні, і в тесті", "перевірка M2M-100 і природними парами", "залишки «перекладацької» мови"],
                ["розмітка мовною моделлю", "сліпа перевірка автора, α за полями", "один перевіряльник"],
                ["21 канал з мітками, 2 санкційні сайти", "кластерний бутстреп, перестановочні тести", "широкі інтервали"],
                ["один корпус, 2026 р.", "перенесення на 22 сайти", "інші мови й платформи не перевірено"]]
        inner = body(table(["Обмеження", "Що зроблено", "Що лишається"], rows, [34, 36, 30], 23))
        return slide("limits", 7, "Розділ 3 · обмеження", "Межі висновків визначають п'ять загроз валідності", inner,
                     "висновки встановлено для українсько-російського Telegram і новинних сайтів 2026 р.; для інших мов вони є передбаченням, яке перевіряється тим самим протоколом.",
                     n, t, [], "Обмеження: збіг мови з групою, один перекладач у навчанні, розмітка мовною моделлю, малі групи, один період.")
    L.append(("limits", s_lim))

    def s_concl(n, t):
        left = table(["Задача", "Результат"], [["1", "вимоги, прогалина П1–П3, гіпотези"], ["2", "модель SQI-E, датасети й моделі обґрунтовано"],
                                              ["3", "тест мовного ярлика і корекція"], ["4", "M1: macro-F1 0,468 (3-тє місце UNLP)"],
                                              ["5", "система: 0,35 с/пост, CPU 99,3 %"], ["6", "H1–H6 перевірено"]], [16, 84], 22)
        right = table(["Гіпотеза", "Вердикт"], [["H1 тематика", "✗"], ["H2 поправка на подію", "✗"], ["H3 мовний ярлик", "<b>✓</b>"],
                                               ["H4 корекція перекладами", "<b>✓</b>"], ["H5 мова зникає", "◐"], ["H6 вибірковість", "✗"]], [70, 30], 22)
        inner = body(f'<div style="position:absolute;left:0;top:0;width:900px">{left}</div>'
                     f'<div style="position:absolute;left:960px;top:0;width:736px">{right}</div>')
        return slide("concl", 7, "Висновки", "Мету досягнуто: SQI-E відокремлює джерело від мови й події", inner,
                     "розроблено й перевірено конвеєр і метод SQI-E: детектор на рівні 3-го місця UNLP 2025, мовний ярлик виявлено й усунено, "
                     "розрізнення еталонних груп зросло до AUC 0,952; система працює в живому режимі.",
                     n, t, [], "Висновки: усі шість задач виконано, гіпотези перевірено. Головне — мовне зміщення виявлено і прибрано, і це підвищило якість оцінки джерел.")
    L.append(("concl", s_concl))

    L.append(("thanks", thanks))
    total = len(L)
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.html"):
        f.unlink()
    order = []
    for k, (sid, fn) in enumerate(L, 1):
        html = fn(k, total)
        # нерозривні пробіли в числах (8 887, 76 008) і перед % / одиницями — без розриву рядка
        import re as _re
        html = _re.sub(r"(?<=\d) (?=\d{3})", "&nbsp;", html)
        html = _re.sub(r"(?<=\d) (?=(%|хв|с|в\. п\.|тис\.|млн|млрд|ГБ|постів|статей|каналів))", "&nbsp;", html)
        (OUT / f"{k:02d}_{sid}.html").write_text(html, encoding="utf-8")
        order.append(f"{k:02d}_{sid}")
    (HERE / "deck.json").write_text(json.dumps({"title": "ПРИЗМА — захист кваліфікаційної роботи", "order": order},
                                               ensure_ascii=False, indent=1), encoding="utf-8")
    print("слайдів:", total)


if __name__ == "__main__":
    build()

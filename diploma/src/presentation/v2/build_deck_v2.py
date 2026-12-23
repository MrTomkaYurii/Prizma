"""Спрощена презентація SQI-L (v2, 07.12.2026): один рисунок на слайд, мінімум тексту.

Каркас лишається: смуга етапів дослідження, тема + посилання на підрозділ і сторінку записки, заголовок-висновок,
одне питання, рисунок, зелений блок «Результат», зноски й література за ДСТУ 8302:2015, нотатки доповідача
(з DOPOVID_SQI-L.md). Наскрізна смужка «Індекс» праворуч угорі показує, як змінюється індекс: SQI → корекція мови
→ поправка на подію → SQI-L. Компоненти й джерела — з diploma/src/presentation/build_deck.py.
Запуск: python build_deck_v2.py → slides/*.html, deck.json
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path("C:/Prizma-main")
sys.path.insert(0, str(ROOT / "diploma" / "src" / "presentation"))
import build_deck as B  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "slides"
IMG = HERE / "img"
FS = ROOT / "diploma" / "src" / "figures" / "slides"
FA = ROOT / "diploma" / "src" / "figures" / "acad"
SRC = B.SRC
INK, INK2, MUTE, LINE, SOFT = B.INK, B.INK2, B.MUTE, B.LINE, B.SOFT
X0, XW, SERIF = B.X0, B.XW, B.SERIF
OKC, NOC, PARTC = B.OKC, B.NOC, B.PARTC
GREEN_BG = "#e7f4ec"
BT = 244          # верх тіла
RH = 176          # висота зеленого блока (три рядки)
YEL = "#FFD400"

# ------------------------------------------------------------------ нотатки з доповіді (нумерація старої презентації)
_DOP = (ROOT / "diploma" / "src" / "presentation" / "DOPOVID_SQI-L.md").read_text(encoding="utf-8")
NOTES = {}
for m in re.finditer(r"^## Слайд (\d+)\..*?\n(.*?)(?=^## Слайд|\Z)", _DOP, re.S | re.M):
    txt = m.group(2).split("Пам'ятати:")[0].strip()
    NOTES[int(m.group(1))] = re.sub(r"\s+", " ", txt)


def notes(*old, extra=""):
    return " ".join([NOTES.get(k, "") for k in old] + [extra]).strip()


RES = {'problem': 'Детектори окремих текстів уже працюють добре, а обґрунтованого способу перейти від оцінок окремих постів до оцінки всього джерела немає. Саме цей перехід, від тексту до джерела, і розробляє робота.',
       'rating': 'Надійність джерела вимірюємо через маніпулятивні техніки: детектор знаходить їх у кожному пості, а індекс SQI зводить оцінки всіх постів каналу в одне число від 0 до 100. Що вище число, то менше маніпуляцій у каналі.',
       'bias': 'Середня оцінка постів показує не лише поведінку джерела. Випадковий шум зникає, коли постів стає більше, а мовне й подієве зміщення лишаються за будь-якого обсягу даних, тому для них потрібні окремі поправки.',
       'goal': 'Система має працювати на двох рівнях: показувати техніки в окремій публікації й давати оцінку джерела, що не залежить від мови, подій чи кількості постів. <b>Об’єкт</b> — виявлення маніпулятивного впливу й оцінювання джерел; <b>предмет</b> — нейромережеві моделі й методи агрегації.',
       'gap': 'Засоби контролю мови й події вже існують, але в інших задачах: для токсичності текстів і для партійних медіа. Для оцінки джерела за маніпулятивними техніками їх у переглянутих роботах не поєднано, і саме цю прогалину закриває робота.',
       'hyp': 'Кожну ідею розкладено на три послідовні гіпотези з критеріями, записаними до експериментів. Ідея вважається підтвердженою, лише якщо пройдено весь ланцюжок; далі табло показує, що саме перевіряється.',
       'idx': 'Індекс-кандидат SQI-E відрізняється від звичайного SQI лише тим, як оцінено пост: з поправкою на мову і на подію. Чи потрібні ці поправки насправді, покаже перевірка: лишиться тільки те, що доведе користь.',
       'stages': 'Кожен блок конвеєра обчислює одну частину формули й водночас перевіряє свою гіпотезу. Тому за результатами можна точно сказати, яка частина індексу корисна, а яку слід прибрати.',
       'corpus': 'Канали з переліків СБУ/РНБО майже всі пишуть російською, а канали білого списку переважно українською. Тому рейтинг міг би «розрізняти групи» лише через те, що детектор по-різному оцінює мови, і цей вплив треба перевірити окремо.',
       'models': 'Кожну задачу розв’язує своя навчена модель; усі працюють на одній відеокарті 12 ГБ за однаковими правилами навчання й перевірки. Великі мовні моделі допомагали лише з розміткою, у робочій системі їх немає.',
       'm1': 'Детектор технік досягає рівня призерів змагання UNLP 2025 (між 2-м і 3-м місцем), хоча модель у 13 разів менша за модель переможця. Його ймовірності відкалібровано, тож їх можна усереднювати в індексі джерела.',
       'h3': 'Детектор оцінює той самий текст російською як маніпулятивніший, ніж українською: з навчальних даних він засвоїв «ярлик» мови. Це підтвердили два перекладачі й природні пари новин, тож без корекції рейтинг штрафував би канали за мову.',
       'h4': 'Коли модель навчили на кожному пості в обох мовах, мова перестала бути для неї підказкою: розрив хибних тривог зменшився втричі, а якість лишилася та сама. Тому корекцію мови включено в індекс.',
       'm3': 'Готова модель без донавчання знаходить для кожного поста інші канали, що писали про ту саму новину. Для більш як половини постів є з чим порівняти, тож поправку на подію можна перевірити на реальних даних.',
       'idea_a': 'Тема подій рейтинг не псує, а поправка на подію й сигнал замовчування його не покращують: те, що здавалося впливом подій, насправді було впливом мови. Тому обидві складові з індексу прибрано.',
       'h5': 'Корекція мови покращує індекс за всіма трьома мірками: він краще розрізняє групи, менше залежить від мови й зберігає різницю між групами. Вплив мови зменшився майже вдвічі, але не до нуля, тому H5 підтверджено частково.',
       'final': 'Після перевірки в індексі лишилися тільки складові, що довели користь: корекція мови і згладжування з інтервалом довіри. Підсумковий індекс названо SQI-L, де L означає language, тобто мову.',
       'channels': 'Індекс сам відтворює поділ каналів на білий список і переліки, хоча цих міток модель не бачила: у 80 з 84 пар канал білого списку вищий. Виняток, канал «Тексти», цитує пропаганду, щоб її розбирати, і це показує межу методу.',
       'slope': 'Корекція мови піднімає насамперед російськомовні канали з хорошою репутацією, а найнижчі канали переліків лишаються внизу. Отже, вона знімає штраф за мову, але не прощає маніпуляцій.',
       'explain': 'Три моделі пояснюють читачеві, на чому ґрунтується оцінка: де в тексті техніка, про кого пост і чи його вже спростовано. В індекс вони не входять; мовне зміщення, знайдене і в них, прибрано тим самим донавчанням на перекладах.',
       'system': 'Моделі навчаються один раз, а потім кожні 5 хвилин автоматично обробляють нові пости. Сервер без відеокарти відтворює 99,3 % рішень, тож систему можна розгорнути дешево.',
       'screens': 'Застосунок не виносить вердикту «правда чи неправда», а показує, чому джерело отримало таку оцінку: техніки, підсвічені фрагменти, мішені й оцінку з інтервалом. Остаточне рішення лишається за людиною.',
       'sites': 'Без донавчання детектор постів хибно тривожить на чверті абзаців статей; окрема модель для статей знижує це до 3 %. Отже, метод переноситься на сайти за умови донавчання детектора під новий жанр.',
       'novelty': 'Окремі складові методу відомі; новим є їх поєднання на рівні джерела: перевірка детекторів маніпуляцій на мовне зміщення і доказ, що його корекція змінює рейтинг джерел. Висновки отримано для україно- й російськомовного сегмента 2026 р.',
       'concl': 'Мету досягнуто на обох рівнях: система показує маніпулятивні техніки та їх місце в тексті на рівні призерів змагання UNLP 2025, а оцінка джерела SQI-L значно менше залежить від мови публікацій.',
       'future': 'Наукові вектори випливають з обмежень роботи й перевіряються тим самим протоколом без нової розмітки. Застосунок уже працює в живому режимі; наступні кроки роблять його публічним і корисним для фактчекерів, аналітиків і дослідників.'}


SCALE = 1.16      # збільшення дрібного тексту (15–30 px) для читабельності з залу


def bump(html):
    """Збільшує дрібний кегль і міжрядковий інтервал у кожному style; література 14 px — до 17 px."""
    def one(m):
        st = m.group(1)
        f = re.search(r"font-size:(\d+)px", st)
        if not f or "height:36px" in st or "height:30px" in st:
            return m.group(0)
        n = int(f.group(1))
        k = 17 / 14 if n == 14 else (SCALE if 15 <= n <= 30 else 1)
        if k == 1:
            return m.group(0)
        st = re.sub(r"font-size:(\d+)px", lambda x: f"font-size:{round(int(x.group(1)) * k)}px", st)
        st = re.sub(r"line-height:(\d+)px", lambda x: f"line-height:{round(int(x.group(1)) * k)}px", st)
        return f'style="{st}"'
    return re.sub(r'style="([^"]*)"', one, html)


# ------------------------------------------------------------------ компоненти (верстка — CSS-сітка й flex, без абсолютних координат)
REFW = 440        # ширина бейджа «Записка» праворуч від смуги етапів
PADR = 1920 - X0 - XW


def ref(text):
    """Де це в записці (зі змісту записки SQI-L від 06.12.2026): бейдж, притиснутий праворуч угорі."""
    return (f'<p style="flex:none;width:{REFW}px;height:36px;background:{YEL};'
            f'color:{INK};font-size:21px;line-height:36px;text-align:center;font-weight:700">Записка: {text}</p>')


def nav(step):
    """Смуга етапів дослідження (як у build_deck.nav), звужена під бейдж записки."""
    cells = []
    for k, name in enumerate(B.STEPS):
        if k == step:
            st = f"background:{INK};color:#ffffff;font-weight:700"
        elif k < step:
            st = f"background:#e4e4e4;color:{INK2}"
        else:
            st = f"background:#ffffff;color:{MUTE};border:1px solid {LINE}"
        cells.append(f'<p style="flex:1;font-size:19px;line-height:34px;height:36px;text-align:center;{st}">{name}</p>')
    return '<div style="flex:1;min-width:0;display:flex;gap:6px">' + "".join(cells) + "</div>"


def track(states):
    """Смужка «Індекс»: '+' лишилось, '*' зараз перевіряємо, '?' кандидат, 'x' відкинуто, '.' ще немає."""
    names = ["SQI", "корекція мови", "поправка на подію", "SQI-L"]
    cells = [f'<p style="font-size:18px;line-height:28px;color:{MUTE};padding-right:4px;font-weight:700">Індекс:</p>']
    for k, (nm, s) in enumerate(zip(names, states)):
        st = {"+": f"background:{OKC};color:#ffffff;border:1px solid {OKC}",
              "*": f"background:{INK};color:#ffffff;border:1px solid {INK}",
              "?": f"background:#ffffff;color:{INK};border:2px dashed {INK}",
              "x": f"background:#ffffff;color:{NOC};border:1px solid {NOC}",
              ".": f"background:#ffffff;color:{MUTE};border:1px solid {LINE}"}[s]
        if k:
            cells.append(f'<p style="font-size:18px;line-height:28px;color:{MUTE}">→</p>')
        cells.append(f'<p style="font-size:18px;line-height:28px;padding:0 10px;white-space:nowrap;font-weight:700;{st}">{nm}</p>')
    return '<div style="flex:none;display:flex;gap:6px;align-items:center">' + "".join(cells) + "</div>"


def result(text):
    return (f'<div data-r="res" style="background:{GREEN_BG};border-left:10px solid {OKC};padding:14px 28px">'
            f'<p style="font-size:28px;line-height:37px;color:{INK}"><b style="color:{OKC}">Результат:</b> {text}</p></div>')


def footer(keys, fn):
    fnh = ""
    if fn:
        fnh = (f'<div style="background:#fff8cc;border-left:6px solid {YEL};padding:4px 14px;margin-bottom:4px">'
               + "".join(f'<p style="font-size:20px;line-height:26px;color:{INK}">{t}</p>' for t in fn) + "</div>")
    lit = "".join(f'<p data-r="lit" style="font-size:14px;line-height:18px;color:{MUTE}">{i}.&nbsp;{SRC[k].strip()}</p>'
                  for i, k in enumerate(keys, 1))
    return f'<div data-r="foot">{fnh}{lit}</div>' if (fnh or lit) else '<div data-r="foot"></div>'


def pagenum(n, total):
    return (f'<p style="position:absolute;right:{PADR}px;bottom:14px;width:120px;text-align:right;font-size:20px;'
            f'color:{MUTE}">{n} / {total}</p>')


def slide(sid, step, topic, where, title, q, inner, res, n, total, keys=(), fn=(), nt="", trk=None):
    """Каркас слайда — сітка з семи рядків: етапи+бейдж / тема+індекс / заголовок / питання / ТІЛО (1fr) /
    Результат / зноски й література. Тіло займає все вільне місце; його вміст — flex/grid-комірки."""
    fnl = [fn] if isinstance(fn, str) else list(fn)
    res = RES.get(sid, res)
    top = f'<div style="display:flex;gap:16px;height:36px">{nav(step)}{ref(where) if where else ""}</div>'
    head = (f'<div style="display:flex;justify-content:space-between;align-items:center;gap:24px;min-height:30px">'
            f'<p style="font-size:20px;line-height:30px;letter-spacing:2px;text-transform:uppercase;color:{MUTE};'
            f'font-weight:700;white-space:nowrap">{topic}</p>{track(trk) if trk else ""}</div>')
    h2 = (f'<h2 style="font-family:{SERIF};font-size:50px;font-weight:700;line-height:60px;color:{INK};'
          f'white-space:nowrap">{title}</h2>')
    qd = (f'<div><div style="height:2px;background:{INK}"></div>'
          + (f'<p style="font-size:29px;line-height:38px;color:{INK2};margin-top:8px"><b>Питання:</b> {q}</p>' if q else "")
          + "</div>")
    body = f'<div data-r="body" style="min-height:0;display:flex;flex-direction:column;gap:18px">{inner}</div>'
    return "\n".join([
        f'<section id="{sid}" style="background:#FFFFFF;color:{INK};font-family:{B.SANS};position:relative;'
        f'width:1920px;height:1080px;overflow:hidden;display:grid;'
        f'grid-template-rows:36px auto auto auto minmax(0,1fr) auto auto;row-gap:12px;'
        f'padding:28px {PADR}px 50px {X0}px">',
        top, head, h2, qd, body, result(res), footer(keys, fnl), pagenum(n, total),
        f"<aside>{nt}</aside></section>"])


def pic(path, flex=1):
    """Рисунок у комірці: займає всю доступну площу (object-fit: contain)."""
    return (f'<div style="flex:{flex};min-height:0;min-width:0;position:relative">'
            f'<img src="{trimmed(path).as_uri()}" style="position:absolute;left:0;top:0;width:100%;height:100%;'
            f'object-fit:contain"></div>')


def cols(spec, *items, gap=40, flex=1, vgap=20):
    """Ряд колонок (grid-template-columns = spec); кожна колонка — flex-стовпчик, діти з flex:1 ділять висоту."""
    cells = "".join(f'<div style="min-width:0;min-height:0;display:flex;flex-direction:column;gap:{vgap}px">{it}</div>'
                    for it in items)
    return (f'<div style="flex:{flex};min-height:0;display:grid;grid-template-columns:{spec};'
            f'grid-template-rows:minmax(0,1fr);column-gap:{gap}px">{cells}</div>')


def big(value, label, col=INK, vs=60):
    return (f'<div style="flex:1;min-height:0;border:2px solid {INK};border-top:8px solid {col};padding:10px 22px;'
            f'display:flex;flex-direction:column;justify-content:center;gap:6px">'
            f'<p style="font-family:{SERIF};font-size:{vs}px;line-height:{vs + 14}px;font-weight:700;color:{col}">{value}</p>'
            f'<p style="font-size:24px;line-height:30px;color:{INK2}">{label}</p></div>')


def flow(items, sizes=(28, 22), flex=1):
    """Горизонтальний ланцюжок блоків зі стрілками (текстові стрілки — переносяться в PPTX)."""
    out = f'<div style="flex:{flex};min-height:0;display:flex;align-items:stretch">'
    for k, (head, sub, hl) in enumerate(items):
        if k:
            out += (f'<p style="flex:none;width:64px;align-self:center;text-align:center;'
                    f'font-size:44px;line-height:56px;color:{INK};font-weight:700">→</p>')
        out += (f'<div style="flex:1;min-width:0;border:{3 if hl else 2}px solid {INK};'
                f'background:{"#fff8cc" if hl else "#ffffff"};padding:16px 20px;display:flex;flex-direction:column;'
                f'justify-content:center;gap:10px">'
                f'<p style="font-size:{sizes[0]}px;line-height:{sizes[0] + 6}px;font-weight:700;color:{INK}">{head}</p>'
                f'<p style="font-size:{sizes[1]}px;line-height:{sizes[1] + 6}px;color:{INK2}">{sub}</p></div>')
    return out + "</div>"


def hline(num, text, verdict):
    col, word = {"ok": (OKC, "підтверджено"), "no": (NOC, "не підтверджено"), "part": (PARTC, "підтверджено частково")}[verdict]
    return (f'<div data-fix="1" style="flex:none;border-left:10px solid {col};background:{SOFT};padding:6px 18px">'
            f'<p style="font-size:25px;line-height:32px;color:{INK}">'
            f'<b>H{num}</b> — {text} &nbsp;<b style="color:{col}">{word}</b></p></div>')


def board(st):
    """Табло гіпотез: дві ідеї × три питання (сітка 7 колонок: ідея, стрілка, картка, …)."""
    heads = ["1. Чи є спотворення?", "2. Чи виправляється?", "3. Чи точніший рейтинг?"]
    rows = [("Ідея А: подія спотворює рейтинг", [("1", "тема «псує» рейтинг"), ("2", "порівняння на одній події"),
                                                  ("6", "замовчування — ознака ненадійності")]),
            ("Ідея Б: мова спотворює рейтинг", [("3", "мова «псує» оцінку детектора"), ("4", "переклади прибирають зміщення"),
                                                ("5", "рейтинг відрізняє групи, а не мови")])]
    arrow = '<p style="align-self:center;text-align:center;font-size:40px;line-height:50px;font-weight:700">→</p>'
    cells = "<div></div>" + "".join(f'<div></div><p style="font-size:24px;line-height:30px;color:{MUTE};font-weight:700">{c}</p>'
                                    for c in heads)
    for idea, hs in rows:
        cells += (f'<div style="background:{INK};padding:16px 18px;display:flex;align-items:center">'
                  f'<p style="font-size:27px;line-height:34px;color:#ffffff;font-weight:700">{idea}</p></div>')
        for h, t in hs:
            v = st.get(h, "?")
            col, word = {"?": (MUTE, "перевіряється"), "ok": (OKC, "підтверджено"), "no": (NOC, "не підтверджено"),
                         "part": (PARTC, "частково")}[v]
            cells += arrow + (f'<div style="border:2px solid {INK};border-left:12px solid {col};padding:12px 18px;'
                              f'display:flex;flex-direction:column;justify-content:center;gap:6px">'
                              f'<p style="font-size:32px;line-height:40px;font-weight:700;color:{INK}">H{h} '
                              f'<span style="font-size:22px;color:{col}">· {word}</span></p>'
                              f'<p style="font-size:25px;line-height:31px;color:{INK}">{t}</p></div>')
    return (f'<div style="flex:1;min-height:0;display:grid;grid-template-columns:330px 54px 1fr 54px 1fr 54px 1fr;'
            f'grid-template-rows:auto minmax(0,1fr) minmax(0,1fr);row-gap:26px">{cells}</div>')


def table(head, rows, widths, size=24, hl=()):
    """Таблиця на всю висоту тіла (рядки розтягуються рівномірно)."""
    t = B.table(head, rows, widths, size / B.K, hl).replace("width:100%;border-collapse:collapse",
                                                             "width:100%;height:100%;border-collapse:collapse", 1)
    return f'<div style="flex:1;min-height:0">{t}</div>'


def card(head, value, desc, col, vs=62):
    """Картка «заголовок — велике число — пояснення» з кольоровою верхньою смугою."""
    return (f'<div style="flex:1;min-height:0;border:2px solid {INK};border-top:12px solid {col};padding:16px 24px;'
            f'display:flex;flex-direction:column;justify-content:center;gap:12px">'
            f'<p style="font-size:32px;line-height:40px;font-weight:700;color:{col}">{head}</p>'
            f'<p style="font-family:{SERIF};font-size:{vs}px;line-height:{vs + 14}px;font-weight:700;color:{INK}">{value}</p>'
            f'<p style="font-size:26px;line-height:33px;color:{INK2}">{desc}</p></div>')


def item(h, d, c, hs=27, ds=23):
    """Пункт списку з кольоровою лівою смугою; flex:1 — пункти ділять висоту колонки порівну."""
    return (f'<div style="flex:1;min-height:0;border-left:8px solid {c};background:{SOFT};padding:8px 18px;'
            f'display:flex;flex-direction:column;justify-content:center;gap:4px">'
            f'<p style="font-size:{hs}px;line-height:{hs + 7}px;font-weight:700">{h}</p>'
            f'<p style="font-size:{ds}px;line-height:{ds + 6}px;color:{INK2}">{d}</p></div>')


def bar(text, c, size=26):
    return (f'<p style="flex:none;font-size:{size}px;line-height:{size + 12}px;font-weight:700;color:#ffffff;'
            f'background:{c};padding:0 18px">{text}</p>')


def para(html, size=28, col=INK):
    return f'<p style="flex:none;font-size:{size}px;line-height:{size + 10}px;color:{col}">{html}</p>'


def full(inner, notes_, sid, n, t):
    """Слайд без каркаса (титул, «Дякую»): вміст — flex-стовпчик на весь слайд."""
    return B.plain(sid, f'<div style="position:absolute;left:0;top:0;width:1920px;height:1080px;padding:60px {PADR}px 70px {X0}px;'
                        f'display:flex;flex-direction:column;align-items:center;text-align:center">{inner}</div>',
                   n, t, notes_)


# ------------------------------------------------------------------ рисунки без білих полів
TRIM = HERE / "img" / "_trim"


def trimmed(path):
    """Копія рисунка без білих полів (щоб у комірці він був якомога більшим)."""
    from PIL import Image, ImageChops
    path = Path(path)
    TRIM.mkdir(parents=True, exist_ok=True)
    out = TRIM / f"{path.parent.name}_{path.name}"
    if out.exists() and out.stat().st_mtime >= path.stat().st_mtime:
        return out
    im = Image.open(path).convert("RGB")
    box = ImageChops.difference(im, Image.new("RGB", im.size, (255, 255, 255))).convert("L").point(lambda v: 255 if v > 12 else 0).getbbox()
    if box:
        pad = 12
        box = (max(0, box[0] - pad), max(0, box[1] - pad), min(im.width, box[2] + pad), min(im.height, box[3] + pad))
        im = im.crop(box)
    im.save(out)
    return out


# ------------------------------------------------------------------ автопідбір кегля тіла
FIT_JS = r"""(kmax) => {
  const b = document.querySelector('[data-r=body]'); if (!b) return 1;
  const els = [...b.querySelectorAll('*')].filter(e => e.style.fontSize && !e.closest('[data-fix]'));
  const orig = els.map(e => [parseFloat(e.style.fontSize), parseFloat(e.style.lineHeight) || 0]);
  const set = k => els.forEach((e, i) => { e.style.fontSize = (orig[i][0] * k) + 'px';
                                          if (orig[i][1]) e.style.lineHeight = (orig[i][1] * k) + 'px'; });
  const box = e => { let p = e.parentElement;
    while (p && p !== b) { const s = getComputedStyle(p);
      if (s.backgroundColor !== 'rgba(0, 0, 0, 0)' || parseFloat(s.borderTopWidth) > 0 || parseFloat(s.borderLeftWidth) > 0) break;
      p = p.parentElement; } return p || b; };
  const ok = () => { const B = b.getBoundingClientRect();
    for (const e of b.querySelectorAll('p,h1,h2,table,div')) {
      const r = e.getBoundingClientRect();
      if (r.bottom > B.bottom + 1 || r.right > B.right + 1) return false;
      if (e.tagName === 'P') { if (e.scrollWidth > e.clientWidth + 1) return false;
        const P = box(e).getBoundingClientRect();
        if (r.top < P.top - 1 || r.bottom > P.bottom + 1) return false; } }
    return true; };
  let lo = 1, hi = kmax; set(hi); if (ok()) return hi;
  set(lo); if (!ok()) return 1;
  for (let i = 0; i < 12; i++) { const m = (lo + hi) / 2; set(m); if (ok()) lo = m; else hi = m; }
  return lo; }"""


def fit_all(order, kmax=1.6):
    """Для кожного слайда — найбільший множник кегля тіла, за якого текст ще вміщується у свої комірки."""
    from playwright.sync_api import sync_playwright
    ks = {}
    with sync_playwright() as pw:
        br = pw.chromium.launch(channel="msedge")
        pg = br.new_page(viewport={"width": 1920, "height": 1080})
        for sid in order:
            f = OUT / f"{sid}.html"
            pg.goto(f.as_uri()); pg.wait_for_load_state("networkidle")
            pg.add_style_tag(content="*{margin:0;box-sizing:border-box} body{margin:0} aside{display:none}")
            k = pg.evaluate(FIT_JS, kmax) * 0.97
            ks[sid] = k
            if k <= 1.0:
                continue
            html = f.read_text(encoding="utf-8")
            a = html.find('data-r="body"')
            z = html.find('<div data-r="res"')
            if a < 0 or z < 0:
                continue
            sc = lambda t: re.sub(r"(font-size|line-height):([\d.]+)px", lambda m: f"{m.group(1)}:{round(float(m.group(2)) * k)}px", t)  # noqa: E731
            mid = "".join(p if p.startswith('<div data-fix') else sc(p)
                          for p in re.split(r'(<div data-fix.*?</div>)', html[a:z], flags=re.S))
            f.write_text(html[:a] + mid + html[z:], encoding="utf-8")
        br.close()
    print("кегль тіла ×", ", ".join(f"{s[:2]}:{k:.2f}" for s, k in ks.items()))


# ================================================================== слайди
def build():
    L = []

    def cover(n, t):
        sp = '<div style="flex:1"></div>'
        who = "".join(f'<p style="font-size:28px;line-height:36px;color:{MUTE};text-align:left">{lab}</p>'
                      f'<p style="font-size:28px;line-height:36px;color:{INK};font-weight:700;text-align:left">{name}</p>'
                      for lab, name in [("Виконав: студент групи СНмд-61", "Томка Юрій Ярославович"),
                                        ("Керівник: к.т.н., доцент", "Фриз Михайло Євгенович")])
        inner = (f'<p style="font-size:24px;line-height:32px;color:{INK2}">Міністерство освіти і науки України<br>'
                 f'Тернопільський національний технічний університет імені Івана Пулюя<br>Кафедра комп’ютерних наук</p>'
                 f'<div style="width:100%;height:2px;background:{INK};margin-top:24px"></div>' + sp +
                 f'<p style="font-size:24px;line-height:32px;letter-spacing:3px;text-transform:uppercase;color:{MUTE};font-weight:700">'
                 f'Кваліфікаційна робота магістра · F3 Комп’ютерні науки</p>'
                 f'<h1 style="width:1600px;margin-top:26px;font-family:{SERIF};font-size:54px;line-height:68px;font-weight:700;color:{INK}">'
                 f'Гібридний нейромережевий метод оцінювання надійності новинних джерел за ознаками маніпулятивного впливу '
                 f'з корекцією подієвого та мовного зміщення</h1>'
                 f'<p style="margin-top:30px;font-size:30px;line-height:40px;color:{INK2}">Система «ПРИЗМА» · індекс SQI-L — '
                 f'оцінка надійності джерела з корекцією мовного зміщення</p>' + sp +
                 f'<div style="width:100%;height:1px;background:{LINE}"></div>'
                 f'<div style="margin-top:40px;display:grid;grid-template-columns:520px 520px;row-gap:30px;column-gap:20px">{who}</div>'
                 + sp + f'<p style="font-size:24px;line-height:32px;color:{MUTE}">Тернопіль — 2026</p>')
        return full(inner, notes(1), "cover", n, t)
    L.append(("cover", cover))

    # ---------------- ПРОБЛЕМА
    def problem(n, t):
        cards = [("505", "інцидентів іноземного маніпулювання інформацією у 2024 р. [1]"),
                 ("52 %", "опитаних регулярно читають новинні канали Telegram [2]"),
                 ("72 %", "мешканців великих міст отримують новини з Telegram [3]"),
                 ("0,494", "найкраща якість виявлення 10 технік на змаганні UNLP 2025 [4]")]
        inner = cols("1fr 1fr 1fr 1fr", *[big(v, lab, vs=96) for v, lab in cards], gap=36)
        return slide("problem", 0, "Проблема", "Параграф 1.1. Стор. 13.", "Потік маніпуляцій більший, ніж може перевірити людина",
                     "чому потрібна автоматична оцінка саме джерел, а не лише окремих текстів?", inner, "",
                     n, t, ["eeas2025", "rating2025", "internews2025", "kyslyi2025"], (), notes(2))
    L.append(("problem", problem))

    def rating(n, t):
        inner = flow([("Пост", "текст публікації каналу", False),
                      ("Детектор: 10 технік", "ймовірність кожної техніки, 0–1 [1]", False),
                      ("Оцінка поста", "найсильніша техніка: max з 10 ймовірностей", False),
                      ("Індекс джерела SQI", "100 × (1 − середнє оцінок постів)<br>0 — найменш, 100 — найбільш надійне", True)],
                     sizes=(32, 26))
        inner += para('<b>Приклад:</b> середня оцінка постів каналу 0,57 → SQI = 100 × (1 − 0,57) = <b>43</b>. '
                      'Усереднення «публікація → джерело» — стандартне [2; 3]; сам індекс вводиться в роботі.')
        return slide("rating", 0, "Проблема · що вимірюємо", "Параграф 1.2. Стор. 14.", "Надійність джерела за ознаками маніпуляцій",
                     "як перейти від технік у пості до однієї оцінки джерела?", inner, "",
                     n, t, ["kyslyi2025", "zhou2021", "bianchi2024"], (), notes(3))
    L.append(("rating", rating))

    def bias(n, t):
        items = [("Обсяг → шум", "мало постів — середнє «стрибає»; засіб відомий: згладжування [1]", INK),
                 ("Мова → помиляється детектор", "той самий зміст російською може отримати вищу оцінку [2]", NOC),
                 ("Подія → спотворюється рейтинг", "про обстріл усі пишуть зі страхом; власна маніпуляція — лише понад інших [3]", PARTC)]
        inner = cols("1fr 680px", pic(FS / "1_rating_mixture.png"), "".join(item(h, d, c, 28, 23) for h, d, c in items))
        return slide("bias", 0, "Проблема · що спотворює рейтинг", "Параграф 1.5. Стор. 20.", "Що спотворює рейтинг: шум обсягу, мова і подія",
                     "що, крім поведінки самого джерела, потрапляє в середнє оцінок?", inner, "",
                     n, t, ["casella1985", "geirhos2020", "morlan2025"], (), notes(4))
    L.append(("bias", bias))

    def goal(n, t):
        tasks = ["проаналізувати методи, чинники спотворення й сформулювати гіпотези",
                 "зібрати корпус Telegram-каналів і онлайн-видань, підготувати мітки",
                 "навчити нейромережі виявлення технік і пояснення результату",
                 "розробити індекс надійності джерела з поправками на мову й подію",
                 "експериментально перевірити моделі й гіпотези",
                 "реалізувати систему з обробкою нових публікацій у реальному часі"]
        inner = para('<b>Мета</b> — розробити гібридний нейромережевий конвеєр, який виявляє маніпулятивні техніки в публікаціях '
                     'і оцінює надійність джерела так, щоб оцінка відображала поведінку самого джерела, а не мову, склад подій '
                     'чи обсяг даних.', 30)
        inner += ('<div style="flex:1;min-height:0;display:grid;grid-template-columns:repeat(3,1fr);'
                  'grid-template-rows:repeat(2,minmax(0,1fr));gap:24px 30px">'
                  + "".join(f'<div style="border:2px solid {INK};padding:10px 18px;display:flex;gap:16px;align-items:center">'
                            f'<p style="font-family:{SERIF};font-size:56px;line-height:60px;font-weight:700">{k + 1}</p>'
                            f'<p style="font-size:26px;line-height:32px;color:{INK}">{tx}</p></div>' for k, tx in enumerate(tasks))
                  + "</div>")
        return slide("goal", 0, "Мета і задачі", "Вступ. Стор. 9.", "Мета: виявлення технік і неупереджена оцінка джерела",
                     "", inner, "", n, t, [], (), notes(5))
    L.append(("goal", goal))

    def gap(n, t):
        return slide("gap", 0, "Аналіз підходів", "Параграфи 1.3–1.4. Стор. 17–20.", "Наявні підходи не контролюють подію й мову на рівні джерела",
                     "що вже вміють наявні методи і чого бракує?", pic(FS / "1_positioning.png"), "",
                     n, t, ["kyslyi2025", "baly2018", "nogara2025", "morlan2025"], (), notes(6))
    L.append(("gap", gap))

    def hyp(n, t):
        return slide("hyp", 0, "Гіпотези", "Параграф 1.6. Стор. 24.", "Від двох ідей — до гіпотез, що їх підтвердять або спростують",
                     "як перевірити, чи справді подія й мова спотворюють рейтинг?", board({}), "",
                     n, t, ["kaushik2020", "piaggio2012"], (), notes(7))
    L.append(("hyp", hyp))

    # ---------------- ЗАДУМ
    def idx(n, t):
        steps = [("SQI", "згладжене середнє оцінок постів<br>x<sub>i</sub> = max<sub>j</sub> p<sub>j</sub>(i)", False),
                 ("+ корекція мови · ідея Б", "оцінка детектором, донавченим на перекладах: f⁺(i)", False),
                 ("+ поправка на подію · ідея А", "мінус середнє інших джерел на тій самій події: − μ(e<sub>i</sub>)", False),
                 ("SQI-E (кандидат)", "x<sub>i</sub><sup>adj</sup> = m + f⁺(i) − μ(e<sub>i</sub>)<br>лишиться лише те, що доведе користь", True)]
        inner = flow(steps, sizes=(30, 25))
        inner += para('SQI<sub>s</sub> = 100 · (1 − (α + Σ ω<sub>i</sub> x<sub>i</sub>) / (α + β + W<sub>s</sub>)) — згладжування [1] '
                      'прибирає шум обсягу; поправки замінюють x<sub>i</sub> на x<sub>i</sub><sup>adj</sup>.', 28, INK2)
        return slide("idx", 1, "Задум · індекс з поправками", "Параграфи 2.1–2.5. Стор. 30–43.", "Від SQI до SQI-E: формула і місце кожної поправки",
                     "як змінити формулу, щоб прибрати кожне спотворення?", inner, "",
                     n, t, ["casella1985"], (), notes(8), trk="+??.")
    L.append(("idx", idx))

    def stages(n, t):
        return slide("stages", 1, "Задум · конвеєр-кандидат", "Параграф 2.5. Стор. 41.", "Конвеєр-кандидат: де перевіряється кожна гіпотеза",
                     "який блок обчислює кожен доданок формули?", pic(FA / "2_pipeline_candidate.png"), "",
                     n, t, [], (), notes(9), trk="+??.")
    L.append(("stages", stages))

    # ---------------- ДАНІ Й МОДЕЛІ
    def corpus(n, t):
        cards = [("28", "Telegram-каналів [1–3]"), ("≈ 95 тис.", "постів і 51 897 фото"), ("84 456", "статей 22 онлайн-видань")]
        inner = cols("1fr 520px", pic(IMG / "corpus_confound.png"), "".join(big(v, lab, vs=52) for v, lab in cards))
        return slide("corpus", 2, "Дані · корпус", "Параграф 2.6. Стор. 44.", "Корпус: мова каналу майже збігається з його групою",
                     "які дані зібрано і в чому їхня головна пастка?", inner, "",
                     n, t, ["imi2026white", "nv2022sbu", "ukrinform2021"], (), notes(10), trk="+??.")
    L.append(("corpus", corpus))

    def models(n, t):
        rows = [["<b>M1</b> детектор технік", "Gemma 2-2B + LoRA [1; 2]", "UNLP 2025: 3 822 пости + переклади"],
                ["<b>M2</b> фрагменти", "XLM-R-large [3]", "розмітка фрагментів UNLP 2025"],
                ["<b>M3</b> події", "multilingual-e5 [4], без донавчання", "76 020 постів корпусу"],
                ["<b>M4</b> мішень і тон", "XLM-R-large, три виходи", "1 136 постів, мітки Claude*"],
                ["<b>M5</b> спростування", "e5 + XLM-R-large", "1 661 пара, мітки Claude*"]]
        inner = table(["Модель", "Нейромережа", "Дані"], rows, [30, 34, 36], 26)
        return slide("models", 2, "Дані й моделі", "Параграфи 2.6–2.7. Стор. 44–50.", "Під кожен блок конвеєра — своя нейромережа і свої дані",
                     "якою нейромережею розв'язати кожен блок і на чому її навчити?", inner, "",
                     n, t, ["gemma2", "hu2022", "conneau2020", "wang2024e5"],
                     "* мітки мовної моделі Claude під сліпою перевіркою автора: згода α 0,72–0,91 (поріг 0,667).",
                     notes(11, 12), trk="+??.")
    L.append(("models", models))

    # ---------------- ПЕРЕВІРКА
    def m1(n, t):
        return slide("m1", 3, "Перевірка · блок 1: детектор технік", "Параграф 3.1. Стор. 53.", "Детектор технік M1: рівень 3-го місця на одній відеокарті",
                     "чи достатньо якісний детектор, щоб будувати на ньому рейтинг?", pic(FS / "4_leaderboard_ours.png"), "",
                     n, t, ["kyslyi2025", "platt1999"], (), notes(13), trk="+??.")
    L.append(("m1", m1))

    def h3(n, t):
        inner = hline("3", "мова «псує» оцінку детектора (критерій: переклад на рос. значуще підвищує оцінку, на укр. — знижує)", "ok")
        inner += pic(IMG / "h3_shortcut.png")
        return slide("h3", 3, "Перевірка · мовне зміщення", "Параграф 3.2. Стор. 55.", "H3: той самий зміст російською отримує вищу оцінку",
                     "чи залежить оцінка детектора від самої мови тексту?", inner, "",
                     n, t, ["geirhos2020", "nogara2025"], (), notes(14), trk="+*?.")
    L.append(("h3", h3))

    def h4(n, t):
        inner = hline("4", "донавчання на перекладах прибирає мовне зміщення (критерій: зміщення меншає, якість падає ≤ 0,01)", "ok")
        inner += pic(IMG / "h4_before_after.png")
        return slide("h4", 3, "Перевірка · блок 2: корекція мови", "Параграф 3.3. Стор. 58.", "H4: переклади прибирають мовне зміщення без втрати якості",
                     "чи можна прибрати зміщення, не зіпсувавши детектор?", inner, "",
                     n, t, ["kaushik2020", "nllb2024"], (), notes(15), trk="++?.")
    L.append(("h4", h4))

    def m3(n, t):
        return slide("m3", 3, "Перевірка · блок 3: події", "Параграф 3.4. Стор. 60.", "Модель M3 групує пости різних каналів в одну подію",
                     "з чим порівняти пост, щоб відокремити внесок джерела від самої новини?", pic(FA / "2_events_scheme.png"), "",
                     n, t, ["wang2024e5"], (), notes(16), trk="++*.")
    L.append(("m3", m3))

    def idea_a(n, t):
        cards = [("H1", "−0,014", "воєнні пости оцінено <b>не гірше</b>: різниця від −0,029 до 0,000; тематичного штрафу немає"),
                 ("H2", "0,929 → 0,917", "AUC з поправкою на подію <b>не зростає</b>"),
                 ("H6", "0,952 → 0,845", "сигнал замовчування з урахуванням мови <b>погіршує</b> рейтинг — це була мова")]
        inner = cols("1fr 1fr 1fr", *[card(f"{h} — не підтверджено", v, d, NOC, 66) for h, v, d in cards])
        return slide("idea_a", 3, "Перевірка · блоки 3–4: подія", "Параграфи 3.4–3.5. Стор. 60–64.", "Ідея А не підтвердилась: за «подією» ховалася мова",
                     "чи штрафує тема рейтинг і чи допомагають поправка на подію та сигнал замовчування?", inner, "",
                     n, t, [], "AUC — імовірність, що випадковий канал білого списку ІМІ має вищий рейтинг, ніж канал з переліків: 0,5 — навмання, 1 — ідеально.",
                     notes(17, 18), trk="++x.")
    L.append(("idea_a", idea_a))

    def h5(n, t):
        inner = hline("5", "після поправок рейтинг відрізняє групи, а не мови (критерій: ефект мови незначущий, ефект групи значущий)", "part")
        inner += pic(IMG / "index_track.png")
        return slide("h5", 3, "Перевірка · блок 5: як змінювався індекс", "Параграф 3.6. Стор. 65.", "H5: корекція мови покращує всі три метрики",
                     "який варіант індексу краще відрізняє групи джерел, а не мови?", inner, "",
                     n, t, [], "Ефект мови / групи — різниця оцінок за мовою / групою джерела за інших рівних умов (регресія).",
                     notes(19), trk="++x*")
    L.append(("h5", h5))

    # ---------------- ІНДЕКС
    def final(n, t):
        left = (bar("Увійшло в SQI-L", OKC)
                + item("Корекція мови", "розрив хибних тривог між мовами 24,4 → 7,4 в. п.", OKC, 27, 23)
                + item("Згладжування й 90 % інтервал", "прибирає шум обсягу даних [1]", OKC, 27, 23)
                + bar("Прибрано", NOC)
                + item("Поправка на подію", "розрізнення груп не покращує", NOC, 27, 23)
                + item("Сигнал замовчування", "насправді відображав мову каналу", NOC, 27, 23)
                + f'<div style="flex:none;border:3px solid {INK};padding:8px 16px">'
                  f'<p style="font-size:25px;line-height:32px;color:{INK}"><b>SQI-L</b> = 100 × (1 − згладжене середнє оцінок постів '
                  f'детектора з корекцією мови)</p></div>')
        inner = cols("860px 1fr", left, pic(FA / "2_post_path_sqil.png"), gap=50, vgap=10)
        return slide("final", 4, "Індекс · що лишилося після перевірки", "Параграф 3.8. Стор. 71.", "Після перевірки: індекс SQI-L і остаточний конвеєр",
                     "", inner, "", n, t, ["casella1985"], (), notes(23), trk="++x+")
    L.append(("final", final))

    def channels(n, t):
        return slide("channels", 4, "Індекс · рейтинг каналів", "Параграф 3.6. Стор. 65.", "SQI-L розділяє канали переліків і білого списку",
                     "як індекс розставляє 27 каналів і чи збігається це з незалежними еталонами?", pic(IMG / "ranking_sqil.png"), "",
                     n, t, [], "Відрізок — 90 % інтервал: що менше постів у каналу, то він ширший.", notes(24), trk="++x+")
    L.append(("channels", channels))

    def slope(n, t):
        inner = cols("1fr 560px", pic(IMG / "slope_sqi_sqil.png"),
                     big("+14,1", "Радіо Свобода (білий список ІМІ, пише російською): з 70,3 до 84,4", OKC, 72)
                     + big("τ = 0,858", "порядок каналів загалом зберігся", INK, 72), gap=30)
        return slide("slope", 4, "Індекс · що змінила корекція мови", "Параграф 3.6. Стор. 65.", "Корекція мови «повертає» російськомовні канали білого списку",
                     "кого саме зачепила корекція мови?", inner, "",
                     n, t, [], (), "Новий рисунок: кожна лінія — канал, ліворуч SQI без поправок, праворуч SQI-L. "
                     "Радіо Свобода російською — канал білого списку, який без корекції мови був занижений на 14 балів. "
                     "Канали переліків лишаються внизу, хоч їх теж пишуть російською: корекція знімає штраф за мову, а не за маніпуляції.",
                     trk="++x+")
    L.append(("slope", slope))

    def explain(n, t):
        cards = [("M2 · де в тексті", "0,624", "char-F1 підсвітки: між 1-м (0,641) і 2-м (0,605) місцем UNLP [1]", "#6250d6"),
                 ("M4 · про кого і з яким тоном", "0,812", "згода з автором щодо політичності (α); мішень і тон 0,590 — лише підказка [2]", "#e0662e"),
                 ("M5 · чи спростовано", "0,821", "точність збігів зі спростуваннями (правило: 0,611); повнота 0,25", "#c8364a")]
        inner = cols("1fr 1fr 1fr", *[card(h, f'<span style="color:{c}">{v}</span>', d, c, 84) for h, v, d, c in cards], gap=36)
        return slide("explain", 3, "Перевірка · блок 6: пояснення", "Параграф 3.7. Стор. 69.", "Пояснення оцінки: де техніка, про кого пост, чи спростовано",
                     "чи може система показати, на чому ґрунтується оцінка?", inner, "",
                     n, t, ["kyslyi2025", "krippendorff2004"], (), notes(20, 21, 22))
    L.append(("explain", explain))

    # ---------------- ЗАСТОСУНОК
    def system(n, t):
        cards = [("5 хв", "цикл збору й обробки нових постів"), ("≈ 0,35 с", "на пост на відеокарті"),
                 ("99,3 %", "збіг рішень на сервері без відеокарти")]
        inner = cols("1fr 440px", pic(FS / "3_offline_online.png"), "".join(big(v, lab, vs=52) for v, lab in cards))
        return slide("system", 5, "Застосунок · архітектура", "Параграф 3.9. Стор. 75.", "Дві частини: офлайн-навчання і живий конвеєр",
                     "як моделі працюють на потоці нових публікацій?", inner, "",
                     n, t, ["fastapi", "blazor"], (), notes(25))
    L.append(("system", system))

    def screens(n, t):
        inner = cols("1fr 1fr", pic(FA / "3_screen_news.png"), pic(FA / "3_screen_sources.png"))
        return slide("screens", 5, "Застосунок · інтерфейс", "Параграф 3.9. Стор. 75.", "Застосунок пояснює оцінку, а не лише ставить бал",
                     "", inner, "", n, t, [], (), notes(26))
    L.append(("screens", screens))

    def sites(n, t):
        return slide("sites", 5, "Застосунок · онлайн-видання", "Параграф 3.10. Стор. 77.", "Перенесення на статті: потрібна окрема модель M1′",
                     "чи працює той самий конвеєр на статтях онлайн-видань?", pic(IMG / "articles_before_after.png"), "",
                     n, t, [], "Червоний стовпчик — погіршення понад допуск (0,05), тому M1′ застосовано лише до статей.",
                     notes(27, 28))
    L.append(("sites", sites))

    # ---------------- ВИСНОВКИ
    def novelty(n, t):
        rows = [["<b>Запропоновано</b>*", "метод SQI-L: корекція мовного зміщення детектора на рівні джерела з 90 % інтервалом"],
                ["<b>Застосовано</b>*", "тест перекладу [2] до детекторів маніпуляцій українською й російською"],
                ["<b>Дістало розвитку</b>", "донавчання на перекладах [1] — у трьох моделях без значущої втрати якості"],
                ["<b>Практичне значення</b>", "система «ПРИЗМА» для фактчекерів і медіааналітиків, працює без відеокарти"]]
        return slide("novelty", 6, "Висновки · новизна", "Вступ. Стор. 9.", "Наукова новизна і практичне значення",
                     "", table(["", "Зміст"], rows, [24, 76], 28), "",
                     n, t, ["kaushik2020", "nogara2025"], "* у переглянутих роботах такого не виявлено (ACL Anthology, arXiv, станом на 09.11.2026).",
                     notes(29))
    L.append(("novelty", novelty))

    def concl(n, t):
        con = ['Встановлено, що оцінку джерела спотворюють три чинники: обсяг даних, мова й подія; для їх перевірки сформульовано <b>шість гіпотез</b> з критеріями, записаними до експериментів.', 'Зібрано корпус: <b>28 Telegram-каналів</b> (близько 95 тис. постів), 22 онлайн-видання (84 тис. статей) і 13 тис. матеріалів фактчекерів.', 'Навчено детектор технік на рівні 3-го місця UNLP 2025 (<b>macro-F1 0,464</b>) і модель фрагментів на рівні 2-го місця (<b>char-F1 0,619</b>).', 'Розроблено індекс <b>SQI-L</b>: корекція мовного зміщення детектора і згладжування з 90 % інтервалом; поправку на подію перевірено й до індексу не включено.', 'Доведено, що рейтинг зміщує мова, а не тематика: корекція мови зменшує ефект мови з <b>0,131 до 0,071</b> і підвищує AUC з <b>0,929 до 0,952</b>.', 'Реалізовано систему <b>«ПРИЗМА»</b>: обробляє нові публікації кожні 5 хвилин, працює на сервері без відеокарти й переноситься на онлайн-видання.']
        inner = "".join(f'<div style="flex:1;min-height:0;display:flex;gap:22px;align-items:center;border-bottom:1px solid {LINE}">'
                        f'<p style="flex:none;font-family:{SERIF};font-size:54px;line-height:60px;font-weight:700;width:50px;color:{OKC}">{k + 1}</p>'
                        f'<p style="font-size:28px;line-height:36px;color:{INK}">{c}</p></div>' for k, c in enumerate(con))
        return slide("concl", 6, "Висновки", "Висновки. Стор. 82.", "Висновки", "", inner, "", n, t, [], (), "")
    L.append(("concl", concl))

    def future(n, t):
        colsd = [("Подальші дослідження", INK, [
                     ("Мова і група окремо", "більше двомовних каналів, щоб розділити ефекти мови й групи до кінця"),
                     ("Цитата чи власна подача", "модель, що відрізняє цитування пропаганди для розбору від власної маніпуляції"),
                     ("Інші мови й платформи", "той самий тест перекладу як протокол без нової розмітки"),
                     ("Фото й відео", "повтори зображень і текст на фото як окремі ознаки джерела")]),
                 ("Розвиток застосунку", OKC, [
                     ("Публічне розгортання", "сервер без відеокарти; домашня відеокарта підключається під навантаження"),
                     ("Спростування в живому циклі", "навчена модель збігів замість простого правила для нових постів"),
                     ("Політична аналітика", "мішені й тон у часі, тренди наративів, порівняння профілів джерел"),
                     ("Відкритий доступ для партнерів", "API й сповіщення про нові сюжети з технікою для фактчекерів і дослідників")])]
        inner = cols("1fr 1fr", *[bar(head, c, 28) + "".join(item(h, d, c, 28, 24) for h, d in its) for head, c, its in colsd],
                     gap=50, vgap=12)
        return slide("future", 6, "Перспективи", "Параграф 3.11. Стор. 78.", "Вектори подальших досліджень і розвитку застосунку",
                     "", inner, "", n, t, [], (), "")
    L.append(("future", future))

    def thanks(n, t):
        qr = IMG / "qr_repo.png"
        sp = '<div style="flex:1"></div>'
        inner = (sp + f'<h1 style="font-family:{SERIF};font-size:80px;line-height:96px;font-weight:700;color:{INK}">Дякую за увагу</h1>'
                 f'<img src="{qr.as_uri()}" style="margin-top:50px;width:340px;height:340px">'
                 f'<p style="margin-top:24px;font-size:30px;line-height:38px;color:{INK2}">Код і дані дослідження: '
                 f'github.com/MrTomkaYurii/Prizma</p>' + sp)
        return full(inner, "", "thanks", n, t)
    L.append(("thanks", thanks))

    total = len(L)
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.html"):
        f.unlink()
    order = []
    speech = {int(m.group(1)): re.sub(r"\s+", " ", m.group(2)).strip() for m in re.finditer(r"^## (\d+)\..*?\n(.*?)(?=^## |\Z)", (HERE / "DOPOVID_v2.md").read_text(encoding="utf-8"), re.S | re.M)}
    for k, (sid, fn) in enumerate(L, 1):
        html = bump(fn(k, total))
        # нотатки доповідача — коротка доповідь v2
        html = re.sub(r"<aside>.*?</aside>", lambda _: f"<aside>{speech.get(k, '')}</aside>", html, flags=re.S)
        html = re.sub(r"(?<=\d) (?=\d{3}\b)", "&nbsp;", html)
        (OUT / f"{k:02d}_{sid}.html").write_text(html, encoding="utf-8")
        order.append(f"{k:02d}_{sid}")
    (HERE / "deck.json").write_text(json.dumps({"title": "ПРИЗМА — захист (SQI-L, спрощена)", "order": order},
                                               ensure_ascii=False, indent=1), encoding="utf-8")
    fit_all(order)
    print("слайдів:", total)


if __name__ == "__main__":
    build()

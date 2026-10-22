"""Машинний переклад постів і статей для англомовного інтерфейсу (uk/ru → en) — локально, без платних API.

Модель — NLLB-200 distilled 600M (та сама, що в тесті перекладу uk↔ru). Переклад лише для читання: усі оцінки
ПРИЗМИ рахуються на оригіналі. Текст ділиться на абзаци й речення; кожне речення перекладається один раз і
зберігається в кеші (SQLite, PRIZMA_HOME/data/app/translations.sqlite), тож повторне відкриття новини — миттєве
й без навантаження. Пристрій — PRIZMA_MT_DEVICE (cuda / cpu; типово cuda, якщо є).
Рушій — PRIZMA_MT_BACKEND: hf (типово; transformers, bf16 на GPU / fp32 на CPU) або ct2 (CTranslate2 int8 —
для VPS без GPU; модель конвертує research/08_app/translate_ct2.py у PRIZMA_HOME/models/nllb200_600m_ct2_int8;
порівняння швидкості й якості — reports/m8_app/translate_ct2_v1). Переклади ct2 мають власний ключ кешу.

    python -m prizma.service.translate "Текст для перевірки"      # швидка перевірка з командного рядка
"""
from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

MODEL = "facebook/nllb-200-distilled-600M"
CODES = {"uk": "ukr_Cyrl", "ru": "rus_Cyrl", "en": "eng_Latn"}
HOME = Path(os.environ.get("PRIZMA_HOME", r"C:\prizma"))
CACHE = HOME / "data" / "app" / "translations.sqlite"
CT2_DIR = HOME / "models" / "nllb200_600m_ct2_int8"
PREP = "gloss1"        # версія підготовки тексту (глосарій); зміна — новий ключ кешу
MAX_SENT = 400          # довші речення ріжемо за комами, щоб модель не «губила» кінець
SENT = re.compile(r"(?<=[.!?…»])\s+(?=[«\"A-ZА-ЯІЇЄҐЁ0-9—–-])")


# Абревіатури, які NLLB перекладає погано («ППО» → «PPO»): підставляємо англійський відповідник до перекладу
GLOSSARY = {
    "ППО": "air defence", "ПВО": "air defence", "ЗСУ": "Armed Forces of Ukraine", "ВСУ": "Armed Forces of Ukraine",
    "ТЦК": "TCC (enlistment office)", "СБУ": "SBU", "РНБО": "NSDC", "НАБУ": "NABU", "САП": "SAPO", "ВАКС": "HACC",
    "ОП": "Office of the President", "ОВА": "regional military administration", "ОДА": "regional administration",
    "МЗС": "Ministry of Foreign Affairs", "МИД": "Ministry of Foreign Affairs", "МОЗ": "Ministry of Health",
    "НБУ": "National Bank of Ukraine", "ЄС": "EU", "ЕС": "EU", "НАТО": "NATO", "США": "USA", "РФ": "Russia",
    "ООН": "UN", "МАГАТЕ": "IAEA", "МАГАТЭ": "IAEA", "ЗАЕС": "Zaporizhzhia NPP", "ЗАЭС": "Zaporizhzhia NPP",
    "БПЛА": "UAV", "ДСНС": "State Emergency Service", "ГУР": "HUR (military intelligence)", "ССО": "SSO",
}
GLOSS = re.compile(r"(?<![\w-])(" + "|".join(map(re.escape, sorted(GLOSSARY, key=len, reverse=True))) + r")(?![\w-])")


def detect_lang(text: str) -> str:
    """uk / ru за характерними літерами (як у конвеєрі)."""
    low = text.lower()
    ru = sum(low.count(c) for c in "ыэъё")
    uk = sum(low.count(c) for c in "іїєґ")
    return "ru" if ru > uk else "uk"


def title_of(text: str) -> str:
    """Заголовок поста так само, як його будує застосунок (RealData.Title): перше речення першого рядка, ≤ 140 знаків.
    Потрібен, щоб живий конвеєр перекладав заголовки наперед — і застосунок брав їх з кешу речень."""
    line = text.strip().split("\n")[0]
    line = re.sub(r'^(?:[^\w«"]|_)+', "", line).strip()
    m = re.match(r"^(.{25,}?[.!?])(\s|$)", line)
    s = m.group(1) if m else line
    return s if len(s) <= 140 else s[:140].rstrip() + "…"


def split(text: str) -> list[tuple[str, str]]:
    """Текст → [(розділювач_перед, речення)], щоб після перекладу зібрати з тими самими абзацами."""
    out = []
    for para in re.split(r"(\n+)", text):
        if not para:
            continue
        if para.startswith("\n"):
            out.append((para, ""))
            continue
        pieces = []
        for s in SENT.split(para.strip()):
            while len(s) > MAX_SENT:  # задовге речення — ріжемо за комою
                cut = s.rfind(", ", 0, MAX_SENT)
                cut = cut + 1 if cut > 100 else MAX_SENT
                pieces.append(s[:cut].strip())
                s = s[cut:].strip()
            if s:
                pieces.append(s)
        out += [("" if i == 0 else " ", p) for i, p in enumerate(pieces)]
    return out


class Translator:
    """NLLB з кешем речень. Модель вантажиться при першому запиті (сервіс стартує швидко)."""

    def __init__(self, device: str | None = None, cache: Path = CACHE, backend: str | None = None):
        self.device_name = device or os.environ.get("PRIZMA_MT_DEVICE")
        self.backend = backend or os.environ.get("PRIZMA_MT_BACKEND", "hf")
        self.model_id = MODEL if self.backend == "hf" else f"{MODEL}@ct2-int8"
        self.cache_path = cache
        self._lock = threading.Lock()
        self._ulock = threading.Lock()
        self._urgent = 0  # скільки запитів на вимогу (відкрита сторінка) чекають на модель — потік їх пропускає
        self._tok = self._model = None
        self.stats = {"requests": 0, "sentences": 0, "cached": 0, "seconds": 0.0}
        cache.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(cache) as db:
            db.execute("CREATE TABLE IF NOT EXISTS seg (h TEXT PRIMARY KEY, src TEXT, tgt TEXT, model TEXT, text_out TEXT, ts TEXT)")

    def _load(self):
        if self._model is not None:
            return
        if self.backend == "ct2":
            import ctranslate2
            from transformers import AutoTokenizer
            dev = self.device_name or ("cuda" if ctranslate2.get_cuda_device_count() else "cpu")
            self.device = dev
            self._tok = AutoTokenizer.from_pretrained(MODEL)
            self._model = ctranslate2.Translator(str(CT2_DIR), device=dev, compute_type="int8" if dev == "cpu" else "int8_float16",
                                                 inter_threads=1, intra_threads=os.cpu_count() or 4)
            return
        import torch
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer
        dev = self.device_name or ("cuda" if torch.cuda.is_available() else "cpu")
        self.device = torch.device(dev)
        self._tok = AutoTokenizer.from_pretrained(MODEL)
        dtype = torch.bfloat16 if dev == "cuda" else torch.float32
        self._model = AutoModelForSeq2SeqLM.from_pretrained(MODEL, dtype=dtype).to(self.device).eval()

    def _key(self, src: str, tgt: str, s: str) -> str:
        return hashlib.sha1(f"{self.model_id}|{PREP}|{src}|{tgt}|{s}".encode("utf-8")).hexdigest()

    def _mt(self, sents: list[str], src: str, tgt: str, batch: int = 16) -> list[str]:
        self._load()
        self._tok.src_lang = CODES[src]
        sents = [GLOSS.sub(lambda m: GLOSSARY[m.group(1)], s) for s in sents]
        if self.backend == "ct2":
            # ті самі налаштування декодування, що й у transformers: 2 промені, до 320 токенів
            toks = [self._tok.convert_ids_to_tokens(self._tok.encode(s, truncation=True, max_length=256)) for s in sents]
            res = self._model.translate_batch(toks, target_prefix=[[CODES[tgt]]] * len(toks), beam_size=2,
                                              max_decoding_length=320, max_batch_size=batch)
            return [self._tok.decode(self._tok.convert_tokens_to_ids(r.hypotheses[0][1:]), skip_special_tokens=True) for r in res]
        import torch
        bos = self._tok.convert_tokens_to_ids(CODES[tgt])
        out = []
        for i in range(0, len(sents), batch):
            enc = self._tok(sents[i:i + batch], return_tensors="pt", padding=True, truncation=True, max_length=256).to(self.device)
            with torch.no_grad():
                gen = self._model.generate(**enc, forced_bos_token_id=bos, max_new_tokens=320, num_beams=2)
            out += self._tok.batch_decode(gen, skip_special_tokens=True)
        return out

    def translate(self, texts: list[str], tgt: str = "en", src: str | None = None, background: bool = False) -> list[str]:
        return self.translate_aligned(texts, tgt, src, background)[0]

    def translate_aligned(self, texts: list[str], tgt: str = "en", src: str | None = None,
                          background: bool = False) -> tuple[list[str], list[list]]:
        """background=True — переклад наперед (потік): поступається запитам на вимогу, які чекають на модель."""
        """Переклад + відповідність речень [оригінал_від, до, переклад_від, до] (для перенесення підсвітки)."""
        t0 = time.time()
        parts = [split(t) for t in texts]
        langs = [src or detect_lang(t) for t in texts]
        need: dict[str, tuple[str, str]] = {}
        for ps, lg in zip(parts, langs):
            for _, s in ps:
                if s and re.search(r"[A-Za-zА-Яа-яІіЇїЄєҐґЁё]", s):
                    need[self._key(lg, tgt, s)] = (lg, s)
        with sqlite3.connect(self.cache_path) as db:
            got = {}
            keys = list(need)
            for i in range(0, len(keys), 500):
                q = keys[i:i + 500]
                got.update(db.execute(f"SELECT h, text_out FROM seg WHERE h IN ({','.join('?' * len(q))})", q).fetchall())
        todo = [k for k in need if k not in got]
        if todo:
            if background:
                while self._urgent:
                    time.sleep(0.05)
            else:
                with self._ulock:
                    self._urgent += 1
            try:
                self._lock.acquire()
            finally:
                if not background:
                    with self._ulock:
                        self._urgent -= 1
            try:
                for lg in {need[k][0] for k in todo}:
                    ks = [k for k in todo if need[k][0] == lg]
                    for k, tr in zip(ks, self._mt([need[k][1] for k in ks], lg, tgt)):
                        got[k] = tr
            finally:
                self._lock.release()
            now = datetime.now().isoformat(timespec="seconds")
            with sqlite3.connect(self.cache_path) as db:
                db.executemany("INSERT OR REPLACE INTO seg VALUES (?,?,?,?,?,?)",
                               [(k, need[k][0], tgt, self.model_id, got[k], now) for k in todo])
        res, segs = [], []
        for text, ps, lg in zip(texts, parts, langs):
            # збираємо переклад і відповідність речень [оригінал_від, до, переклад_від, до] — для перенесення підсвітки
            out, seg, cur, n = [], [], 0, 0
            for sep, s in ps:
                out.append(sep); n += len(sep)
                if not s:
                    continue
                tr = got.get(self._key(lg, tgt, s), s)
                o = text.find(s, cur)
                if o >= 0:
                    cur = o + len(s)
                    seg.append([o, o + len(s), n, n + len(tr)])
                out.append(tr); n += len(tr)
            res.append("".join(out).rstrip())
            segs.append(seg)
        self.stats["requests"] += 1
        self.stats["sentences"] += len(need)
        self.stats["cached"] += len(need) - len(todo)
        self.stats["seconds"] += time.time() - t0
        return res, segs


class StreamQueue:
    """Переклад у потоці (живий конвеєр): нові пости, статті, спростування перекладаються англійською одразу після
    надходження — лише прогрів кешу речень, щоб EN-інтерфейс відкривав їх миттєво. Заголовки — першими, повні тексти —
    у фоні пачками (не затримують аналіз). Режим PRIZMA_MT_STREAM / --mt-stream: full (заголовки й тексти; типово),
    titles (лише заголовки — для VPS без GPU, тексти тоді перекладаються на запит), off (нічого наперед)."""

    MODES = ("full", "titles", "off")

    def __init__(self, get_translator, mode: str | None = None, log=print, chunk: int = 4):
        # тексти — малими пачками: між пачками замок перекладача вільний, і переклад на запит (відкрита новина) не чекає хвилинами
        self.get, self.log, self.chunk = get_translator, log, chunk
        self.mode = mode or os.environ.get("PRIZMA_MT_STREAM", "full")
        if self.mode not in self.MODES:
            raise ValueError(f"PRIZMA_MT_STREAM: {self.mode} (можна {', '.join(self.MODES)})")
        self._titles: list[str] = []
        self._texts: list[str] = []
        self.status = {"mode": self.mode, "titles": 0, "texts": 0, "queue_titles": 0, "queue_texts": 0, "last": None}

    def add(self, titles=(), texts=()) -> None:
        if self.mode == "off":
            return
        self._titles += [t for t in titles if t and t.strip()]
        if self.mode == "full":
            self._texts += [t for t in texts if t and t.strip()]

    def drain(self, max_texts: int = 200) -> int:
        """Перекласти чергу (викликати в окремому потоці); тексти — не більше max_texts за раз, решта — наступного разу."""
        done = 0
        if self._titles:
            batch, self._titles = list(dict.fromkeys(self._titles)), []
            for i in range(0, len(batch), 100):
                self.get().translate(batch[i:i + 100], "en", background=True)
            self.status["titles"] += len(batch); done += len(batch)
        if self._texts:
            batch, self._texts = self._texts[:max_texts], self._texts[max_texts:]
            for i in range(0, len(batch), self.chunk):
                self.get().translate(batch[i:i + self.chunk], "en", background=True)
            self.status["texts"] += len(batch); done += len(batch)
        self.status.update(queue_titles=len(self._titles), queue_texts=len(self._texts))
        if done:
            self.status["last"] = datetime.now().isoformat(timespec="seconds")
        return done

    async def run(self, every: int = 15):
        import asyncio
        while True:
            try:
                await asyncio.to_thread(self.drain)
            except Exception as e:  # переклад не повинен зупиняти конвеєр
                self.status["error"] = f"{type(e).__name__}: {e}"[:300]
                self.log(f"[mt] помилка: {self.status['error']}")
            await asyncio.sleep(every)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    tr = Translator()
    text = " ".join(sys.argv[1:]) or "Влада знову мовчить, а насправді все давно вирішено.\nТЦК хапають людей на вулицях."
    t0 = time.time()
    print(tr.translate([text])[0])
    print(f"[{time.time() - t0:.1f} с; пристрій {tr.device}]")

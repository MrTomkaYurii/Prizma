"""Події: групування постів різних джерел, що висвітлюють ту саму подію (ядро роботи, SQI-E, розд. 3.1).

Метод (власні моделі, без LLM):
  1) ембедінги текстів енкодером multilingual-e5 (розуміє uk і ru — пости тієї самої події різними мовами
     потрапляють в одну подію, що важливо для контролю мови);
  2) онлайн-кластеризація в часі: пости за зростанням часу; пост приєднується до найближчої «активної» події
     (останній пост не давніше window_h годин), якщо косинусна схожість з її центроїдом ≥ threshold, інакше
     відкриває нову подію; центроїд — нормоване середнє ембедінгів;
  3) назва події — ключові слова c-TF-IDF (характерні для події порівняно з усім корпусом).
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


import re

# Службові частини постів, що не стосуються події: посилання, згадки, заклики підписатися, підписи каналів.
# Без очищення ембедінг групує пости за однаковим «підвалом» каналу, а не за змістом (виявлено в events_v1).
_URL = re.compile(r"https?://\S+|t\.me/\S+|www\.\S+", re.I)
_MENTION = re.compile(r"@\w+")
_FOOTER = re.compile(r"(підпис|подпис|subscribe|приєднуй|присоедин|наш канал|наш telegram|джерело:|источник:|донат|підтрима|поддерж)", re.I)


def clean_text(t: str) -> str:
    lines = []
    for line in t.splitlines():
        line = _MENTION.sub(" ", _URL.sub(" ", line)).strip()
        if not line or _FOOTER.search(line) and len(line) < 120:
            continue
        if sum(ch.isalpha() for ch in line) < 3:  # рядки лише з емодзі / символів
            continue
        lines.append(line)
    return re.sub(r"\s+", " ", " ".join(lines)).strip()


@dataclass
class EventParams:
    model_name: str = "intfloat/multilingual-e5-base"
    # Поріг схожості з центроїдом (e5: навіть різні тексти ≈ 0,80–0,85). Перебір 14.10.2026 на 72,8 тис. постів:
    # 0,88 → макс. подія 509; 0,90 → 372; 0,92 → 117, найбільше багатоджерельних подій (7 229); 0,94 → події розсипаються.
    threshold: float = 0.92
    window_h: float = 48.0       # подія «активна», доки її останній пост не старший за це
    max_span_h: float = 72.0     # і не довше цього від першого поста — інакше потік «злипається» в ланцюжок на місяці
    max_chars: int = 1500        # для ембедінга досить початку поста
    batch_size: int = 64


def embed(texts: list[str], p: EventParams, device: str = "cuda") -> np.ndarray:
    """Нормовані ембедінги e5 (префікс «passage: » — так модель навчали для документів)."""
    import torch
    from transformers import AutoModel, AutoTokenizer

    tok = AutoTokenizer.from_pretrained(p.model_name)
    model = AutoModel.from_pretrained(p.model_name).to(device).eval()
    out = []
    order = np.argsort([len(t) for t in texts])  # схожа довжина в пакеті — швидше
    for i in range(0, len(texts), p.batch_size):
        idx = order[i:i + p.batch_size]
        enc = tok(["passage: " + texts[j][: p.max_chars] for j in idx], truncation=True, max_length=512,
                  padding=True, return_tensors="pt").to(device)
        with torch.no_grad(), torch.autocast(device_type="cuda", dtype=torch.bfloat16, enabled=device == "cuda"):
            h = model(**enc).last_hidden_state.float()
        m = enc["attention_mask"].unsqueeze(-1).float()
        v = (h * m).sum(1) / m.sum(1)  # середнє за токенами
        out.append((idx, torch.nn.functional.normalize(v, dim=-1).cpu().numpy()))
    E = np.zeros((len(texts), out[0][1].shape[1]), dtype=np.float32)
    for idx, v in out:
        E[idx] = v
    return E


def cluster_online(E: np.ndarray, times_h: np.ndarray, p: EventParams) -> np.ndarray:
    """Онлайн-кластеризація: повертає номер події для кожного поста (пости мають бути відсортовані за часом).

    Активні події тримаємо в масивах (сума ембедінгів, нормований центроїд, час останнього поста, id);
    застарілі (останній пост давніше window_h) відкидаємо раз на півгодини часу постів — так швидко й на 77 тис. постів.
    """
    d = E.shape[1]
    labels = np.empty(len(E), dtype=np.int64)
    S = np.zeros((0, d), np.float32)   # суми ембедінгів
    C = np.zeros((0, d), np.float32)   # нормовані центроїди
    last = np.zeros(0, np.float64)     # час останнього поста події
    first = np.zeros(0, np.float64)    # час першого поста події
    ids = np.zeros(0, np.int64)
    next_id, last_prune = 0, -1e9
    for i, (v, t) in enumerate(zip(E, times_h)):
        if t - last_prune > 0.5 and len(ids):
            keep = (t - last <= p.window_h) & (t - first <= p.max_span_h)
            S, C, last, first, ids = S[keep], C[keep], last[keep], first[keep], ids[keep]
            last_prune = t
        k, sim = -1, -1.0
        if len(ids):
            s = C @ v
            k = int(np.argmax(s))
            ok = (t - last[k] <= p.window_h) and (t - first[k] <= p.max_span_h)
            sim = float(s[k]) if ok else -1.0
        if sim >= p.threshold:
            S[k] += v
            C[k] = S[k] / np.linalg.norm(S[k])
            last[k] = t
            labels[i] = ids[k]
        else:
            S = np.vstack([S, v[None]]); C = np.vstack([C, v[None]])
            last = np.append(last, t); first = np.append(first, t); ids = np.append(ids, next_id)
            labels[i] = next_id
            next_id += 1
    return labels


def keywords(texts: list[str], labels: np.ndarray, top: int = 5, min_posts: int = 2) -> dict[int, list[str]]:
    """Ключові слова події за c-TF-IDF: частота слова в події × рідкість у корпусі подій."""
    from sklearn.feature_extraction.text import CountVectorizer

    df = pd.DataFrame({"t": texts, "e": labels})
    big = df.groupby("e").filter(lambda g: len(g) >= min_posts)
    if big.empty:
        return {}
    docs = big.groupby("e")["t"].apply(lambda s: " ".join(s))
    cv = CountVectorizer(token_pattern=r"(?u)\b[^\W\d_]{4,}\b", max_df=0.5, min_df=2, lowercase=True)
    X = cv.fit_transform(docs.values).astype(np.float32)
    tf = X.multiply(1 / np.maximum(X.sum(1), 1))
    idf = np.log(1 + X.shape[0] / np.maximum((X > 0).sum(0).A1, 1))
    S = tf.multiply(idf).tocsr()
    vocab = np.array(cv.get_feature_names_out())
    res = {}
    for row, e in enumerate(docs.index):
        r = S.getrow(row)
        if r.nnz:
            res[int(e)] = vocab[r.indices[np.argsort(-r.data)[:top]]].tolist()
    return res

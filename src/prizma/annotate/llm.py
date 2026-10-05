"""Розмітка постів локальними мовними моделями через OpenAI-сумісний API (Ollama, llama.cpp server, vLLM).

Приклад (на ПК з GPU, після `ollama pull qwen3:14b`):
    python scripts/annotate_llm.py --annotator qwen3 --model qwen3:14b
За замовчуванням адреса — Ollama: http://localhost:11434/v1
"""
from __future__ import annotations

import time

import requests

from prizma.annotate import core

SYSTEM = ("Ти — розмітник новинних постів для наукового дослідження. Суворо дотримуйся кодової книги. "
          "Відповідай лише JSON-об'єктом.")


def build_prompt(text: str, ocr: str | None = None, max_chars: int = 2500) -> list[dict]:
    body = text[:max_chars]
    if ocr:
        body += f"\n\n[Текст на зображенні]: {ocr[:500]}"
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"{core.codebook_text()}\n\n---\nПОСТ:\n{body}\n---\nJSON:"}]


def ask(messages: list[dict], model: str, base_url: str = "http://localhost:11434/v1",
        temperature: float = 0.0, retries: int = 3, timeout: int = 180) -> dict | None:
    """Надсилає запит і повертає перевірений JSON або None (після кількох спроб)."""
    for attempt in range(retries):
        try:
            r = requests.post(f"{base_url}/chat/completions", timeout=timeout,
                              json={"model": model, "messages": messages, "temperature": temperature,
                                    "seed": 2026})
            r.raise_for_status()
            out = core.parse_json(r.json()["choices"][0]["message"]["content"])
            if out is not None:
                return out
        except (requests.RequestException, KeyError, IndexError):
            time.sleep(2 * (attempt + 1))
    return None


def annotate_sample(sample, annotator: str, model: str, base_url: str = "http://localhost:11434/v1") -> dict:
    """Розмічає вибірку; вже розмічені цим розмітником пости пропускає (можна продовжувати після збою)."""
    con = core.connect()
    done = {(c, m) for c, m in con.execute(
        "SELECT channel, msg_id FROM annotations WHERE annotator=?", (annotator,))}
    stats = {"ok": 0, "failed": 0, "skipped": 0}
    for row in sample.itertuples():
        if (row.channel, int(row.msg_id)) in done:
            stats["skipped"] += 1
            continue
        out = ask(build_prompt(row.text), model, base_url)
        if out is None:
            stats["failed"] += 1
            continue
        core.save_labels(con, [{"channel": row.channel, "msg_id": row.msg_id, **out}], annotator, model)
        stats["ok"] += 1
    con.close()
    return stats

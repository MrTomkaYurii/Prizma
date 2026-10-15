"""Розмітка постів локальними мовними моделями (Ollama або будь-який OpenAI-сумісний сервер).

Приклад (на ПК з GPU, після `ollama pull qwen3:14b`):
    python research/06_narratives/annotate_llm.py --annotator qwen3 --model qwen3:14b

За замовчуванням — власний API Ollama (http://localhost:11434): він дозволяє явно задати розмір контексту
(кодова книга + пост ≈ 2–3 тис. токенів, а стандартне вікно Ollama може бути меншим — тоді промпт мовчки обрізається)
і вимкнути режим «міркувань» (think) у Qwen3. Для інших серверів (llama.cpp, vLLM, LM Studio) — `--api openai`.
"""
from __future__ import annotations

import re
import time

import requests

from prizma.annotate import core

SYSTEM = ("Ти — розмітник новинних постів для наукового дослідження. Суворо дотримуйся кодової книги. "
          "Відповідай лише JSON-об'єктом.")
NUM_CTX = 8192
_THINK = re.compile(r"<think>.*?</think>", re.S)


def build_prompt(text: str, ocr: str | None = None, max_chars: int = 2500) -> list[dict]:
    body = text[:max_chars]
    if ocr:
        body += f"\n\n[Текст на зображенні]: {ocr[:500]}"
    return [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"{core.codebook_text()}\n\n---\nПОСТ:\n{body}\n---\nJSON:"}]


def _request(messages, model, base_url, api, temperature, timeout, think):
    if api == "ollama":
        body = {"model": model, "messages": messages, "stream": False, "format": "json",
                "options": {"temperature": temperature, "seed": 2026, "num_ctx": NUM_CTX}}
        if think is not None:
            body["think"] = think
        r = requests.post(f"{base_url}/api/chat", json=body, timeout=timeout)
        if r.status_code == 400 and think is not None:  # модель без режиму міркувань — повтор без параметра
            body.pop("think")
            r = requests.post(f"{base_url}/api/chat", json=body, timeout=timeout)
        r.raise_for_status()
        return r.json()["message"]["content"]
    r = requests.post(f"{base_url}/v1/chat/completions", timeout=timeout,
                      json={"model": model, "messages": messages, "temperature": temperature, "seed": 2026})
    r.raise_for_status()
    return r.json()["choices"][0]["message"]["content"]


def ask(messages: list[dict], model: str, base_url: str = "http://localhost:11434", api: str = "ollama",
        temperature: float = 0.0, retries: int = 3, timeout: int = 300) -> dict | None:
    """Надсилає запит і повертає перевірений JSON або None (після кількох спроб)."""
    for attempt in range(retries):
        try:
            text = _request(messages, model, base_url, api, temperature, timeout, think=False)
            out = core.parse_json(_THINK.sub("", text))
            if out is not None:
                return out
        except (requests.RequestException, KeyError, IndexError, ValueError):
            time.sleep(2 * (attempt + 1))
    return None


def check_server(base_url: str = "http://localhost:11434", api: str = "ollama") -> list[str]:
    """Повертає список моделей на сервері (або кидає зрозумілу помилку, якщо сервер не запущено)."""
    try:
        if api == "ollama":
            return [m["name"] for m in requests.get(f"{base_url}/api/tags", timeout=10).json()["models"]]
        return [m["id"] for m in requests.get(f"{base_url}/v1/models", timeout=10).json()["data"]]
    except requests.RequestException as e:
        raise RuntimeError(f"Сервер моделей недоступний за адресою {base_url}. Чи запущено Ollama?") from e


def annotate_sample(sample, annotator: str, model: str, base_url: str = "http://localhost:11434",
                    api: str = "ollama") -> dict:
    """Розмічає вибірку; вже розмічені цим розмітником пости пропускає (можна продовжувати після збою)."""
    con = core.connect()
    done = {(c, m) for c, m in con.execute(
        "SELECT channel, msg_id FROM annotations WHERE annotator=?", (annotator,))}
    stats = {"ok": 0, "failed": 0, "skipped": 0}
    todo = [r for r in sample.itertuples() if (r.channel, int(r.msg_id)) not in done]
    stats["skipped"] = len(sample) - len(todo)
    t0 = time.time()
    for k, row in enumerate(todo, 1):
        out = ask(build_prompt(row.text), model, base_url, api)
        if out is None:
            stats["failed"] += 1
        else:
            core.save_labels(con, [{"channel": row.channel, "msg_id": row.msg_id, **out}], annotator, model)
            stats["ok"] += 1
        if k % 10 == 0 or k == len(todo):
            eta = (time.time() - t0) / k * (len(todo) - k) / 60
            print(f"  {k}/{len(todo)} | успішно {stats['ok']}, помилок {stats['failed']} | залишилось ≈ {eta:.0f} хв",
                  flush=True)
    con.close()
    return stats

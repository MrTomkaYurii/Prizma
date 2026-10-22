"""Вечірня черга (22.10.2026): політичний шар статей за лідом + власна модель збігів «твердження ↔ пост».

    python research/_automation/run_queue.py research/_automation/queues/claims_and_article_politics.py

Перед запуском зупинити сервіс моделей (run_service.py): одна важка задача на GPU.
1–2. Політичний шар статей. Перевірка article_targets_eval_v1 (132 ліди, розмітка Claude) уже обрала лід
     (α політичності 0,49 → 0,74, мішень+тон 0,45 → 0,63 проти max по абзацах): оцінюємо ліди всіх статей
     (≈ 1 год) → нова база застосунку з політичністю й мішенями статей за лідом (наративи статей не показуємо).
3–5. Власна модель збігів: перехресний енкодер XLM-R-large на 1 661 розміченій парі (92 збіги, 890 тверджень; 50 пар форми автора —
     окремий тест). Далі — лише якщо модель краща за правило (перевірка після кроку 3): оцінка всіх 26 820 кандидатів
     і нова база застосунку зі збігами «модель або правило».
"""
import json
import sqlite3

from run_queue import ROOT, Step  # noqa: F401

LEAD_TAG = "targets_xlmr_claude_aug_v2_ens_lead"
XENC = "claim_xenc_v1"


def leads_done():
    an = sqlite3.connect(r"C:\prizma\data\analysis.sqlite")
    n = an.execute("SELECT count(*) FROM article_target_scores WHERE model = ?", (LEAD_TAG,)).fetchone()[0]
    web = sqlite3.connect(r"file:C:/prizma/data/web/articles.sqlite?mode=ro", uri=True)
    m = web.execute("SELECT count(*) FROM posts WHERE length(COALESCE(text,'')) >= 200").fetchone()[0]
    return n >= 0.98 * m, f"оцінено лідів {n} з {m}"


def matcher_better():
    f = ROOT / "reports" / "m11_factcheck" / XENC / "metrics.json"
    if not f.exists():
        return False, "немає звіту claim_xenc_v1"
    m = json.loads(f.read_text(encoding="utf-8"))
    t, r = m.get("model_at_threshold"), m["rule"]
    if not t:
        return False, "модель не досягла OOF-точності ≥ 0,80 (і 0,70) — лишаємо правило"
    au = (m.get("author_form") or {}).get("model", {})
    ok = t["recall"] > r["recall"] and au.get("precision", 0) >= 0.70
    return ok, (f"OOF: модель точність {t['precision']} / повнота {t['recall']} (поріг {t['threshold']}); правило "
                f"{r['precision']} / {r['recall']}; форма автора: модель {au}, правило {(m.get('author_form') or {}).get('rule')}")


STEPS = [
    Step(name="Ліди всіх статей → політичний шар (article_target_scores)",
         cmd=["research/10_online_media/score_article_targets.py"], gate=leads_done, on_gate_fail="skip_next_group"),
    Step(name="Нова база застосунку: політичність і мішені статей за лідом",
         cmd=["research/08_app/export_web_factcheck.py", "--article-targets", LEAD_TAG, "--article-targets-only"],
         group="article_db"),
    Step(name="Власна модель збігів: 5 фолдів + фінальна (claim_xenc_v1)",
         cmd=["research/11_factcheck/train_claim_matcher.py", "--run", XENC],
         gate=matcher_better, on_gate_fail="stop"),
    Step(name="Оцінка всіх кандидатів моделлю збігів",
         cmd=["research/11_factcheck/score_claim_pairs.py", "--model-run", XENC, "--run", "claim_xenc_scores_v1"]),
    Step(name="Нова база застосунку: збіги «модель або правило»",
         cmd=["research/11_factcheck/apply_matches.py", "--run", "claim_matches_v2", "--scores", "claim_xenc_scores_v1",
              "--rule", "match_rule_v2", "--combine", "or"]),
]

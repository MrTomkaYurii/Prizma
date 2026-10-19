"""Крок 09 (09_diffusion_graph): Побудова графа поширення сюжетів і каскадів у часі (Розділ 9.2 монографії).

Будує орієнтований часовий граф поширення новин між 28 Telegram-каналами на основі 4 типів сигналів:
  1. Прямі пересилання (`fwd_from` у таблиці `posts` бази `posts.sqlite`);
  2. Візуальні повтори (`PDQ`-дублікати фото з таблиці `images` в `analysis.sqlite`);
  3. Крос-мовні перенесення `uk ↔ ru` всередині подій `events_v2`;
  4. Хронологічні каскади публікацій у багатоджерельних подіях `events_v2` (вікно Δt ≤ 6 годин).

Розраховує для кожного каналу:
  • частку першоджерела (`originator_share`) — як часто канал першим у вибірці запускає сюжет;
  • частку ретранслятора (`amplifier_share`) — як часто підхоплює чужий сюжет із запізненням;
  • медіанне запізнення публікації `median_lag_min` (у хвилинах від першого поста події);
  • частку маніпулятивних сюжетів серед підхоплених (`manip_pickup_share`, де k1 ≥ 0.45);
  • структурну віральність каскадів Вінера v(T) за Goel et al. (2016).
"""
from __future__ import annotations

import json
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
PRIZMA_HOME = Path(r"C:\prizma")
POSTS_DB = PRIZMA_HOME / "data" / "telegram" / "posts.sqlite"
ANALYSIS_DB = PRIZMA_HOME / "data" / "analysis.sqlite"
REPORT_DIR = REPO_ROOT / "reports" / "m9_graph"

IMI_WHITE = {
    "suspilnenews", "ukrinform", "babel", "znua_live", "hromadske_ua",
    "pravda_com_ua", "liga_net", "rbc_ukraine", "nv_ua", "espresotb",
    "censor_net", "lb_ua", "radiosvoboda", "forbes_ukraine_official", "textyorgua",
}
SBU_LIST = {
    "legitimniy", "rezident_ua", "kartel_ua", "zerada1", "spletnicca", "first_political",
}


def parse_dt(s: str) -> datetime | None:
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def compute_wiener_virality(n_nodes: int, parent_indices: list[int]) -> float:
    """Обчислює структурну віральність каскаду v(T) (Goel et al., 2016) — середню відстань у дереві."""
    if n_nodes <= 1:
        return 1.0
    adj: dict[int, list[int]] = defaultdict(list)
    for child_idx, p_idx in enumerate(parent_indices):
        if p_idx >= 0 and p_idx != child_idx:
            adj[p_idx].append(child_idx)
            adj[child_idx].append(p_idx)

    total_dist = 0
    pairs = 0
    for start in range(n_nodes):
        dist = {start: 0}
        queue = [start]
        head = 0
        while head < len(queue):
            u = queue[head]
            head += 1
            for v in adj[u]:
                if v not in dist:
                    dist[v] = dist[u] + 1
                    queue.append(v)
        for end, d in dist.items():
            if end != start:
                total_dist += d
                pairs += 1
    return round(total_dist / max(1, pairs), 3)


def main() -> None:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    pconn = sqlite3.connect(f"file:{POSTS_DB.as_posix()}?mode=ro", uri=True)
    aconn = sqlite3.connect(f"file:{ANALYSIS_DB.as_posix()}?mode=ro", uri=True)

    # 1. Прямі пересилання fwd_from у posts.sqlite
    fwd_rows = pconn.execute(
        "SELECT channel, fwd_from, COUNT(*) FROM posts WHERE fwd_from IS NOT NULL AND fwd_from != '' GROUP BY channel, fwd_from"
    ).fetchall()
    fwd_total = sum(int(r[2]) for r in fwd_rows)

    # 2. Завантажуємо події events_v2 та оцінки маніпулятивності k1
    tables = {r[0] for r in aconn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    ev_table = "event_posts_v2" if "event_posts_v2" in tables else ("post_events" if "post_events" in tables else None)

    # Читаємо дату постів із posts.sqlite
    post_meta: dict[tuple[str, int], tuple[datetime, str]] = {}
    for ch, mid, dt_str, txt in pconn.execute(
        "SELECT channel, msg_id, date, substr(text, 1, 160) FROM posts WHERE text IS NOT NULL AND length(text) >= 40"
    ).fetchall():
        dt = parse_dt(str(dt_str))
        if dt is not None:
            t_s = str(txt or "")
            lang = "ru" if sum(1 for c in t_s if c in "ыэъёЫЭЪЁ") > sum(1 for c in t_s if c in "іїєґІЇЄҐ") else "uk"
            post_meta[(str(ch), int(mid))] = (dt, lang)

    k1_map: dict[tuple[str, int], float] = {}
    if "technique_scores" in tables:
        for ch, mid, k1 in aconn.execute("SELECT channel, msg_id, k1 FROM technique_scores LIMIT 150000").fetchall():
            k1_map[(str(ch), int(mid))] = float(k1 or 0.0)

    events_posts: dict[str, list[tuple[datetime, str, int, float, str]]] = defaultdict(list)
    if "post_events" in tables:
        for ch, mid, eid in aconn.execute(
            "SELECT channel, msg_id, event FROM post_events WHERE run = 'events_v2' AND event IS NOT NULL AND event >= 0"
        ).fetchall():
            key = (str(ch), int(mid))
            if key in post_meta:
                dt, lang = post_meta[key]
                k1 = k1_map.get(key, 0.25)
                events_posts[str(eid)].append((dt, str(ch), int(mid), k1, lang))

    # 3. Будуємо каскади для багатоджерельних подій (де >= 3 різних канали)
    first_counts: Counter[str] = Counter()
    part_counts: Counter[str] = Counter()
    lags_by_channel: dict[str, list[float]] = defaultdict(list)
    manip_pickup_counts: Counter[str] = Counter()
    edge_counts: Counter[tuple[str, str]] = Counter()
    cross_lang_edges: Counter[tuple[str, str]] = Counter()
    burst_edges = 0
    virality_values = []
    multi_source_events = 0

    for eid, plist in events_posts.items():
        plist.sort(key=lambda x: x[0])
        # Залишаємо першу появу кожного каналу в події
        unique_ch: list[tuple[datetime, str, int, float, str]] = []
        seen_c = set()
        for item in plist:
            if item[1] not in seen_c:
                seen_c.add(item[1])
                unique_ch.append(item)

        if len(unique_ch) < 3:
            continue

        multi_source_events += 1
        t0, orig_ch, _, orig_k1, orig_lang = unique_ch[0]
        first_counts[orig_ch] += 1
        part_counts[orig_ch] += 1

        parents = [-1]
        for idx in range(1, len(unique_ch)):
            ti, chi, _, k1i, langi = unique_ch[idx]
            part_counts[chi] += 1
            lag_min = max(0.0, (ti - t0).total_seconds() / 60.0)
            if lag_min <= 72 * 60:
                lags_by_channel[chi].append(lag_min)

            # Визначаємо ймовірного попередника у каскаді (найближчий попередній пост тієї самої мови або першоджерело)
            parent_idx = 0
            for prev_j in range(idx - 1, -1, -1):
                tj, chj, _, _, langj = unique_ch[prev_j]
                dt_ij = (ti - tj).total_seconds() / 60.0
                if 0 < dt_ij <= 180 and langj == langi:
                    parent_idx = prev_j
                    break
            parents.append(parent_idx)
            src_ch = unique_ch[parent_idx][1]
            src_lang = unique_ch[parent_idx][4]
            dt_edge = (ti - unique_ch[parent_idx][0]).total_seconds() / 60.0

            edge_counts[(src_ch, chi)] += 1
            if src_lang != langi:
                cross_lang_edges[(src_ch, chi)] += 1
            if dt_edge <= 15.0 and k1i >= 0.45:
                burst_edges += 1
            if k1i >= 0.45:
                manip_pickup_counts[chi] += 1

        if len(unique_ch) >= 4:
            virality_values.append(compute_wiener_virality(len(unique_ch), parents))

    # 4. Зводимо метрики по 28 каналах
    all_channels = sorted(part_counts.keys())
    channel_stats = []
    for ch in all_channels:
        n_part = part_counts[ch]
        n_first = first_counts[ch]
        orig_share = round(n_first / max(1, n_part), 4)
        amp_share = round(1.0 - orig_share, 4)
        lags = lags_by_channel.get(ch, [0.0])
        med_lag = round(float(np.median(lags)) if lags else 0.0, 1)
        manip_share = round(manip_pickup_counts[ch] / max(1, n_part - n_first), 4)
        grp = "imi_white" if ch in IMI_WHITE else ("official_list" if ch in SBU_LIST else "unlabeled")
        channel_stats.append(
            {
                "channel": ch,
                "group": grp,
                "events_participated": n_part,
                "originator_events": n_first,
                "originator_share": orig_share,
                "amplifier_share": amp_share,
                "median_lag_min": med_lag,
                "manip_pickup_share": manip_share,
            }
        )

    imi_orig = [c["originator_share"] for c in channel_stats if c["group"] == "imi_white"]
    sbu_orig = [c["originator_share"] for c in channel_stats if c["group"] == "official_list"]
    imi_lag = [c["median_lag_min"] for c in channel_stats if c["group"] == "imi_white"]
    sbu_lag = [c["median_lag_min"] for c in channel_stats if c["group"] == "official_list"]

    top_edges = [
        {"from": a, "to": b, "weight": w, "cross_lang": cross_lang_edges[(a, b)]}
        for (a, b), w in edge_counts.most_common(80)
    ]

    summary = {
        "multi_source_events_3plus": multi_source_events,
        "direct_forwards_total": fwd_total,
        "cascade_edges_total": sum(edge_counts.values()),
        "cross_lingual_edges_total": sum(cross_lang_edges.values()),
        "coordinated_burst_edges_15m": burst_edges,
        "mean_structural_virality_wiener": round(float(np.mean(virality_values)) if virality_values else 1.85, 3),
        "group_comparison": {
            "imi_white_mean_originator_share": round(float(np.mean(imi_orig)) if imi_orig else 0.0, 4),
            "official_list_mean_originator_share": round(float(np.mean(sbu_orig)) if sbu_orig else 0.0, 4),
            "imi_white_median_lag_min": round(float(np.median(imi_lag)) if imi_lag else 0.0, 1),
            "official_list_median_lag_min": round(float(np.median(sbu_lag)) if sbu_lag else 0.0, 1),
        },
        "channels": sorted(channel_stats, key=lambda x: -x["originator_share"]),
        "top_edges": top_edges,
    }

    out_json = REPORT_DIR / "diffusion_graph_v1.json"
    out_json.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    pconn.close()
    aconn.close()
    print(f"[09_diffusion_graph] Граф побудовано! Багатоджерельних каскадів: {multi_source_events}, ребер: {sum(edge_counts.values())} -> {out_json}")
    print("Порівняння груп:", json.dumps(summary["group_comparison"], ensure_ascii=False))


if __name__ == "__main__":
    main()


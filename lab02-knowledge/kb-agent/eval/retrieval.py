"""Оцінювання пошуку: hit@k, MRR, таблиця калібрування порогу KB_MAX_DISTANCE."""

import json
from dataclasses import dataclass
from pathlib import Path

from kb.search import retrieve

THRESHOLDS = [round(0.20 + 0.05 * i, 2) for i in range(11)]   # 0.20 ... 0.70


@dataclass
class QueryResult:
    id: str
    query: str
    expected: list[str]
    ranked_titles: list[str]      # назви нотаток фрагментів у порядку зростання відстані
    best_distance: float | None   # відстань найближчого фрагмента


def load_set(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def run_queries(collection, embedder, queries: list[dict], k: int = 10) -> list[QueryResult]:
    out = []
    for q in queries:
        hits = retrieve(collection, embedder, q["query"], top_k=k)
        out.append(QueryResult(q["id"], q["query"], q.get("expected", []),
                               [m["title"] for _, _, m in hits], hits[0][0] if hits else None))
    return out


def hit_at_k(results: list[QueryResult], k: int = 4) -> float:
    """Частка запитів, для яких серед k перших фрагментів є очікувана нотатка."""
    if not results:
        return 0.0
    return sum(any(t in r.expected for t in r.ranked_titles[:k]) for r in results) / len(results)


def mrr(results: list[QueryResult]) -> float:
    """Середнє 1/rank першого фрагмента з очікуваної нотатки (rank — позиція фрагмента, з 1)."""
    if not results:
        return 0.0
    total = 0.0
    for r in results:
        for pos, title in enumerate(r.ranked_titles, start=1):
            if title in r.expected:
                total += 1 / pos
                break
    return total / len(results)


def calibration(in_base: list[QueryResult], out_base: list[QueryResult], thresholds=THRESHOLDS) -> list[dict]:
    """Для кожного порогу: скільки запитів у базі прийнято і скільки поза базою прийнято хибно."""
    rows = []
    for t in thresholds:
        accepted = sum(1 for r in in_base if r.best_distance is not None and r.best_distance <= t)
        correct = sum(1 for r in in_base if r.best_distance is not None and r.best_distance <= t
                      and r.ranked_titles and r.ranked_titles[0] in r.expected)
        false_acc = sum(1 for r in out_base if r.best_distance is not None and r.best_distance <= t)
        rows.append({"threshold": t, "accepted_in_base": accepted, "correct_top1": correct,
                     "false_accepts": false_acc,
                     "recall": accepted / len(in_base) if in_base else 0.0})
    return rows


def recommend_threshold(rows: list[dict]) -> float | None:
    """Найменший поріг із найбільшим recall серед порогів без хибних прийнять.

    Менший поріг суворіший і дає запас до найближчого запиту поза базою. Якщо
    порогів без хибних прийнять немає, обирається той, що дає мінімум хибних
    прийнять і найбільший recall.
    """
    if not rows:
        return None
    zero = [r for r in rows if r["false_accepts"] == 0]
    if zero:
        return max(zero, key=lambda r: (r["recall"], -r["threshold"]))["threshold"]
    return min(rows, key=lambda r: (r["false_accepts"], -r["recall"]))["threshold"]

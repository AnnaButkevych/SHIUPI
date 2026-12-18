"""Оцінювання пошуку на контрольному наборі.

    uv run python -m eval.run_eval            # потрібен ключ і побудований індекс
"""

import argparse
import json
from pathlib import Path

from agent.environment import default_kb
from eval.retrieval import calibration, hit_at_k, load_set, mrr, recommend_threshold, run_queries

SET = Path(__file__).parent / "retrieval_set.json"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", default=str(SET))
    parser.add_argument("--out", default="eval/retrieval_report.json")
    args = parser.parse_args()

    data = load_set(Path(args.set))
    kb = default_kb()
    in_res = run_queries(kb.collection, kb.embedder, data["in_base"])
    out_res = run_queries(kb.collection, kb.embedder, data["out_of_base"])
    rows = calibration(in_res, out_res)
    rec = recommend_threshold(rows)

    print(f"queries in base: {len(in_res)}, out of base: {len(out_res)}")
    print(f"hit@4 = {hit_at_k(in_res, 4):.2f}   MRR = {mrr(in_res):.2f}")
    print("\nthreshold | accepted(in) | top1 correct | false accepts | recall")
    for r in rows:
        print(f"{r['threshold']:>9} | {r['accepted_in_base']:>12} | {r['correct_top1']:>12} | "
              f"{r['false_accepts']:>13} | {r['recall']:.2f}")
    print(f"\nrecommended KB_MAX_DISTANCE = {rec}")
    print("\nbest distance per query (in base):")
    for r in in_res:
        print(f"  {r.id}: {r.best_distance if r.best_distance is None else round(r.best_distance, 3)}  "
              f"top: {r.ranked_titles[:2]}  expected: {r.expected}")
    print("best distance per query (out of base):")
    for r in out_res:
        print(f"  {r.id}: {r.best_distance if r.best_distance is None else round(r.best_distance, 3)}")
    Path(args.out).write_text(json.dumps({
        "hit_at_4": hit_at_k(in_res, 4), "mrr": mrr(in_res), "calibration": rows,
        "recommended_threshold": rec}, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

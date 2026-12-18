"""Експеримент ЛР 2: oneshot, rag, agent на запитах A-E (потрібні ключ і побудований індекс).

    uv run python run_experiment.py --repeats 1

Автоматично: виклики LLM, кроки, час, частка дійсних цитат. Вручну: correctness 0-2,
grounded, hallucination (за еталоном — вашими нотатками).
"""

import argparse
import contextlib
import csv
import io
import json
import time
from pathlib import Path

from agent.environment import default_kb
from agent.loop import run_agent
from baseline import one_shot_answer, rag_answer
from eval.citations import check_trace, vault_index

QUERIES = Path("eval/experiment_queries.json")
OUT = Path("eval/experiment_results.csv")
FIELDS = ["id", "type", "query", "mode", "repeat", "llm_calls", "steps", "seconds",
          "citations_valid", "citations_total", "stop_reason", "answer",
          "correctness", "grounded", "hallucination"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--pause", type=float, default=4.0)
    args = ap.parse_args()
    kb = default_kb()
    index = vault_index(kb.vault_root)
    rows = []
    for q in json.loads(QUERIES.read_text(encoding="utf-8")):
        for rep in range(1, args.repeats + 1):
            base = {"id": q["id"], "type": q["type"], "query": q["query"], "repeat": rep}
            t0 = time.perf_counter()
            ans = one_shot_answer(q["query"])
            rows.append({**base, "mode": "oneshot", "llm_calls": 1, "steps": 0,
                         "seconds": round(time.perf_counter() - t0, 2), "answer": ans})
            time.sleep(args.pause)

            t0 = time.perf_counter()
            ans, n, frags = rag_answer(q["query"], kb)
            rep_ = check_trace({"final_answer": ans, "trace": [{"observation": frags}]}, index)
            rows.append({**base, "mode": "rag", "llm_calls": 1 if n else 0, "steps": 1,
                         "seconds": round(time.perf_counter() - t0, 2), "answer": ans,
                         "citations_valid": rep_["valid"], "citations_total": rep_["total"]})
            time.sleep(args.pause)

            t0 = time.perf_counter()
            with contextlib.redirect_stdout(io.StringIO()):
                st = run_agent(q["query"], kb=kb)
            data = {"final_answer": st.final_answer, "trace": st.trace}
            rep_ = check_trace(data, index)
            rows.append({**base, "mode": "agent", "llm_calls": st.llm_calls, "steps": st.step,
                         "seconds": round(time.perf_counter() - t0, 2), "answer": st.final_answer,
                         "stop_reason": st.stop_reason, "citations_valid": rep_["valid"],
                         "citations_total": rep_["total"]})
            time.sleep(args.pause)
            print(f"done: {q['id']} ({q['type']}) repeat {rep}")
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"saved: {OUT}")


if __name__ == "__main__":
    main()

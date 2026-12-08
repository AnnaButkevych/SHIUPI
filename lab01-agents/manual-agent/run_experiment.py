"""Експеримент (МВ, розділ 8): one-shot і власний агент на запитах A-F.

Запуск (потрібен GEMINI_API_KEY у .env):
    uv run python run_experiment.py --repeats 1
    uv run python run_experiment.py --repeats 3   # просунуто: відтворюваність

Автоматично вимірюються виклики LLM, дії, токени, час і траєкторія.
Правильність, обґрунтованість і галюцинації оцінюють ВРУЧНУ (таблиця 8.2 МВ)
у стовпцях correctness / grounded / hallucination отриманого CSV.
"""

import argparse
import contextlib
import csv
import io
import json
import time
from pathlib import Path

from agent.loop import run_agent
from baseline import one_shot_answer

QUERIES = Path(__file__).parent.parent / "experiment" / "queries.json"
OUT = Path(__file__).parent.parent / "experiment" / "results_manual.csv"
FIELDS = ["id", "type", "query", "system", "repeat", "llm_calls", "actions",
          "tokens", "seconds", "stop_reason", "trajectory", "answer",
          "correctness", "grounded", "hallucination"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--pause", type=float, default=4.0, help="пауза між запитами, с (ліміти free tier)")
    args = parser.parse_args()

    rows = []
    for q in json.loads(QUERIES.read_text(encoding="utf-8")):
        for rep in range(1, args.repeats + 1):
            base = {"id": q["id"], "type": q["type"], "query": q["query"], "repeat": rep}

            t0 = time.perf_counter()
            try:
                answer = one_shot_answer(q["query"])
            except Exception as exc:  # noqa: BLE001
                answer = f"ERROR: {exc}"
            rows.append({**base, "system": "one-shot", "llm_calls": 1, "actions": 0,
                         "tokens": "", "seconds": round(time.perf_counter() - t0, 2),
                         "stop_reason": "n/a", "trajectory": "", "answer": answer})
            time.sleep(args.pause)

            t0 = time.perf_counter()
            with contextlib.redirect_stdout(io.StringIO()):
                state = run_agent(q["query"])
            traj = " -> ".join(
                f"{r['action']}({next(iter((r['arguments'] or {}).values()), '')[:20]})"
                if r["action"] != "finish" else "finish" for r in state.trace)
            rows.append({**base, "system": "manual-agent", "llm_calls": state.llm_calls,
                         "actions": state.actions, "tokens": state.tokens,
                         "seconds": round(time.perf_counter() - t0, 2),
                         "stop_reason": state.stop_reason, "trajectory": traj,
                         "answer": state.final_answer})
            time.sleep(args.pause)
            print(f"done: query {q['id']} ({q['type']}) repeat {rep}")

    OUT.parent.mkdir(exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"saved: {OUT}")


if __name__ == "__main__":
    main()

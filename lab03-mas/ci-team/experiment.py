"""Експеримент ЛР 3: команда агентів проти одного агента; сліпа ручна оцінка.

    uv run python experiment.py run [--repeats 1]    # потрібен ключ; пише ../experiment/results.csv
    uv run python experiment.py blind                # анонімний аркуш для оцінювання + ключ
    uv run python experiment.py summary              # після заповнення blind_sheet.csv
    uv run python experiment.py coordinator --repeats 3   # крок 12: граф проти координатора (3 запити × 3 повтори)
    uv run python experiment.py coord-summary

Автоматично: виклики моделі, токени, час, статус, чи проходить детермінована перевірка YAML.
Вручну (сліпо, не знаючи системи): quality 0-2 у blind_sheet.csv.
"""

import argparse
import asyncio
import csv
import json
import random
import statistics
import time
from pathlib import Path

from dotenv import load_dotenv
from google.adk.models import Gemini
from google.genai import types

from app.agent import MODEL
from app.agents import Metrics
from app.baseline import build_baseline
from app.coordinator import build_coordinator
from app.nodes import analyze_workflow
from app.runner import run_system
from app.workflow import build_workflow

DIR = Path(__file__).parent.parent / "experiment"
QUERIES = [
    "Python-проєкт: ruff і pytest на push та pull request, кеш pip",
    "Node.js застосунок: збірка, тести, кеш npm, публікація Docker-образу в GHCR на теги v*",
    "Monorepo з двома сервісами (Go і Python): запускати перевірки лише для змінених сервісів",
    "Статичний сайт: збірка та деплой на GitHub Pages після злиття в main",
    "Java Maven-проєкт: матриця JDK 17 і 21, звіт покриття як артефакт",
]
FIELDS = [
    "query_id",
    "system",
    "repeat",
    "llm_calls",
    "tokens",
    "seconds",
    "status",
    "yaml_valid",
    "yaml_text",
]


def cmd_run(repeats: int) -> None:
    load_dotenv()
    DIR.mkdir(exist_ok=True)
    rows = []
    for qi, q in enumerate(QUERIES, 1):
        for rep in range(1, repeats + 1):
            for system in ("team", "single"):
                model = Gemini(
                    model=MODEL, retry_options=types.HttpRetryOptions(attempts=3)
                )
                m = Metrics()
                root = (
                    build_workflow(model, m)
                    if system == "team"
                    else build_baseline(model, m)
                )
                t0 = time.perf_counter()
                res = asyncio.run(run_system(root, q))
                if system == "team":
                    status = (
                        res.output.get("status")
                        if isinstance(res.output, dict)
                        else "error"
                    )
                    yaml_text = (
                        (res.output or {}).get("workflow_yaml", "")
                        if isinstance(res.output, dict)
                        else ""
                    )
                else:  # та сама детермінована перевірка застосовується й до базової лінії
                    yaml_text = (
                        (res.output or {}).get("yaml_text", "")
                        if isinstance(res.output, dict)
                        else ""
                    )
                    status = "n/a"
                rows.append(
                    {
                        "query_id": qi,
                        "system": system,
                        "repeat": rep,
                        "llm_calls": m.total_calls,
                        "tokens": m.tokens,
                        "seconds": round(time.perf_counter() - t0, 2),
                        "status": status,
                        "yaml_valid": analyze_workflow(yaml_text).valid
                        if yaml_text
                        else False,
                        "yaml_text": yaml_text,
                    }
                )
                print(f"done q{qi} {system} rep{rep}")
    with (DIR / "results.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def cmd_blind() -> None:
    rows = list(csv.DictReader((DIR / "results.csv").open(encoding="utf-8")))
    rows = [r for r in rows if r["repeat"] == "1"]
    rng = random.Random(2026)
    sheet, key = [], {}
    for qi in sorted({int(r["query_id"]) for r in rows}):
        pair = [r for r in rows if int(r["query_id"]) == qi]
        rng.shuffle(pair)
        for label, r in zip("AB", pair, strict=True):
            key[f"{qi}{label}"] = r["system"]
            sheet.append(
                {
                    "id": f"{qi}{label}",
                    "query": QUERIES[qi - 1],
                    "yaml": r["yaml_text"],
                    "quality_0_2": "",
                }
            )
    with (DIR / "blind_sheet.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "query", "yaml", "quality_0_2"])
        w.writeheader()
        w.writerows(sheet)
    (DIR / "blind_key.json").write_text(json.dumps(key, indent=2), encoding="utf-8")
    print("оцінюйте blind_sheet.csv, не відкриваючи blind_key.json")


def cmd_summary() -> None:
    key = json.loads((DIR / "blind_key.json").read_text(encoding="utf-8"))
    scores = {"team": [], "single": []}
    for r in csv.DictReader((DIR / "blind_sheet.csv").open(encoding="utf-8")):
        if r["quality_0_2"].strip():
            scores[key[r["id"]]].append(int(r["quality_0_2"]))
    res = list(csv.DictReader((DIR / "results.csv").open(encoding="utf-8")))
    for system, vals in scores.items():
        sel = [r for r in res if r["system"] == system]
        print(
            f"{system:7} quality={statistics.mean(vals):.2f} (n={len(vals)}) "
            f"calls={statistics.mean(int(r['llm_calls']) for r in sel):.1f} "
            f"tokens={statistics.mean(int(r['tokens']) for r in sel):.0f} "
            f"time={statistics.mean(float(r['seconds']) for r in sel):.1f}s "
            f"yaml_valid={sum(r['yaml_valid'] == 'True' for r in sel)}/{len(sel)}"
        )


COORD_FIELDS = [
    "system",
    "query_id",
    "repeat",
    "llm_calls",
    "tokens",
    "seconds",
    "yaml_valid",
    "trajectory",
]


def _strip_fences(text: str) -> str:
    text = (text or "").strip()
    if text.startswith("```"):
        text = text.split("\n", 1)[1] if "\n" in text else ""
        text = text.rsplit("```", 1)[0]
    return text


def cmd_coordinator(repeats: int) -> None:
    """Просунутий крок 12: граф проти координатора з експертами; перші 3 запити, repeats повторів."""
    load_dotenv()
    DIR.mkdir(exist_ok=True)
    rows = []
    for qi, q in enumerate(QUERIES[:3], 1):
        for rep in range(1, repeats + 1):
            for system in ("graph", "coordinator"):
                model = Gemini(
                    model=MODEL, retry_options=types.HttpRetryOptions(attempts=3)
                )
                m = Metrics()
                root = (
                    build_workflow(model, m)
                    if system == "graph"
                    else build_coordinator(model, m)
                )
                res = asyncio.run(run_system(root, q))
                if system == "graph":
                    out = res.output if isinstance(res.output, dict) else {}
                    yaml_text = out.get("workflow_yaml", "")
                    traj = " > ".join(t["node"] for t in res.trace)
                else:
                    yaml_text = _strip_fences(
                        res.output if isinstance(res.output, str) else ""
                    )
                    traj = " > ".join(
                        t["output"][5:]
                        for t in res.trace
                        if str(t["output"]).startswith("call:")
                    )
                rows.append(
                    {
                        "system": system,
                        "query_id": qi,
                        "repeat": rep,
                        "llm_calls": m.total_calls,
                        "tokens": m.tokens,
                        "seconds": res.seconds,
                        "yaml_valid": analyze_workflow(yaml_text).valid
                        if yaml_text
                        else False,
                        "trajectory": traj,
                    }
                )
                print(f"done q{qi} {system} rep{rep}")
    with (DIR / "coordinator_results.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COORD_FIELDS)
        w.writeheader()
        w.writerows(rows)


def cmd_coord_summary() -> None:
    rows = list(
        csv.DictReader((DIR / "coordinator_results.csv").open(encoding="utf-8"))
    )
    for system in ("graph", "coordinator"):
        sel = [r for r in rows if r["system"] == system]
        distinct = {
            q: len({r["trajectory"] for r in sel if r["query_id"] == q})
            for q in sorted({r["query_id"] for r in sel})
        }
        print(
            f"{system:11} calls={statistics.mean(int(r['llm_calls']) for r in sel):.1f} "
            f"tokens={statistics.mean(int(r['tokens']) for r in sel):.0f} "
            f"time={statistics.mean(float(r['seconds']) for r in sel):.1f}s "
            f"yaml_valid={sum(r['yaml_valid'] == 'True' for r in sel)}/{len(sel)} "
            f"distinct trajectories per query={distinct}"
        )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "cmd", choices=["run", "blind", "summary", "coordinator", "coord-summary"]
    )
    ap.add_argument("--repeats", type=int, default=1)
    a = ap.parse_args()
    commands = {
        "run": lambda: cmd_run(a.repeats),
        "blind": cmd_blind,
        "summary": cmd_summary,
        "coordinator": lambda: cmd_coordinator(a.repeats),
        "coord-summary": cmd_coord_summary,
    }
    commands[a.cmd]()

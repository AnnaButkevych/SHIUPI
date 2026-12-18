"""Запуск з термінала:  uv run python run_cli.py "<запит>" [--system team|single]

Потрібен GEMINI_API_KEY у .env. Трасування зберігається у runs/ (каталог не потрапляє в Git).
"""

import argparse
import asyncio

from dotenv import load_dotenv
from google.adk.models import Gemini
from google.genai import types

from app.agent import MODEL
from app.agents import Metrics
from app.baseline import build_baseline
from app.runner import run_system, save_run
from app.workflow import build_workflow


def main() -> None:
    load_dotenv()
    ap = argparse.ArgumentParser()
    ap.add_argument("query")
    ap.add_argument("--system", choices=["team", "single"], default="team")
    args = ap.parse_args()
    model = Gemini(model=MODEL, retry_options=types.HttpRetryOptions(attempts=3))
    metrics = Metrics()
    root = (
        build_workflow(model, metrics)
        if args.system == "team"
        else build_baseline(model, metrics)
    )
    res = asyncio.run(run_system(root, args.query, verbose=True))
    print(
        f"\nLLM calls: {metrics.total_calls} {dict(metrics.calls)}; tokens: {metrics.tokens}; time: {res.seconds} s"
    )
    print("saved:", save_run(res, metrics, args.system))


if __name__ == "__main__":
    main()

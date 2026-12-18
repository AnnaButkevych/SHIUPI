"""Перевірка цитат у трасуваннях агента.

    uv run python -m eval.citations traces/trace_*.json --vault ../kb-vault

Цитата [[Нотатка#Розділ]] вважається дійсною, якщо
  1) така нотатка і такий розділ (заголовок ##) існують у сховищі, і
  2) це посилання траплялося в спостереженнях цього запуску (агент його справді бачив).
"""

import argparse
import json
import re
import sys
from pathlib import Path

from kb.chunker import H2
from kb.vault import read_vault

CITE = re.compile(r"\[\[([^\]|#]+?)(?:#([^\]|]+?))?\]\]")


def vault_index(vault: Path) -> dict[str, set[str]]:
    return {n.title: {m.group(1).strip() for m in H2.finditer(n.body)} for n in read_vault(vault)}


def check_trace(data: dict, index: dict[str, set[str]]) -> dict:
    seen = set()
    for step in data.get("trace", []):
        obs = step.get("observation") or ""
        seen.update((m.group(1).strip(), (m.group(2) or "").strip()) for m in CITE.finditer(obs))
    answer = data.get("final_answer") or ""
    cites = [(m.group(1).strip(), (m.group(2) or "").strip()) for m in CITE.finditer(answer)]
    results = []
    for title, section in cites:
        exists = title in index and (not section or section in index[title])
        results.append({"ref": f"[[{title}#{section}]]" if section else f"[[{title}]]",
                        "exists_in_vault": exists, "seen_in_observations": (title, section) in seen
                        or (not section and any(t == title for t, _ in seen))})
    valid = sum(1 for r in results if r["exists_in_vault"] and r["seen_in_observations"])
    declined = "NOT_FOUND" in json.dumps(data.get("trace", []), ensure_ascii=False) and not cites
    status = "OK" if results and valid == len(results) else ("DECLINED" if declined else "FAIL")
    return {"goal": data.get("goal"), "status": status, "citations": results,
            "valid": valid, "total": len(results)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("traces", nargs="+")
    parser.add_argument("--vault", default="../kb-vault")
    args = parser.parse_args()
    index = vault_index(Path(args.vault))
    failed = 0
    for pattern in args.traces:
        data = json.loads(Path(pattern).read_text(encoding="utf-8"))
        rep = check_trace(data, index)
        print(f"{rep['status']:9} {pattern}: {rep['valid']}/{rep['total']} valid citations")
        for c in rep["citations"]:
            flag = "ok " if c["exists_in_vault"] and c["seen_in_observations"] else "BAD"
            print(f"    {flag} {c['ref']}  vault={c['exists_in_vault']} seen={c['seen_in_observations']}")
        failed += rep["status"] == "FAIL"
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())

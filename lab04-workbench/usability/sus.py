"""Підрахунок System Usability Scale (SUS) за 10 відповідями 1-5.

Непарні питання (1,3,5,7,9) — позитивні: внесок = відповідь - 1.
Парні (2,4,6,8,10) — негативні: внесок = 5 - відповідь. Сума внесків × 2.5 = 0..100.
"""

import csv
import statistics
import sys
from pathlib import Path


def sus_score(answers: list[int]) -> float:
    if len(answers) != 10 or any(
        not isinstance(a, int) or not 1 <= a <= 5 for a in answers
    ):
        raise ValueError("SUS needs 10 integer answers in 1..5")
    total = sum((a - 1) if i % 2 == 0 else (5 - a) for i, a in enumerate(answers))
    return total * 2.5


def summarize(path: Path) -> dict:
    scores = []
    with path.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            vals = [row.get(f"q{i}", "").strip() for i in range(1, 11)]
            if all(vals):
                scores.append(sus_score([int(v) for v in vals]))
    return {
        "n": len(scores),
        "mean": statistics.mean(scores) if scores else None,
        "scores": scores,
    }


if __name__ == "__main__":
    print(
        summarize(
            Path(sys.argv[1] if len(sys.argv) > 1 else "usability/sus_results.csv")
        )
    )

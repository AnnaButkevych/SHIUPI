"""Журнал запусків у SQLite: метрики, посилання на джерела, оцінка користувача."""

import csv
import io
import sqlite3
import time
from dataclasses import dataclass

COLUMNS = [
    "id",
    "ts",
    "kind",
    "query",
    "status",
    "llm_calls",
    "tokens",
    "seconds",
    "iterations",
    "kb_refs",
    "yaml_valid",
    "rating",
    "comment",
    "saved_path",
    "demo",
]

SCHEMA = """CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, kind TEXT NOT NULL, query TEXT NOT NULL,
    status TEXT NOT NULL, llm_calls INTEGER NOT NULL DEFAULT 0, tokens INTEGER NOT NULL DEFAULT 0,
    seconds REAL NOT NULL DEFAULT 0, iterations INTEGER NOT NULL DEFAULT 0, kb_refs TEXT NOT NULL DEFAULT '',
    yaml_valid INTEGER, rating INTEGER, comment TEXT NOT NULL DEFAULT '', saved_path TEXT NOT NULL DEFAULT '',
    demo INTEGER NOT NULL DEFAULT 0)"""


@dataclass
class Stats:
    total: int = 0
    team_runs: int = 0
    kb_questions: int = 0
    avg_llm_calls: float = 0.0
    avg_tokens: float = 0.0
    avg_seconds: float = 0.0
    rated: int = 0
    positive_pct: float = 0.0


class Journal:
    def __init__(self, path: str):
        self.path = path
        with self._conn() as c:
            c.execute(SCHEMA)

    def _conn(self) -> sqlite3.Connection:
        c = sqlite3.connect(self.path)
        c.row_factory = sqlite3.Row
        return c

    def add_run(
        self,
        *,
        kind: str,
        query: str,
        status: str,
        llm_calls: int = 0,
        tokens: int = 0,
        seconds: float = 0.0,
        iterations: int = 0,
        kb_refs: list[str] | None = None,
        yaml_valid: bool | None = None,
        demo: bool = False,
    ) -> int:
        with self._conn() as c:
            cur = c.execute(
                "INSERT INTO runs (ts, kind, query, status, llm_calls, tokens, seconds, iterations, kb_refs, yaml_valid, demo)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (
                    time.strftime("%Y-%m-%d %H:%M:%S"),
                    kind,
                    query,
                    status,
                    llm_calls,
                    tokens,
                    round(seconds, 2),
                    iterations,
                    " | ".join(kb_refs or []),
                    None if yaml_valid is None else int(yaml_valid),
                    int(demo),
                ),
            )
            return int(cur.lastrowid)

    def set_rating(self, run_id: int, rating: int, comment: str = "") -> None:
        if rating not in (1, -1):
            raise ValueError("rating must be 1 (useful) or -1 (not useful)")
        with self._conn() as c:
            c.execute(
                "UPDATE runs SET rating=?, comment=? WHERE id=?",
                (rating, comment, run_id),
            )

    def set_saved(self, run_id: int, path: str) -> None:
        with self._conn() as c:
            c.execute("UPDATE runs SET saved_path=? WHERE id=?", (path, run_id))

    def list_runs(self, limit: int = 200) -> list[dict]:
        with self._conn() as c:
            return [
                dict(r)
                for r in c.execute(
                    "SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,)
                )
            ]

    def stats(self) -> Stats:
        rows = self.list_runs(10_000)
        team = [r for r in rows if r["kind"] == "team"]
        rated = [r for r in rows if r["rating"] is not None]
        avg = lambda key: (sum(r[key] for r in team) / len(team)) if team else 0.0
        return Stats(
            total=len(rows),
            team_runs=len(team),
            kb_questions=sum(r["kind"] == "kb_chat" for r in rows),
            avg_llm_calls=avg("llm_calls"),
            avg_tokens=avg("tokens"),
            avg_seconds=avg("seconds"),
            rated=len(rated),
            positive_pct=100 * sum(r["rating"] == 1 for r in rated) / len(rated)
            if rated
            else 0.0,
        )

    def export_csv(self) -> str:
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(reversed(self.list_runs(10_000)))
        return buf.getvalue()

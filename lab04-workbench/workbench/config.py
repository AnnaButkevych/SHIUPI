"""Конфігурація з оточення. Значення ключів ніколи не потрапляють у повідомлення й журнал."""

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    api_key: str = ""
    vault: str = ""
    chroma_path: str = ""
    chroma_host: str = ""
    model: str = "gemini-3.5-flash-lite"
    db_path: str = "workbench.db"
    max_runs_per_session: int = 5


def load_settings(env=None) -> Settings:
    env = os.environ if env is None else env
    return Settings(
        api_key=env.get("GEMINI_API_KEY", ""),
        vault=env.get("OBSIDIAN_VAULT", ""),
        chroma_path=env.get("CHROMA_PATH", ""),
        chroma_host=env.get("CHROMA_HOST", ""),
        model=env.get("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        db_path=env.get("WORKBENCH_DB", "workbench.db"),
        max_runs_per_session=int(env.get("MAX_RUNS_PER_SESSION", "5")),
    )


def missing_config(s: Settings) -> list[str]:
    """Перелік того, чого бракує для справжнього режиму (порожній список — усе гаразд)."""
    problems = []
    if not s.api_key:
        problems.append("GEMINI_API_KEY не задано (додайте у файл .env)")
    if not s.vault or not Path(s.vault).is_dir():
        problems.append("OBSIDIAN_VAULT не задано або теку сховища не знайдено")
    if not s.chroma_host and not (s.chroma_path and Path(s.chroma_path).exists()):
        problems.append(
            "індекс Chroma не знайдено: задайте CHROMA_PATH (після індексації з ЛР 2) або CHROMA_HOST"
        )
    return problems
